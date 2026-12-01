#include "access.h"
#include <ArduinoJson.h>
#include <Preferences.h>
#include <esp_random.h>
#include "config.h"
#include "credentials.h"
#include "hw.h"
#include "net.h"
#include "tinyml.h"

AccessController controller;
static Preferences nvs;
static uint32_t seq = 0;
static char prevHash[65] = "0000000000000000000000000000000000000000000000000000000000000000";

static void uuid4(char out[37]) {
  uint8_t b[16];
  esp_fill_random(b, sizeof(b));
  b[6] = (b[6] & 0x0F) | 0x40;
  b[8] = (b[8] & 0x3F) | 0x80;
  snprintf(out, 37, "%02x%02x%02x%02x-%02x%02x-%02x%02x-%02x%02x-%02x%02x%02x%02x%02x%02x", b[0], b[1], b[2], b[3],
           b[4], b[5], b[6], b[7], b[8], b[9], b[10], b[11], b[12], b[13], b[14], b[15]);
}

static void isoNow(char out[32]) {
  time_t t = time(nullptr);
  struct tm tmv;
  localtime_r(&t, &tmv);
  strftime(out, 32, "%Y-%m-%dT%H:%M:%S+05:45", &tmv);
}

void AccessController::begin() {
  nvs.begin("access", false);
  seq = nvs.getUInt("seq", 0);
  nvs.getString("hash", prevHash, sizeof(prevHash));
  if (strlen(prevHash) != 64) strcpy(prevHash, "0000000000000000000000000000000000000000000000000000000000000000");
  solenoid.close();
  ui.show("LOCKED", "present credential");
  ui.led(Led::Off);
}

// ---------------------------------------------------------------- credential path
void AccessController::onAttempt(const CredentialAttempt& a) {
  if (state_ == State::Emergency) return;                       // door already released
  if (state_ == State::Lockout) {
    ui.show("LOCKED OUT", "try again later");
    ui.beep(80, 2);
    failStreak_++;
    publishEvent(nullptr, a.method, false, false, "lockout");
    return;
  }
  Match m = credentials.lookup(a.method, a.credentialId, a.pin);
  if (m.ok) grant(m.userRef, a.method);
  else deny(a.method, strcmp(a.credentialId, "non-desfire") == 0 ? "card_type" : "no_match");
}

void AccessController::grant(const char* userRef, Method m) {
  solenoid.open();
  state_ = State::Unlocked;
  unlockedAt_ = millis();
  strlcpy(lastUser_, userRef, sizeof(lastUser_));
  ui.led(Led::Green);
  ui.show("WELCOME", "door unlocked");
  publishEvent(userRef, m, true, false, nullptr);
  failStreak_ = 0;
  lockoutBlocks_ = 0;
}

void AccessController::deny(Method m, const char* reason) {
  failStreak_++;
  ui.led(Led::Red);
  ui.show("DENIED", reason);
  ui.beep(120);
  publishEvent(nullptr, m, false, false, reason);
  if (failStreak_ % LOCKOUT_THRESHOLD == 0) {
    // Exponential back-off: 60 s, 120 s, 240 s … capped at 1 h (evaluation finding V2)
    uint32_t ms = min<uint32_t>(LOCKOUT_BASE_MS << lockoutBlocks_, LOCKOUT_MAX_MS);
    lockoutBlocks_++;
    lockoutUntil_ = millis() + ms;
    state_ = State::Lockout;
    ui.show("LOCKED OUT", (String(ms / 1000) + " s").c_str());
  }
}

// ---------------------------------------------------------------- sensors and commands
void AccessController::onSensor(const SensorNote& n) {
  switch (n.kind) {
    case SensorKind::DoorOpened:
      openedAt_ = n.atMs;
      ajarReported_ = false;
      break;
    case SensorKind::DoorClosed:
      lastDwell_ = openedAt_ ? (n.atMs - openedAt_) / 1000 : 0;
      openedAt_ = 0;
      if (state_ == State::Relock) { solenoid.close(); state_ = State::Idle; ui.led(Led::Off); ui.show("LOCKED"); }
      break;
    case SensorKind::Tamper:
      tamperAt_ = n.atMs;
      ui.led(Led::Red);
      ui.show("TAMPER", "alarm raised");
      ui.beep(2000);
      publishEvent(nullptr, Method::None, false, true, "tamper");
      break;
    case SensorKind::Fire:
      state_ = State::Emergency;                                    // fail-safe release, whatever the policy
      solenoid.open();
      ui.show("EMERGENCY", "fire alarm - open");
      publishEvent(nullptr, Method::None, true, false, "fire_alarm");
      break;
    case SensorKind::FireCleared:
      state_ = State::Relock;
      break;
  }
}

void AccessController::onCommand(const Command& c) {
  if (!strcmp(c.action, "unlock") && state_ == State::Idle) {
    grant("remote", Method::Remote);
  } else if (!strcmp(c.action, "lockdown")) {
    solenoid.close();
    state_ = State::Lockout;
    lockoutUntil_ = millis() + LOCKOUT_MAX_MS;
    ui.show("LOCKDOWN", "by administrator");
  }
  JsonDocument d;
  d["nonce"] = c.nonce;
  d["action"] = c.action;
  d["locked"] = !solenoid.isOpen();
  String s;
  serializeJson(d, s);
  net.enqueue("ack", s);
}

void AccessController::tick() {
  uint32_t now = millis();
  solenoid.service();
  if (state_ == State::Unlocked && now - unlockedAt_ > RELOCK_MS) {
    if (sensors.doorClosed()) { solenoid.close(); state_ = State::Idle; ui.led(Led::Off); ui.show("LOCKED"); }
    else state_ = State::Relock;                                    // wait for the door to close
  }
  if (state_ == State::Lockout && (int32_t)(now - lockoutUntil_) > 0) { state_ = State::Idle; ui.show("LOCKED"); }
  if (openedAt_ && !ajarReported_ && now - openedAt_ > DOOR_AJAR_MS) {
    ajarReported_ = true;
    ui.beep(200, 3);
    publishEvent(lastUser_, Method::None, true, false, "door_ajar");
  }
}

// ---------------------------------------------------------------- event record
void AccessController::publishEvent(const char* userRef, Method m, bool granted, bool tamper, const char* reason) {
  EdgeContext c{time(nullptr), m, granted, userRef != nullptr, failStreak_, lastDwell_,
                tamper || sensors.tamperWithin(30000), sensors.onBattery(), !net.online(), net.rssi(),
                userRef ? credentials.profile(userRef) : nullptr};
  float edge = tinyml.score(c);
  if (edge >= EDGE_ANOMALOUS) {                       // Figure 22: anomalous → alarm, longer lockout
    ui.led(Led::Red);
    ui.beep(2000);
    if (lockoutBlocks_ < 6) lockoutBlocks_++;
  } else if (edge >= EDGE_SUSPICIOUS) {
    ui.led(Led::Amber);
  }
  char id[37], ts[32];
  uuid4(id);
  isoNow(ts);
  JsonDocument d;
  d["schemaVersion"] = 3;
  d["eventId"] = id;
  d["siteId"] = SITE_ID;
  d["deviceId"] = DEVICE_ID;
  d["seq"] = ++seq;
  d["deviceTime"] = ts;
  if (userRef) d["userRef"] = userRef; else d["userRef"] = nullptr;
  d["method"] = methodName(m);
  d["result"] = granted ? "granted" : "denied";
  if (reason) d["reason"] = reason;
  d["failStreak"] = failStreak_;
  d["doorState"] = sensors.doorClosed() ? "closed" : "open";
  d["dwellSeconds"] = lastDwell_;
  d["tamper"] = c.tamperRecent;
  d["batteryPct"] = sensors.batteryPct();
  d["powerSource"] = sensors.onBattery() ? "battery" : "mains";
  d["rssi"] = net.rssi();
  d["edgeScore"] = roundf(edge * 100) / 100;
  d["priority"] = edge >= EDGE_SUSPICIOUS || tamper;
  d["prevHash"] = prevHash;
  String payload;
  serializeJson(d, payload);
  // Hash chain: the next event carries SHA-256(prevHash || payload) — tampering breaks the chain.
  String chained = String(prevHash) + payload;
  sha256Hex((const uint8_t*)chained.c_str(), chained.length(), prevHash);
  nvs.putUInt("seq", seq);
  nvs.putString("hash", prevHash);
  net.enqueue("event", payload);
  Serial.printf("[EVENT] seq=%u %s %s edge=%.2f (%u us)\n", seq, methodName(m), granted ? "granted" : "denied", edge,
                tinyml.lastLatencyUs());
}
