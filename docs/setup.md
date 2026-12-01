# Setup guide

## 1. Cloud (Firebase project `iot-final-sem`)
```bash
npm install -g firebase-tools && firebase login
firebase deploy --only firestore            # rules + indexes
firebase functions:secrets:set LOCK_SIGNING_KEY < lock_signing_key.pem   # Ed25519 private key (PEM)
firebase functions:secrets:set TELEGRAM_BOT_TOKEN
firebase deploy --only functions,hosting
```
Generate the signing key pair once:
```bash
openssl genpkey -algorithm ed25519 -out lock_signing_key.pem
openssl pkey -in lock_signing_key.pem -pubout -outform DER | tail -c 32 | xxd -p -c 64   # → BUNDLE_PUBKEY_HEX
```

## 2. Broker and bridge
Create a HiveMQ Cloud Serverless cluster, add one credential per lock (permission: publish/subscribe only under
`home/<site>/lock/<device>/#`) and one for the bridge. Deploy the bridge:
```bash
gcloud run deploy smartlock-bridge --source bridge --region asia-southeast1 --min-instances 1 \
  --set-env-vars MQTT_URL=mqtts://<cluster>:8883,MQTT_USER=bridge --set-secrets MQTT_PASS=bridge-mqtt-pass:latest
```

## 3. Firmware
```bash
cp firmware/include/secrets.example.h firmware/include/secrets.h   # Wi-Fi, broker, BUNDLE_PUBKEY_HEX
pio run -d firmware -t upload && pio device monitor -d firmware
```
First boot: hold the BOOT button to open the 5-minute claim window, type the OLED code into the dashboard.

## 4. TinyML (optional retraining)
```bash
pip install tensorflow==2.16.2 numpy
python tinyml/train_autoencoder.py     # rewrites firmware/src/model_data.{h,cpp} and tinyml/results.md
```

## 5. Demo without hardware
`simulator/virtual_lock.mjs` stands in for the ESP32 and drives the same MQTT/Firestore/Telegram path — see `simulator/README.md`.
