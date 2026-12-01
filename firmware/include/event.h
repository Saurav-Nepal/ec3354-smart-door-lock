#pragma once
#include <Arduino.h>

enum class Method : uint8_t { Fingerprint, Rfid, Nfc, Keypad, Remote, None };
inline const char* methodName(Method m) {
  switch (m) { case Method::Fingerprint: return "fingerprint"; case Method::Rfid: return "rfid";
               case Method::Nfc: return "nfc"; case Method::Keypad: return "keypad";
               case Method::Remote: return "remote"; default: return "none"; }
}

// A credential presented at the door, produced by credentialTask.
struct CredentialAttempt {
  Method method;
  char   credentialId[24];   // template id, card UID hex or "pin"
  char   pin[8];             // only for keypad
  uint32_t atMs;
};

// Sensor notifications produced by ISRs / sensorTask.
enum class SensorKind : uint8_t { DoorOpened, DoorClosed, Tamper, Fire, FireCleared };
struct SensorNote { SensorKind kind; uint32_t atMs; };

// Remote command received over MQTT (already signature-checked by netTask).
struct Command { char action[16]; char nonce[24]; };
