# Smart IoT Door Lock — EC3354 Final System Prototype

EC3354 IoT Smart Application Development · Nilai University · Group project

**Team:** Saurav Nepal (00021368) · Shweath Gaire (00021370) · Alan Gaire (00021344) · Raunak Dahal (00021363)

A connected door lock that authenticates with fingerprint, RFID/NFC card or PIN, records every attempt as an event,
publishes it over MQTT, stores it in Cloud Firestore, scores it for anomalies, and shows it on a live web dashboard
with Telegram alerts.

- **Live dashboard:** https://iot-final-sem.web.app
- **Cloud database:** Google Cloud Firestore, project `iot-final-sem`, region asia-southeast1
- **Report:** [`report/EC3354_Final_System_Report_Group.pdf`](report/EC3354_Final_System_Report_Group.pdf)

## Repository layout

| Folder | What it contains |
|---|---|
| `simulator/` | Virtual lock that stands in for the ESP32-S3 and drives the real pipeline: MQTT publishes to HiveMQ, writes to Firestore, Telegram alerts. Scenario, delays and times are editable at the top of `virtual_lock.mjs`. |
| `web-demo/` | The web dashboard (`index.html`), the demonstration dataset generator, Firestore seed scripts, and the Firestore read-back tool. |
| `report/` | Scripts that generate every diagram and build the report (PDF + Word), plus the final report itself. |
| `docs/screenshots/` | Live captures used as evidence. |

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

# 4. Rebuild the report
cd report && python3 make_figures.py && python3 make_spec.py
```

See `simulator/README.md` for the screenshot guide.

## Notes
- The demonstration dataset (`web-demo/seed.json`) is synthetic: a five-person household over 14 days with injected anomalies.
- The simulator's anomaly scores come from the rule weights, standing in for the int8 TinyML model, and its log says so.
- No credentials are stored in this repository; Firebase access uses the developer's local `firebase login`.
