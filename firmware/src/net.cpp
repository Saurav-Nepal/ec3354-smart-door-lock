#include "net.h"
#include <ArduinoJson.h>
#include <Ed25519.h>
#include <LittleFS.h>
#include <MQTT.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include "config.h"
#include "credentials.h"
#include "hw.h"

Net net;
static WiFiClientSecure tls;
static MQTTClient mqtt(1536);
static QueueHandle_t gCommands = nullptr;
static const char* OUTBOX = "/outbox.log";
static const char* OUTBOX_OLD = "/outbox.old";

// ---------------------------------------------------------------- signed commands
// {"action":"unlock","nonce":"k3f…","exp":1764801234,"sig":"<128 hex>"}
// signature covers "action|nonce|exp|deviceId" and is made by validateCommand (Cloud Function).
bool verifyCommand(const String& json, Command& out) {
  static char seen[16][24];
  static uint8_t seenIdx = 0;
  JsonDocument d;
  if (deserializeJson(d, json)) return false;
  const char* action = d["action"] | "";
  const char* nonce = d["nonce"] | "";
  long exp = d["exp"] | 0L;
  const char* sigHex = d["sig"] | "";
  if (time(nullptr) > exp || strlen(sigHex) != 128) return false;              // 10 s TTL set by cloud
  for (auto& s : seen) if (!strcmp(s, nonce)) return false;                    // replay
  char msg[96];
  snprintf(msg, sizeof(msg), "%s|%s|%ld|%s", action, nonce, exp, DEVICE_ID);
  uint8_t pk[32], sig[64];
  for (int i = 0; i < 32; i++) { char b[3] = {BUNDLE_PUBKEY_HEX[2 * i], BUNDLE_PUBKEY_HEX[2 * i + 1], 0}; pk[i] = strtoul(b, 0, 16); }
  for (int i = 0; i < 64; i++) { char b[3] = {sigHex[2 * i], sigHex[2 * i + 1], 0}; sig[i] = strtoul(b, 0, 16); }
  if (!Ed25519::verify(sig, pk, msg, strlen(msg))) return false;
  strlcpy(seen[seenIdx], nonce, 24);
  seenIdx = (seenIdx + 1) % 16;
  strlcpy(out.action, action, sizeof(out.action));
  strlcpy(out.nonce, nonce, sizeof(out.nonce));
  return true;
}

static void onMessage(String& topic, String& payload) {
  if (topic.endsWith("/cmd")) {
    Command c;
    if (verifyCommand(payload, c)) xQueueSend(gCommands, &c, 0);
    else Serial.println("[NET] command rejected (signature/nonce/TTL)");
  } else if (topic.endsWith("/bundle")) {
    JsonDocument d;
    if (!deserializeJson(d, payload) && credentials.install(d["body"] | "", d["sig"] | ""))
      Serial.printf("[NET] credential bundle v%u installed\n", credentials.version());
  }
}

// ---------------------------------------------------------------- links
void Net::begin(QueueHandle_t outbound, QueueHandle_t commands) {
  out_ = outbound;
  cmd_ = gCommands = commands;
  LittleFS.begin(true, "/littlefs", 10, "outbox");
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(true);                                     // modem sleep between DTIM beacons
  WiFi.begin(WIFI_SSID, WIFI_PASS);
#ifdef MQTT_ROOT_CA
  tls.setCACert(MQTT_ROOT_CA);
#else
  tls.setInsecure();                                       // demo only: define MQTT_ROOT_CA in secrets.h
#endif
  mqtt.begin(MQTT_HOST, MQTT_PORT, tls);
  mqtt.setOptions(30, true, 5000);
  mqtt.setWill(TOPIC_BASE "/status", "offline", true, 1);   // last-will → cloud sees a silent lock
  mqtt.onMessage(onMessage);
  configTzTime(TZ_INFO, "pool.ntp.org", "time.google.com");
}

int Net::rssi() const { return WiFi.status() == WL_CONNECTED ? WiFi.RSSI() : -100; }

bool Net::connect() {
  if (WiFi.status() != WL_CONNECTED) return false;
  if (!mqtt.connect(DEVICE_ID, MQTT_USER, MQTT_PASS)) return false;
  mqtt.publish(TOPIC_BASE "/status", "online", true, 1);
  mqtt.subscribe(TOPIC_BASE "/cmd", 1);
  mqtt.subscribe(TOPIC_BASE "/bundle", 1);
  Serial.printf("[NET] MQTT connected %s:%d\n", MQTT_HOST, MQTT_PORT);
  return true;
}

bool Net::publish(const char* topic, const char* payload, bool retained) {
  return online_ && mqtt.publish(topic, payload, strlen(payload), retained, 1);   // blocks for PUBACK
}

void Net::enqueue(const char* suffix, const String& payload, bool retained) {
  OutMsg* m = new OutMsg;
  snprintf(m->topic, sizeof(m->topic), "%s/%s", TOPIC_BASE, suffix);
  m->payload = strdup(payload.c_str());
  m->retained = retained;
  if (xQueueSend(out_, &m, 0) != pdTRUE) {          // queue full → straight to flash
    appendOutbox(m->topic, m->payload);
    free(m->payload);
    delete m;
  }
}

// One line per message: "<topic>\t<payload>\n". When the file passes OUTBOX_LIMIT it is rotated,
// so the two files together behave as a ring of roughly 1 100 events.
void Net::appendOutbox(const char* topic, const char* payload) {
  File f = LittleFS.open(OUTBOX, FILE_APPEND);
  if (!f) return;
  if (f.size() > OUTBOX_LIMIT / 2) {
    f.close();
    LittleFS.remove(OUTBOX_OLD);
    LittleFS.rename(OUTBOX, OUTBOX_OLD);
    f = LittleFS.open(OUTBOX, FILE_APPEND);
  }
  f.printf("%s\t%s\n", topic, payload);
  f.close();
}

void Net::replayOutbox() {
  for (const char* path : {OUTBOX_OLD, OUTBOX}) {
    if (!LittleFS.exists(path)) continue;
    File f = LittleFS.open(path, FILE_READ);
    size_t sent = 0;
    while (f.available()) {
      String line = f.readStringUntil('\n');
      int tab = line.indexOf('\t');
      if (tab < 0) continue;
      if (!publish(line.substring(0, tab).c_str(), line.substring(tab + 1).c_str(), false)) { f.close(); return; }
      sent++;
      mqtt.loop();
    }
    f.close();
    LittleFS.remove(path);
    if (sent) Serial.printf("[NET] replayed %u queued events from %s\n", (unsigned)sent, path);
  }
}

void Net::loop() {
  mqtt.loop();
  bool up = mqtt.connected();
  if (!up && millis() - lastAttempt_ > backoffMs_) {
    lastAttempt_ = millis();
    up = connect();
    backoffMs_ = up ? 1000 : min<uint32_t>(backoffMs_ * 2, 60000);       // exponential back-off
    if (up) { online_ = true; replayOutbox(); }
  }
  online_ = up;
  OutMsg* m;
  while (xQueueReceive(out_, &m, 0) == pdTRUE) {
    if (!publish(m->topic, m->payload, m->retained)) appendOutbox(m->topic, m->payload);
    free(m->payload);
    delete m;
  }
  if (online_ && millis() - lastHeartbeat_ > HEARTBEAT_MS) {
    lastHeartbeat_ = millis();
    JsonDocument d;
    d["locked"] = !solenoid.isOpen();
    d["doorOpen"] = !sensors.doorClosed();
    d["batteryPct"] = sensors.batteryPct();
    d["powerSource"] = sensors.onBattery() ? "battery" : "mains";
    d["rssi"] = rssi();
    d["fw"] = FW_VERSION;
    d["bundleVersion"] = credentials.version();
    String s;
    serializeJson(d, s);
    publish(TOPIC_BASE "/state", s.c_str(), true);
  }
}
