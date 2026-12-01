// Access controller: the state machine of Figure 7 (IDLE → AUTHENTICATING → UNLOCKED → RELOCK,
// plus LOCKOUT, TAMPER and EMERGENCY). Runs on core 1 at the highest application priority.
#pragma once
#include <Arduino.h>
#include "event.h"

enum class State : uint8_t { Idle, Unlocked, Relock, Lockout, Tamper, Emergency };

class AccessController {
 public:
  void begin();
  void onAttempt(const CredentialAttempt& a);
  void onSensor(const SensorNote& n);
  void onCommand(const Command& c);
  void tick();                                  // timers: relock, lockout expiry, door-ajar, solenoid hold
  State state() const { return state_; }
 private:
  void grant(const char* userRef, Method m);
  void deny(Method m, const char* reason);
  void publishEvent(const char* userRef, Method m, bool granted, bool tamper, const char* reason);
  State state_ = State::Idle;
  uint8_t failStreak_ = 0, lockoutBlocks_ = 0;
  uint32_t unlockedAt_ = 0, lockoutUntil_ = 0, openedAt_ = 0, tamperAt_ = 0, lastDwell_ = 0;
  bool ajarReported_ = false;
  char lastUser_[12] = "";
};

extern AccessController controller;
