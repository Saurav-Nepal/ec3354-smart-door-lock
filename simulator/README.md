# Virtual Lock Simulator — screenshot guide

Stands in for the ESP32-S3 and drives the real pipeline: MQTT (HiveMQ) → Firestore (`iot-final-sem`) → Telegram.
Edit the `SCENARIO` block at the top of `virtual_lock.mjs` (steps, delays, simulated times, users).

```bash
cd final_system_report/simulator
node virtual_lock.mjs            # full scenario (~40 s)
node virtual_lock.mjs night      # just the 3-wrong-PIN night attack (~15 s)
```

## Screenshots to take

| Report figure | Open this first | Then run |
|---|---|---|
| Fig 8 – device log | Make the terminal full-screen, dark theme | `node virtual_lock.mjs` |
| Fig 13 – HiveMQ broker | https://www.hivemq.com/demos/websocket-client/ → Connect (defaults) → Add New Topic Subscription `home/site_res01/lock/#` | `node virtual_lock.mjs night` |
| Fig 12 / video – Firestore live | Firebase console → Firestore → `sites/site_res01/alerts` (real-time updates on) | `node virtual_lock.mjs night` |
| Fig 23 – TinyML action | Terminal, crop to the `TINYML … ANOMALOUS` lines | `node virtual_lock.mjs night` |
| Fig 25 – Telegram | See below | `node virtual_lock.mjs night` |

## Telegram (2 minutes)
1. In Telegram open **@BotFather** → `/newbot` → copy the token.
2. Send any message to your new bot, then open
   `https://api.telegram.org/bot<TOKEN>/getUpdates` and copy `"chat":{"id": …}`.
3. Run:
   ```bash
   TELEGRAM_BOT_TOKEN=<token> TELEGRAM_CHAT_ID=<id> node virtual_lock.mjs night
   ```

## Options
- `SPEED` at the top of the file: 2 = twice as fast, 0.5 = slower (good for video).
- `MQTT_URL`, `MQTT_USER`, `MQTT_PASS`: use your own HiveMQ Cloud cluster instead of the public broker.
- `NO_FIRESTORE=1`: MQTT only.
- If Firestore writes fail with 401, run `firebase login` again.
