#include "credentials.h"
#include <Adafruit_Fingerprint.h>
#include <Adafruit_PN532.h>
#include <Keypad.h>
#include <ArduinoJson.h>
#include <Ed25519.h>
#include <Preferences.h>
#include <Wire.h>
#include "mbedtls/md.h"
#include "config.h"
#include "pins.h"

CredentialStore credentials;
static Preferences prefs;
static Adafruit_Fingerprint finger(&Serial1);
static Adafruit_PN532 nfc(PIN_PN532_IRQ, PIN_PN532_RST, &Wire);

static char KEYS[4][4] = {{'1', '2', '3', 'A'}, {'4', '5', '6', 'B'}, {'7', '8', '9', 'C'}, {'*', '0', '#', 'D'}};
static byte rowPins[4] = {KP_ROWS[0], KP_ROWS[1], KP_ROWS[2], KP_ROWS[3]};
static byte colPins[4] = {KP_COLS[0], KP_COLS[1], KP_COLS[2], KP_COLS[3]};
static Keypad keypad(makeKeymap(KEYS), rowPins, colPins, 4, 4);

void sha256Hex(const uint8_t* data, size_t len, char out[65]) {
  uint8_t h[32];
  mbedtls_md(mbedtls_md_info_from_type(MBEDTLS_MD_SHA256), data, len, h);
  for (int i = 0; i < 32; i++) sprintf(out + 2 * i, "%02x", h[i]);
  out[64] = 0;
}

static bool hexToBytes(const char* hex, uint8_t* out, size_t n) {
  if (strlen(hex) != 2 * n) return false;
  for (size_t i = 0; i < n; i++) {
    char b[3] = {hex[2 * i], hex[2 * i + 1], 0};
    out[i] = (uint8_t)strtoul(b, nullptr, 16);
  }
  return true;
}

static Method methodFrom(const char* s) {
  if (!strcmp(s, "fingerprint")) return Method::Fingerprint;
  if (!strcmp(s, "rfid")) return Method::Rfid;
  if (!strcmp(s, "nfc")) return Method::Nfc;
  if (!strcmp(s, "keypad")) return Method::Keypad;
  return Method::None;
}

// ---------------------------------------------------------------- bundle
// Body (JSON, signed as-is):
// {"v":57,"exp":1764800000,
//  "e":[{"t":"fp","id":"7","u":"u_7c41","r":1},{"t":"card","id":"04A23B917C5580","u":"u_3e02"},
//       {"t":"pin","h":"<sha256(siteId|pin)>","u":"u_7c41"}],
//  "p":[{"u":"u_7c41","pm":"fingerprint","mh":12.6,"sh":4.8}]}
bool CredentialStore::begin() {
  prefs.begin("bundle", true);
  String body = prefs.getString("body", ""), sig = prefs.getString("sig", "");
  prefs.end();
  if (body.isEmpty()) return false;
  uint8_t pk[32], s[64];
  if (!hexToBytes(BUNDLE_PUBKEY_HEX, pk, 32) || !hexToBytes(sig.c_str(), s, 64)) return false;
  if (!Ed25519::verify(s, pk, body.c_str(), body.length())) return false;   // tampered NVS
  return parse(body.c_str());
}

bool CredentialStore::install(const char* body, const char* sigHex) {
  uint8_t pk[32], s[64];
  if (!hexToBytes(BUNDLE_PUBKEY_HEX, pk, 32) || !hexToBytes(sigHex, s, 64)) return false;
  if (!Ed25519::verify(s, pk, body, strlen(body))) return false;
  JsonDocument d;
  if (deserializeJson(d, body)) return false;
  if (d["v"].as<uint32_t>() <= version_) return false;                     // no rollback
  prefs.begin("bundle", false);
  prefs.putString("body", body);
  prefs.putString("sig", sigHex);
  prefs.end();
  return parse(body);
}

bool CredentialStore::parse(const char* body) {
  JsonDocument d;
  if (deserializeJson(d, body)) return false;
  version_ = d["v"];
  expires_ = d["exp"].as<long>();
  body_ = body;
  return true;
}

bool CredentialStore::expired() const { return time(nullptr) > expires_; }

Match CredentialStore::lookup(Method m, const char* id, const char* pin) const {
  Match r{false, "", false};
  JsonDocument d;
  if (deserializeJson(d, body_)) return r;
  char pinHash[65] = "";
  if (m == Method::Keypad) {
    String salted = String(SITE_ID) + "|" + pin;
    sha256Hex((const uint8_t*)salted.c_str(), salted.length(), pinHash);
  }
  const char* type = m == Method::Fingerprint ? "fp" : m == Method::Keypad ? "pin" : "card";
  for (JsonObject e : d["e"].as<JsonArray>()) {
    if (strcmp(e["t"] | "", type)) continue;
    bool hit = m == Method::Keypad ? !strcmp(e["h"] | "", pinHash) : !strcasecmp(e["id"] | "", id);
    if (!hit) continue;
    r.resident = (e["r"] | 0) == 1;
    // Reduced mode after expiry: only resident fingerprints remain valid (evaluation finding V4).
    if (expired() && !(r.resident && m == Method::Fingerprint)) return r;
    r.ok = true;
    strlcpy(r.userRef, e["u"] | "", sizeof(r.userRef));
    return r;
  }
  return r;
}

const Profile* CredentialStore::profile(const char* userRef) const {
  static Profile p;
  JsonDocument d;
  if (deserializeJson(d, body_)) return nullptr;
  for (JsonObject o : d["p"].as<JsonArray>()) {
    if (strcmp(o["u"] | "", userRef)) continue;
    strlcpy(p.userRef, userRef, sizeof(p.userRef));
    p.primary = methodFrom(o["pm"] | "");
    p.meanHour = o["mh"] | 12.0f;
    p.stdHour = o["sh"] | 4.0f;
    return &p;
  }
  return nullptr;
}

// ---------------------------------------------------------------- readers
bool CredentialReaders::begin() {
  Serial1.begin(57600, SERIAL_8N1, PIN_FP_RX, PIN_FP_TX);
  finger.begin(57600);
  bool fpOk = finger.verifyPassword();
  finger.setSecurityLevel(FINGERPRINT_SECURITY_LEVEL_4);   // favour false reject over false accept
  nfc.begin();
  bool nfcOk = nfc.getFirmwareVersion() != 0;
  if (nfcOk) nfc.SAMConfig();
  keypad.setDebounceTime(30);
  pinMode(PIN_FP_TOUCH, INPUT);
  Serial.printf("[CRED] R307 %s · PN532 %s\n", fpOk ? "ok" : "MISSING", nfcOk ? "ok" : "MISSING");
  return fpOk && nfcOk;
}

bool CredentialReaders::poll(CredentialAttempt& out) {
  return pollKeypad(out) || pollFingerprint(out) || pollCard(out);
}

bool CredentialReaders::pollFingerprint(CredentialAttempt& out) {
  if (digitalRead(PIN_FP_TOUCH) == HIGH) return false;          // no finger on the sensor
  if (finger.getImage() != FINGERPRINT_OK) return false;
  if (finger.image2Tz() != FINGERPRINT_OK) return false;
  out.method = Method::Fingerprint;
  out.atMs = millis();
  if (finger.fingerFastSearch() == FINGERPRINT_OK)
    snprintf(out.credentialId, sizeof(out.credentialId), "%u", finger.fingerID);
  else
    strlcpy(out.credentialId, "unknown", sizeof(out.credentialId));
  return true;
}

// DESFire answers the native GetVersion (0x60) with status 0xAF; MIFARE Classic does not.
bool CredentialReaders::isDesfire() {
  uint8_t cmd[] = {0x60}, resp[32];
  uint8_t len = sizeof(resp);
  return nfc.inDataExchange(cmd, sizeof(cmd), resp, &len) && len > 0 && resp[0] == 0xAF;
}

bool CredentialReaders::pollCard(CredentialAttempt& out) {
  uint8_t uid[7], uidLen = 0;
  if (!nfc.readPassiveTargetID(PN532_MIFARE_ISO14443A, uid, &uidLen, 50)) return false;
  out.atMs = millis();
  // A phone (HCE) presents a random 4-byte UID starting 0x08 and answers our AID SELECT.
  uint8_t select[] = {0x00, 0xA4, 0x04, 0x00, 0x06, 0xF0, 0x45, 0x43, 0x33, 0x33, 0x35, 0x00};
  uint8_t resp[32], rlen = sizeof(resp);
  if (uidLen == 4 && uid[0] == 0x08 && nfc.inDataExchange(select, sizeof(select), resp, &rlen) && rlen >= 2 &&
      resp[rlen - 2] == 0x90) {
    out.method = Method::Nfc;
    size_t n = min<size_t>(rlen - 2, (sizeof(out.credentialId) - 1) / 2);
    for (size_t i = 0; i < n; i++) sprintf(out.credentialId + 2 * i, "%02X", resp[i]);
    return true;
  }
  out.method = Method::Rfid;
  if (!isDesfire()) {                       // MIFARE Classic / clones are refused outright (finding V1)
    strlcpy(out.credentialId, "non-desfire", sizeof(out.credentialId));
    return true;
  }
  for (uint8_t i = 0; i < uidLen; i++) sprintf(out.credentialId + 2 * i, "%02X", uid[i]);
  return true;
}

bool CredentialReaders::pollKeypad(CredentialAttempt& out) {
  char k = keypad.getKey();
  if (pinBuffer_.length() && millis() - lastKeyMs_ > 10000) pinBuffer_ = "";   // abandoned entry
  if (!k) return false;
  lastKeyMs_ = millis();
  if (k == '*') { pinBuffer_ = ""; return false; }                             // clear
  if (k != '#') { if (pinBuffer_.length() < 6 && isdigit(k)) pinBuffer_ += k; return false; }
  if (pinBuffer_.length() != 6) { pinBuffer_ = ""; return false; }            // 6-digit PINs only (V2)
  out.method = Method::Keypad;
  out.atMs = millis();
  strlcpy(out.credentialId, "pin", sizeof(out.credentialId));
  strlcpy(out.pin, pinBuffer_.c_str(), sizeof(out.pin));
  pinBuffer_ = "";
  return true;
}
