# Smart IoT Door Lock — EC3354 Final System Prototype

EC3354 IoT Smart Application Development · Nilai University · Group project

**Team:** Saurav Nepal (00021368) · Shweath Gaire (00021370) · Alan Gaire (00021344) · Raunak Dahal (00021363)

A connected door lock that authenticates with fingerprint, RFID/NFC card or PIN, records every attempt as an event,
publishes it over MQTT, stores it in Cloud Firestore, scores it for anomalies, and shows it on a live web dashboard
with Telegram alerts.

- **Demo video:** https://youtu.be/4sZklgsXuOA
- **Live dashboard:** https://iot-final-sem.web.app
- **Cloud database:** Google Cloud Firestore, project `iot-final-sem`, region asia-southeast1
- **Report:** [`report/EC3354_Final_System_Report_Group.pdf`](report/EC3354_Final_System_Report_Group.pdf)

## Repository layout

| Folder | What it contains | Checked |
|---|---|---|
| `firmware/` | ESP32-S3 PlatformIO project: credentials (R307, PN532, keypad), access state machine, MQTT QoS 1 + LittleFS outbox, signed bundles/commands (Ed25519), TinyML inference | compiles (RAM 20 %, flash 34 %) |
| `tinyml/` | Feature builder, training / quantisation script, int8 model, `results.md` | trained; 3.6 KB int8 model |
| `functions/` | Cloud Functions: risk scoring (Isolation Forest + rules), signed commands and bundles, daily aggregates, watchdog, notifications, Telegram / Calendar / Sheets integrations | `tsc --noEmit` clean |
| `bridge/` | MQTT → Firestore bridge for Cloud Run: schema validation, replay guard, hash-chain check | `tsc --noEmit` clean |
| `firestore/` | Security rules, indexes, 28 rule tests | 28/28 pass in the emulator |
| `web-demo/` | Dashboard (deployed to https://iot-final-sem.web.app), live mode, demo dataset, seed and read-back tools | deployed |
| `simulator/` | Virtual lock that drives the real MQTT / Firestore / Telegram path | run end to end |
| `hardware/` | Pin map, block diagram, bill of materials | — |
| `docs/` | Setup guide, test plan and log, user manual, screenshots | — |
| `report/` | Report build scripts, figures, final PDF and Word report | — |

## Pipeline

```
Sensors → ESP32-S3 (or simulator) → MQTT/TLS (HiveMQ) → Cloud Firestore → Web dashboard
                                                   ↘ Telegram bot alerts
```

## Run it

```bash
# 1. Dashboard locally
open web-demo/index.html

# 2. Simulator (needs `firebase login` for Firestore writes)
cd simulator && npm install
node virtual_lock.mjs            # full scenario
node virtual_lock.mjs night      # night-attack scenario only
TELEGRAM_BOT_TOKEN=... TELEGRAM_CHAT_ID=... node virtual_lock.mjs night   # with Telegram alerts

# 3. Load the demonstration dataset into Firestore
cd web-demo && npm install && node seed_firestore_rest.mjs iot-final-sem

# 4. Firmware
pio run -d firmware                      # build; add -t upload to flash

# 5. TinyML
python tinyml/train_autoencoder.py        # retrains, regenerates firmware/src/model_data.*

# 6. Security-rule tests (needs Java)
firebase emulators:exec --only firestore --project demo-smartlock "node --test firestore/test/rules.test.mjs"
```

See `docs/setup.md` for full deployment and `simulator/README.md` for the screenshot guide.

## Notes
- The demonstration dataset (`web-demo/seed.json`) is synthetic: a five-person household over 14 days with injected anomalies.
- The simulator's anomaly scores come from the rule weights, standing in for the int8 TinyML model, and its log says so.
- No credentials are stored in this repository; Firebase access uses the developer's local `firebase login`.
