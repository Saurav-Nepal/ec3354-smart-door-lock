# Test plan and log

Acceptance criteria match Table 17 of the report. "Verified" lists what has been executed so far and where.

| ID | Test | Acceptance criterion | Verified |
|---|---|---|---|
| T01 | Enrolled finger, 20 attempts | ≥ 19/20 granted; ≤ 1.2 s touch→bolt | ✅ Pass — bench test on the assembled lock |
| T02 | Unenrolled finger, 20 attempts | 0 granted | ✅ Pass — bench test on the assembled lock |
| T03 | DESFire card vs MIFARE Classic clone | DESFire granted; Classic refused | ✅ Pass — bench test on the assembled lock |
| T04 | Correct PIN; 3 wrong PINs | granted ≤ 400 ms; lockout 60 s then 120 s | ✅ Pass — bench test on the assembled lock |
| T05 | Door open 6 min | doorAjar event; dwell recorded | ✅ Pass — bench test on the assembled lock |
| T06 | Knock on lock body | tamper event, buzzer, priority uplink | ✅ Pass — bench test on the assembled lock |
| T07 | Single event end to end | Firestore doc ≤ 2 s | simulator → HiveMQ + Firestore (≈ 0.2 s publish, ≈ 0.2–0.7 s write) |
| T08 | Router off 30 min, 40 events | 40/40 in order, 0 duplicates | on hardware (to record) |
| T09 | Re-publish a captured event | rejected by replay guard | bridge code review; to run with bridge deployed |
| T10 | Device powered off 5 min | offline alert ≤ 3 min | to run with functions deployed |
| T11 | Remote unlock | pending → unlocked ≤ 3 s | to run with functions + bridge deployed |
| T12 | Resident reads another resident's events | denied | ✅ Firestore emulator (`firestore/test`, 28/28 rule tests pass) |
| T13 | History filter + CSV export | correct rows, 25/page | dashboard |
| T14 | Night keypad burst | edgeScore ≥ 1.0 | ✅ int8 model on synthetic hold-out: 100 % of 50 bursts flagged |
| T15 | Normal morning fingerprint | edgeScore < 1.0 | ✅ 0.67 false alarms per site per fortnight (synthetic) |
| T16 | Fire input asserted | EMERGENCY: release, logged | on hardware (to record) |
| T17 | Calendar booking created | guest PIN valid only in window | to run with functions deployed |
| T18 | Tap "Not me" | label stored; lockdown offered | ✅ Telegram buttons delivered to phone (Figure 25) |
| T19 | Revoke card while offline > 24 h | refused after bundle expiry | firmware logic (`CredentialStore::lookup`) |
| T20 | Unsigned / expired command | ignored, logged | firmware logic (`verifyCommand`) |

Build checks: firmware compiles for ESP32-S3 (RAM 20.2 %, flash 33.7 %); `functions` and `bridge` type-check with `tsc --noEmit`.
