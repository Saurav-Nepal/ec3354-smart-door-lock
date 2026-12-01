// Seeds Firestore through the REST API using the logged-in Firebase CLI token
// (`firebase login`), so no service-account key is needed.
//   node seed_firestore_rest.mjs [projectId]
import { readFileSync } from "node:fs";
import os from "node:os";

const PROJECT = process.argv[2] || process.env.FIREBASE_PROJECT || "iot-final-sem";
const cfg = JSON.parse(readFileSync(`${os.homedir()}/.config/configstore/firebase-tools.json`));
if (cfg.tokens.expires_at < Date.now() + 60000) throw new Error("CLI token expired: run any firebase command (e.g. `firebase projects:list`) to refresh it");
const TOKEN = cfg.tokens.access_token;
const D = JSON.parse(readFileSync(new URL("./seed.json", import.meta.url)));
const ROOT = `projects/${PROJECT}/databases/(default)/documents`;
const isoRe = /^\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d)?([+-]\d\d:\d\d|Z)?$/;

function val(v, key = "") {
  if (v === null || v === undefined) return { nullValue: null };
  if (typeof v === "boolean") return { booleanValue: v };
  if (typeof v === "number") return Number.isInteger(v) ? { integerValue: String(v) } : { doubleValue: v };
  if (typeof v === "string") {
    if (isoRe.test(v) && /time|At|lastSeen|Expires/i.test(key)) return { timestampValue: new Date(v).toISOString() };
    return { stringValue: v };
  }
  if (Array.isArray(v)) return { arrayValue: { values: v.map((x) => val(x)) } };
  return { mapValue: { fields: fields(v) } };
}
const fields = (o) => Object.fromEntries(Object.entries(o).map(([k, v]) => [k, val(v, k)]));

const docs = [];
const put = (path, data) => docs.push({ update: { name: `${ROOT}/${path}`, fields: fields(data) } });
const site = `sites/${D.site.siteId}`, dev = `${site}/devices/lock_front_01`;
put(site, { name: D.site.name, timezone: D.site.timezone, profileType: "residence" });
put(dev, { model: "ESP32-S3-DevKitC-1", firmware: D.state.firmware, modelVersion: D.state.modelVersion,
  bundleVersion: D.state.bundleVersion, lastSeen: D.state.lastSeen, lastSeq: D.events.at(-1).seq,
  lastHash: D.events.at(-1).prevHash });
put(`${dev}/state/current`, D.state);
for (const u of D.users) put(`${site}/users/${u.userRef}`, u);
for (const e of D.events) {
  const { _note, userName, ...doc } = e;
  put(`${site}/events/${e.eventId}`, { ...doc, serverTime: e.deviceTime });
}
for (const a of D.alerts) put(`${site}/alerts/${a.alertId}`, a);
for (const d of D.daily) put(`${site}/daily/${d.date}`, d);
D.community.forEach((c, i) => put(`community/post_${i + 1}`, c));

for (let i = 0; i < docs.length; i += 400) {
  const r = await fetch(`https://firestore.googleapis.com/v1/projects/${PROJECT}/databases/(default)/documents:commit`, {
    method: "POST", headers: { Authorization: `Bearer ${TOKEN}`, "Content-Type": "application/json",
                               "x-goog-user-project": PROJECT },
    body: JSON.stringify({ writes: docs.slice(i, i + 400) }) });
  if (!r.ok) throw new Error(`${r.status} ${await r.text()}`);
}
console.log(`Seeded ${docs.length} documents into ${PROJECT} (${D.events.length} events, ${D.alerts.length} alerts, ${D.daily.length} daily aggregates).`);
