// Sensors (reed, SW-420, fire input, INA219) and local UI (OLED, LEDs, buzzer, solenoid).
#pragma once
#include <Arduino.h>
#include <freertos/FreeRTOS.h>
#include <freertos/queue.h>
#include "event.h"

class Sensors {
 public:
  void begin(QueueHandle_t notes);
  void poll();                              // called every 20 ms by sensorTask
  bool doorClosed() const;
  bool fireActive() const { return fire_; }
  bool tamperWithin(uint32_t ms) const { return lastTamperMs_ && millis() - lastTamperMs_ < ms; }
  uint8_t batteryPct() const { return battery_; }
  bool onBattery() const { return onBattery_; }
 private:
  QueueHandle_t q_ = nullptr;
  bool lastClosed_ = true, fire_ = false, onBattery_ = false;
  uint32_t lastTamperMs_ = 0, lastPowerMs_ = 0;
  uint8_t battery_ = 100;
};

enum class Led : uint8_t { Off, Green, Red, Amber };

class Ui {
 public:
  void begin();
  void show(const char* line1, const char* line2 = "");
  void led(Led l);
  void beep(uint16_t ms, uint8_t repeats = 1);
};

class Solenoid {
 public:
  void begin();
  void open();     // 100 % for SOLENOID_KICK_MS, then PWM hold
  void close();
  void service();  // drops to hold duty after the kick
  bool isOpen() const { return open_; }
 private:
  bool open_ = false;
  uint32_t openedMs_ = 0;
};

extern Sensors sensors;
extern Ui ui;
extern Solenoid solenoid;
