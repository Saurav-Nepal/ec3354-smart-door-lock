// On-device anomaly scoring with an int8 dense autoencoder (TensorFlow Lite Micro).
#pragma once
#include <Arduino.h>
#include "event.h"
#include "credentials.h"

constexpr int kFeatures = 24;   // must match tinyml/features.py

struct EdgeContext {            // everything the feature builder needs about one attempt
  time_t   now;
  Method   method;
  bool     granted;
  bool     knownUser;
  uint8_t  failStreak;
  uint32_t dwellSeconds;
  bool     tamperRecent;
  bool     onBattery;
  bool     offline;
  int      rssi;
  const Profile* profile;       // nullptr for unknown credentials
};

class TinyML {
 public:
  bool begin();
  float score(const EdgeContext& c);         // edgeScore = MSE / threshold (≥ 1.0 is anomalous)
  float lastScore() const { return last_; }
  uint32_t lastLatencyUs() const { return latencyUs_; }
  void buildFeatures(const EdgeContext& c, float f[kFeatures]);
 private:
  void remember(const EdgeContext& c);
  struct Past { time_t t; uint8_t hour; Method m; bool granted; };
  Past ring_[64];
  uint8_t head_ = 0, count_ = 0;
  float last_ = 0;
  uint32_t latencyUs_ = 0;
  bool ready_ = false;
};

extern TinyML tinyml;
