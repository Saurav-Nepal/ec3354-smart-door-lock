// Wi-Fi, MQTT over TLS (QoS 1), LittleFS store-and-forward outbox, signed commands.
#pragma once
#include <Arduino.h>
#include <freertos/FreeRTOS.h>
#include <freertos/queue.h>
#include "event.h"

struct OutMsg {          // heap-allocated by the producer, freed by netTask
  char topic[64];
  char* payload;
  bool retained;
};

class Net {
 public:
  void begin(QueueHandle_t outbound, QueueHandle_t commands);
  void loop();                         // netTask body: keep links up, drain queue, replay outbox
  bool online() const { return online_; }
  int rssi() const;
  void enqueue(const char* topicSuffix, const String& payload, bool retained = false);
 private:
  bool connect();
  bool publish(const char* topic, const char* payload, bool retained);
  void appendOutbox(const char* topic, const char* payload);
  void replayOutbox();
  QueueHandle_t out_ = nullptr, cmd_ = nullptr;
  bool online_ = false;
  uint32_t lastHeartbeat_ = 0, lastAttempt_ = 0, backoffMs_ = 1000;
};

extern Net net;
bool verifyCommand(const String& json, Command& out);   // Ed25519 + nonce + TTL
