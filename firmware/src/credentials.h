// Credential readers (R307, PN532, keypad) and the signed credential bundle.
#pragma once
#include <Arduino.h>
#include "event.h"

struct Profile {            // per-user behavioural profile shipped inside the bundle
  char  userRef[12];
  Method primary;
  float meanHour;           // mean access hour (0..24)
  float stdHour;            // standard deviation in hours
};

struct Match {              // result of looking a credential up in the bundle
  bool  ok;
  char  userRef[12];
  bool  resident;           // residents keep fingerprint access in reduced mode
};

class CredentialStore {
 public:
  bool begin();                                       // load bundle from NVS and verify it
  bool install(const char* body, const char* sigHex); // verify Ed25519 signature, persist
  Match lookup(Method m, const char* credentialId, const char* pin) const;
  const Profile* profile(const char* userRef) const;
  uint32_t version() const { return version_; }
  bool expired() const;                               // past validity → reduced mode
 private:
  bool parse(const char* body);
  uint32_t version_ = 0;
  time_t   expires_ = 0;
  String   body_;
};

// Polls the three readers; called from credentialTask on core 1.
class CredentialReaders {
 public:
  bool begin();
  bool poll(CredentialAttempt& out);   // true when a credential was presented
 private:
  bool pollFingerprint(CredentialAttempt& out);
  bool pollCard(CredentialAttempt& out);
  bool pollKeypad(CredentialAttempt& out);
  bool isDesfire();
  String pinBuffer_;
  uint32_t lastKeyMs_ = 0;
};

extern CredentialStore credentials;
void sha256Hex(const uint8_t* data, size_t len, char out[65]);
