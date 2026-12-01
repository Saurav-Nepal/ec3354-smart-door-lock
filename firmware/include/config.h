#pragma once
#include <Arduino.h>
#if __has_include("secrets.h")
#include "secrets.h"          // not committed — copy secrets.example.h
#else
#include "secrets.example.h"
#endif

#define FW_VERSION        "1.4.2"
#define SITE_ID           "site_res01"
#define DEVICE_ID         "lock_front_01"
#define TOPIC_BASE        "home/" SITE_ID "/lock/" DEVICE_ID
#define TZ_INFO           "<+0545>-5:45"          // Asia/Kathmandu

// Timing and policy (site profile defaults — Code Listing 4 of the design report)
constexpr uint32_t RELOCK_MS          = 8000;
constexpr uint32_t SOLENOID_KICK_MS   = 150;
constexpr uint8_t  SOLENOID_HOLD_DUTY = 102;     // 40 % of 255
constexpr uint8_t  LOCKOUT_THRESHOLD  = 3;
constexpr uint32_t LOCKOUT_BASE_MS    = 60000;   // doubles per block, capped
constexpr uint32_t LOCKOUT_MAX_MS     = 3600000;
constexpr uint32_t HEARTBEAT_MS       = 60000;
constexpr uint32_t DOOR_AJAR_MS       = 300000;
constexpr size_t   OUTBOX_LIMIT       = 480 * 1024;
constexpr float    EDGE_SUSPICIOUS    = 0.6f;
constexpr float    EDGE_ANOMALOUS     = 1.0f;
