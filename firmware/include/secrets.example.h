// Copy to secrets.h and fill in. secrets.h is git-ignored.
#pragma once
#define WIFI_SSID      "your-ssid"
#define WIFI_PASS      "your-password"
#define MQTT_HOST      "xxxxxxxx.s1.eu.hivemq.cloud"   // or broker.hivemq.com for demos
#define MQTT_PORT      8883
#define MQTT_USER      "lock_front_01"
#define MQTT_PASS      "change-me"
// Ed25519 public key (hex, 32 bytes) used to verify the signed credential bundle
#define BUNDLE_PUBKEY_HEX "0000000000000000000000000000000000000000000000000000000000000000"
