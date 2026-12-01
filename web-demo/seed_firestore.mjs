// Loads the demonstration dataset (seed.json) into a real Firestore project so the
// Firebase console shows genuine documents for the report and the video.
//
// Usage:
//   npm i firebase-admin
//   export GOOGLE_APPLICATION_CREDENTIALS=/path/to/service-account.json
//   node seed_firestore.mjs            # or, after `firebase login`, no key needed
//
// Collections written (matches Figure 10 of the report):
//   sites/site_res01, .../devices/lock_front_01, .../devices/lock_front_01/state/current,
//   .../users/{userRef}, .../events/{eventId}, .../alerts/{alertId}, .../daily/{date}, community/{id}
import { readFileSync } from "node:fs";
import os from "node:os";
import { initializeApp, applicationDefault } from "firebase-admin/app";
import { getFirestore, Timestamp } from "firebase-admin/firestore";

// Credentials: a service-account key (GOOGLE_APPLICATION_CREDENTIALS), or else the
// access token of the logged-in Firebase CLI (`firebase login`).
function cliCredential() {
  const t = JSON.parse(readFileSync(`${os.homedir()}/.config/configstore/firebase-tools.json`)).tokens;
  return { getAccessToken: async () => ({ access_token: t.access_token,
                                          expires_in: Math.floor((t.expires_at - Date.now()) / 1000) }) };
}
const projectId = process.env.FIREBASE_PROJECT || "iot-final-sem";
initializeApp({ projectId,
  credential: process.env.GOOGLE_APPLICATION_CREDENTIALS ? applicationDefault() : cliCredential() });
const db = getFirestore();
const D = JSON.parse(readFileSync(new URL("./seed.json", import.meta.url)));
const site = db.doc(`sites/${D.site.siteId}`);
const ts = (iso) => Timestamp.fromDate(new Date(iso));

const writes = [];
writes.push([site, { name: D.site.name, timezone: D.site.timezone, profileType: "residence" }]);
const dev = site.collection("devices").doc("lock_front_01");
writes.push([dev, { model: "ESP32-S3-DevKitC-1", firmware: D.state.firmware, modelVersion: D.state.modelVersion,
  bundleVersion: D.state.bundleVersion, lastSeen: ts(D.state.lastSeen), lastSeq: D.events.at(-1).seq }]);
writes.push([dev.collection("state").doc("current"), { ...D.state, lastSeen: ts(D.state.lastSeen) }]);
for (const u of D.users) writes.push([site.collection("users").doc(u.userRef), u]);
for (const e of D.events) {
  const { _note, userName, ...doc } = e;
  writes.push([site.collection("events").doc(e.eventId), { ...doc, deviceTime: ts(e.deviceTime), serverTime: ts(e.deviceTime) }]);
}
for (const a of D.alerts) writes.push([site.collection("alerts").doc(a.alertId), { ...a, createdAt: ts(a.createdAt) }]);
for (const d of D.daily) writes.push([site.collection("daily").doc(d.date), d]);
D.community.forEach((c, i) => writes.push([db.collection("community").doc(`post_${i + 1}`), c]));

for (let i = 0; i < writes.length; i += 400) {          // batches of ≤ 500 writes
  const b = db.batch();
  writes.slice(i, i + 400).forEach(([ref, data]) => b.set(ref, data));
  await b.commit();
}
console.log(`Seeded ${writes.length} documents (${D.events.length} events, ${D.alerts.length} alerts).`);
