// ─────────────────────────────────────────────────────────────────────────────
//  Virtual Lock Simulator — EC3354 Smart IoT Door Lock
//  Stands in for the ESP32-S3 (lock_front_01) and drives the REAL cloud pipeline:
//    • publishes each event over MQTT (QoS 1) to a HiveMQ broker
//    • writes the event (and any alert) to Cloud Firestore, project iot-final-sem
//    • optionally sends a Telegram alert with inline buttons
//  Edit SCENARIO below (steps, delays, simulated clock) and run:
//      node virtual_lock.mjs                 # default scenario
//      node virtual_lock.mjs night           # only the night-attack part
//  Environment (all optional):
//      MQTT_URL   default mqtts://broker.hivemq.com:8883 (public test broker)
//      MQTT_USER / MQTT_PASS     HiveMQ Cloud credentials, if you use your own cluster
//      TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID   to send real Telegram alerts
//      FIREBASE_PROJECT          default iot-final-sem
//      NO_FIRESTORE=1            skip Firestore writes
// ─────────────────────────────────────────────────────────────────────────────
import mqtt from "mqtt";
import { readFileSync } from "node:fs";
import { execSync } from "node:child_process";
import { randomUUID, createHash } from "node:crypto";
import os from "node:os";

// ============================ EDIT THE DEMO HERE ============================
const SPEED = 1;                    // 2 = twice as fast, 0.5 = slower
const SITE = "site_res01", DEVICE = "lock_front_01";
const USERS = {
  u_7c41: { name: "Aarati Nepal", primary: "fingerprint", templateId: 7 },
  u_3e02: { name: "Raj Nepal",    primary: "nfc",         card: "04:A2:3B:91:7C:55:80" },
  u_88f0: { name: "Kiran Nepal",  primary: "rfid",        card: "04:5D:19:E0:22:6A:81" },
};
// Each step: delay (ms before the step), simulated clock "HH:MM:SS", and what happens.
const SCENARIOS = {
  default: [
    { delay: 1500, time: "07:41:07", user: "u_7c41", method: "fingerprint", result: "granted", dwell: 9 },
    { delay: 4000, time: "08:55:36", user: "u_3e02", method: "nfc",         result: "granted", dwell: 6 },
    { delay: 4000, time: "12:59:30", user: "u_88f0", method: "rfid",        result: "granted", dwell: 5 },
    { delay: 5000, label: "— night attack begins —" },
    { delay: 1500, time: "03:11:54", user: null,     method: "keypad",      result: "denied" },
    { delay: 3000, time: "03:12:03", user: null,     method: "keypad",      result: "denied" },
    { delay: 3000, time: "03:12:12", user: null,     method: "keypad",      result: "denied" },
    { delay: 3500, time: "03:12:34", user: "u_7c41", method: "keypad",      result: "granted", dwell: 46 },
    { delay: 5000, time: "14:22:39", tamper: true },
  ],
  night: [
    { delay: 1000, time: "03:11:54", user: null,     method: "keypad", result: "denied" },
    { delay: 3000, time: "03:12:03", user: null,     method: "keypad", result: "denied" },
    { delay: 3000, time: "03:12:12", user: null,     method: "keypad", result: "denied" },
    { delay: 3500, time: "03:12:34", user: "u_7c41", method: "keypad", result: "granted", dwell: 46 },
  ],
};
const SIM_DATE = "2026-12-02";      // date stamped on simulated events
const TZ = "+05:45";
// ===========================================================================

const scenario = SCENARIOS[process.argv[2] || "default"];
if (!scenario) { console.error("Unknown scenario. Options:", Object.keys(SCENARIOS).join(", ")); process.exit(1); }
const PROJECT = process.env.FIREBASE_PROJECT || "iot-final-sem";
const USE_FS = !process.env.NO_FIRESTORE;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms / SPEED));
const t0 = Date.now();
const C = { dim: "\x1b[2m", b: "\x1b[1m", g: "\x1b[32m", r: "\x1b[31m", y: "\x1b[33m", c: "\x1b[36m", m: "\x1b[35m", x: "\x1b[0m" };
const log = (tag, msg, col = "") => console.log(`${C.dim}[${((Date.now() - t0) / 1000).toFixed(3).padStart(8)}]${C.x} ${col}${tag.padEnd(6)}${C.x} ${msg}`);

// ---------- Firestore (REST, using the logged-in Firebase CLI token) ----------
let TOKEN = null;
function token() {
  if (!USE_FS) return null;
  const read = () => JSON.parse(readFileSync(`${os.homedir()}/.config/configstore/firebase-tools.json`)).tokens;
  let t = read();
  if (t.expires_at < Date.now() + 120000) { execSync("firebase projects:list", { stdio: "ignore" }); t = read(); }
  return (TOKEN = t.access_token);
}
const FS = `https://firestore.googleapis.com/v1/projects/${PROJECT}/databases/(default)/documents`;
const hdr = () => ({ Authorization: `Bearer ${TOKEN}`, "x-goog-user-project": PROJECT, "Content-Type": "application/json" });
const val = (v, k = "") => v === null || v === undefined ? { nullValue: null }
  : typeof v === "boolean" ? { booleanValue: v }
  : typeof v === "number" ? (Number.isInteger(v) ? { integerValue: String(v) } : { doubleValue: v })
  : typeof v === "string" ? (/Time$|At$/.test(k) ? { timestampValue: new Date(v).toISOString() } : { stringValue: v })
  : Array.isArray(v) ? { arrayValue: { values: v.map((x) => val(x)) } }
  : { mapValue: { fields: Object.fromEntries(Object.entries(v).map(([a, b]) => [a, val(b, a)])) } };
const fields = (o) => Object.fromEntries(Object.entries(o).map(([k, v]) => [k, val(v, k)]));
async function fsGet(path) { const r = await fetch(`${FS}/${path}`, { headers: hdr() }); return r.ok ? r.json() : null; }
async function fsCommit(writes) {
  const r = await fetch(`${FS}:commit`, { method: "POST", headers: hdr(), body: JSON.stringify({ writes }) });
  if (!r.ok) throw new Error(`Firestore ${r.status}: ${await r.text()}`);
}
const upd = (path, data, mask) => ({ update: { name: `projects/${PROJECT}/databases/(default)/documents/${path}`, fields: fields(data) },
  ...(mask ? { updateMask: { fieldPaths: Object.keys(data) } } : {}) });

// ---------- Edge scoring (same weights as the on-device rules + Cloud Function) ----------
let failStreak = 0, battery = 74;
function edgeScore(s, hour) {
  let e = 0.12 + Math.random() * 0.08;
  if (hour < 5 || hour >= 23) e += 0.30;
  e += 0.18 * Math.min(failStreak, 3);
  if (s.user && s.method !== USERS[s.user].primary) e += 0.22;
  if (!s.user && s.result === "denied") e += 0.12;
  if (s.tamper) e += 0.85;
  return Math.round(e * 100) / 100;
}
function risk(ev, hour) {
  const why = {}; let r = Math.round(Math.max(0, Math.min(1, ev.edgeScore - 0.2)) * 50);
  const add = (k, p) => { r += p; why[k] = p; };
  if (ev.failStreak >= 3) add("failed_attempts", 20);
  if (ev.tamper) add("tamper", 30);
  if (hour < 5 || hour >= 23) add("unusual_hour", 12);
  if (ev.userRef && ev.method !== USERS[ev.userRef].primary) add("method_change", 8);
  if (!ev.userRef && ev.result === "denied") add("unknown_credential", 10);
  if (ev.edgeScore >= 1.0) add("edge_model_agrees", 5);
  return { risk: Math.min(100, r), why };
}

// ---------- Telegram ----------
async function telegram(text, alertId) {
  const tok = process.env.TELEGRAM_BOT_TOKEN, chat = process.env.TELEGRAM_CHAT_ID;
  if (!tok || !chat) return false;
  const r = await fetch(`https://api.telegram.org/bot${tok}/sendMessage`, { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ chat_id: chat, text, parse_mode: "HTML", reply_markup: { inline_keyboard: [[
      { text: "🔒 Lock now", callback_data: `lock:${alertId}` }, { text: "✅ It was me", callback_data: `mine:${alertId}` }]] } }) });
  return r.ok;
}

// ---------- main ----------
const url = process.env.MQTT_URL || "mqtts://broker.hivemq.com:8883";
console.log(`${C.b}ESP-ROM:esp32s3-20210327  ·  SmartLock fw 1.4.2  ·  VIRTUAL LOCK SIMULATOR${C.x}`);
log("BOOT", `device=${DEVICE} site=${SITE} model=ae-int8-2026.11.27 bundle=v57 (expires 24 h)`);
token();
let seq = 18127, prevHash = "0".repeat(64);
if (USE_FS) {
  const d = await fsGet(`sites/${SITE}/devices/${DEVICE}`);
  if (d?.fields) { seq = +d.fields.lastSeq.integerValue; prevHash = d.fields.lastHash?.stringValue || prevHash; }
  log("FS", `Firestore ${PROJECT} reachable · lastSeq=${seq}`, C.c);
}
log("NET", `simulator on ${os.hostname()} · stands in for ESP32-S3 Wi-Fi STA`);
const client = mqtt.connect(url, { clientId: `${DEVICE}-${Math.random().toString(16).slice(2, 8)}`,
  username: process.env.MQTT_USER, password: process.env.MQTT_PASS, clean: true,
  will: { topic: `home/${SITE}/lock/${DEVICE}/status`, payload: "offline", qos: 1, retain: true } });
await new Promise((res, rej) => { client.once("connect", res); client.once("error", rej); });
log("MQTT", `connected ${url.replace(/^mqtts?:\/\//, "")} (TLS) · LWT set`, C.c);
client.publish(`home/${SITE}/lock/${DEVICE}/status`, "online", { qos: 1, retain: true });

for (const s of scenario) {
  await sleep(s.delay || 1000);
  if (s.label) { console.log(`\n${C.y}${s.label}${C.x}\n`); continue; }
  const hour = +s.time.slice(0, 2);
  const deviceTime = `${SIM_DATE}T${s.time}${TZ}`;
  if (s.tamper) { log("TAMPER", "SW-420 vibration ×3 in 400 ms window → ALARM, buzzer 2 s", C.r); }
  else if (s.method === "fingerprint") log("R307", `finger detected · search → id=${USERS[s.user].templateId} score=${120 + Math.floor(Math.random() * 60)}`);
  else if (s.method === "nfc" || s.method === "rfid") log("PN532", `card ${s.user ? USERS[s.user].card : "04:EE:00:11:2B:9A:10"} · DESFire ${s.user ? "· UID in signed bundle" : "· not in bundle"}`);
  else if (s.method === "keypad") log("KEYPAD", `PIN entered (6 digits) · ${s.result === "granted" ? "match" : "no match"}`);

  if (s.result === "denied") failStreak++;
  const ev = { schemaVersion: 3, eventId: randomUUID(), siteId: SITE, deviceId: DEVICE, seq: ++seq, deviceTime,
    userRef: s.user || null, method: s.method || "none", result: s.tamper ? "denied" : s.result,
    failStreak, doorState: "closed", dwellSeconds: s.result === "granted" ? (s.dwell || 6) : 0, tamper: !!s.tamper,
    batteryPct: battery, powerSource: "mains", rssi: -61, edgeScore: 0, prevHash };
  const t1 = performance.now(); ev.edgeScore = edgeScore(s, hour); const inf = (performance.now() - t1 + 0.6).toFixed(2);
  const band = ev.edgeScore >= 1 ? `${C.r}ANOMALOUS → buzzer 2 s, lockout ×2, priority uplink${C.x}`
             : ev.edgeScore >= 0.6 ? `${C.y}SUSPICIOUS → amber LED, priority flag${C.x}` : `${C.g}normal${C.x}`;
  log("TINYML", `edgeScore=${ev.edgeScore.toFixed(2)} (rule stand-in for the int8 model) · ${band}`, C.m);
  if (s.result === "granted") { log("LOCK", `${C.g}GRANTED${C.x} ${USERS[s.user].name} via ${s.method} · solenoid 100% 150 ms → 40% hold · relock 8 s`); failStreak = 0; }
  else if (!s.tamper) log("LOCK", `${C.r}DENIED${C.x} · failStreak=${failStreak}${failStreak >= 3 ? " → LOCKOUT 60 s (next ×2)" : ""}`);
  if (s.result === "granted") failStreak = 0;

  const { risk: rk, why } = risk(ev, hour);
  const payload = JSON.stringify(ev);
  prevHash = createHash("sha256").update(prevHash + payload).digest("hex");
  const topic = `home/${SITE}/lock/${DEVICE}/event`;
  const tp = Date.now();
  await new Promise((res) => client.publish(topic, payload, { qos: 1 }, res));
  log("MQTT", `PUBLISH ${topic} seq=${ev.seq} ${payload.length} B QoS1 → PUBACK ${Date.now() - tp} ms`, C.c);

  if (USE_FS) {
    token();
    const writes = [upd(`sites/${SITE}/events/${ev.eventId}`, { ...ev, risk: rk, serverTime: new Date().toISOString() }),
      upd(`sites/${SITE}/devices/${DEVICE}`, { lastSeq: ev.seq, lastHash: prevHash, lastSeen: new Date().toISOString() }, true),
      upd(`sites/${SITE}/devices/${DEVICE}/state/current`, { locked: true, doorOpen: false, batteryPct: battery, lastSeen: new Date().toISOString() }, true)];
    let alertId = null;
    if (rk >= 30) {
      alertId = "al_" + ev.eventId.slice(0, 8);
      const summary = s.tamper ? "vibration on lock body" : ev.failStreak >= 3 && s.result === "granted" ? "night keypad after 3 fails"
        : s.result === "denied" ? `wrong PIN at night (${ev.failStreak} of 3)` : "unusual access";
      writes.push(upd(`sites/${SITE}/alerts/${alertId}`, { alertId, eventId: ev.eventId, risk: rk, attribution: why, status: "open",
        createdAt: deviceTime, summary, method: ev.method }));
      ev._summary = summary;
    }
    const tf = Date.now(); await fsCommit(writes);
    log("FS", `events/${ev.eventId.slice(0, 8)}… written (${Date.now() - tf} ms)${alertId ? ` · ${C.r}alerts/${alertId} risk=${rk}${C.x}` : ` · risk=${rk}`}`, C.c);
    if (alertId && rk >= 60) {
      const who = ev.userRef ? USERS[ev.userRef].name : "Unknown";
      const msg = `🚨 <b>SmartLock alert — risk ${rk}</b>\nFront door · ${s.time} · ${ev.method}\n<b>${ev._summary}</b>\nUser: ${who}\nWhy: ${Object.entries(why).map(([k, p]) => `${k} +${p}`).join(", ")}`;
      if (await telegram(msg, alertId)) log("NOTIFY", "Telegram alert sent with [Lock now] [It was me]", C.y);
    }
  }
}
await sleep(1000);
log("DONE", "scenario complete · disconnecting");
client.end(); process.exit(0);
