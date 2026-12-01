// Cloud Functions for the Smart IoT Door Lock (Table 10 of the report).
import { createPrivateKey, randomBytes, sign } from "node:crypto";
import { initializeApp } from "firebase-admin/app";
import { FieldValue, getFirestore, Timestamp } from "firebase-admin/firestore";
import { getMessaging } from "firebase-admin/messaging";
import { defineSecret } from "firebase-functions/params";
import { onDocumentCreated, onDocumentWritten } from "firebase-functions/v2/firestore";
import { onRequest } from "firebase-functions/v2/https";
import { onSchedule } from "firebase-functions/v2/scheduler";
import { AccessEvent, buildFeatures, hourOf, hourZ, Profile } from "./features";
import { fit, Forest, score as forestScore } from "./iforest";
import { telegramSend } from "./integrations/telegram";

initializeApp();
const db = getFirestore();
const REGION = "asia-southeast1";
const SIGNING_KEY = defineSecret("LOCK_SIGNING_KEY");        // Ed25519 private key (PEM)
const TELEGRAM_TOKEN = defineSecret("TELEGRAM_BOT_TOKEN");

const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v));

async function profileOf(siteId: string, userRef: string | null): Promise<Profile | undefined> {
  if (!userRef) return undefined;
  const d = await db.doc(`sites/${siteId}/users/${userRef}`).get();
  return d.get("profile") as Profile | undefined;
}

// ------------------------------------------------------------------ scoreEvent
export const scoreEvent = onDocumentCreated({ document: "sites/{siteId}/events/{eventId}", region: REGION }, async (e) => {
  const ev = e.data?.data() as AccessEvent | undefined;
  if (!ev) return;
  const { siteId, eventId } = e.params;
  const site = db.doc(`sites/${siteId}`);
  const histSnap = await site.collection("events").where("seq", "<", ev.seq).orderBy("seq", "desc").limit(8).get();
  const history = histSnap.docs.map((d) => d.data() as AccessEvent).reverse();
  const profile = await profileOf(siteId, ev.userRef);
  const f = buildFeatures(ev, history, profile);

  const forestDoc = await site.collection("models").doc("iforest").get();
  const forest = forestDoc.exists ? (JSON.parse(forestDoc.get("json")) as Forest) : null;
  const s = forest ? forestScore(f, forest) : 0.5;           // cold start: rule-only mode
  let risk = Math.round(clamp((s - 0.5) / 0.5, 0, 1) * 60);
  const why: Record<string, number> = { behavioural_model: risk };
  const add = (k: string, p: number) => { risk += p; why[k] = p; };
  if (ev.failStreak >= 3) add("failed_attempts", 20);
  if (ev.tamper) add("tamper", 30);
  if (hourOf(ev.deviceTime) < 5 || hourOf(ev.deviceTime) >= 23) add("unusual_hour", 12);
  if (profile && ev.method !== profile.primaryMethod) add("method_change", 8);
  if (hourZ(ev, profile) > 3) add("hour_z_gt_3", 12);
  if (!ev.userRef && ev.result === "denied") add("unknown_credential", 10);
  if (ev.dwellSeconds > 300) add("door_ajar", 25);
  if (ev.edgeScore >= 1.0) add("edge_model_agrees", 5);
  risk = Math.min(100, risk);
  await e.data!.ref.update({ risk, cloudScore: s });
  if (risk >= 30) {
    await site.collection("alerts").doc(`al_${eventId.slice(0, 8)}`).set({
      alertId: `al_${eventId.slice(0, 8)}`, eventId, risk, attribution: why, status: "open",
      method: ev.method, userRef: ev.userRef, createdAt: Timestamp.fromDate(new Date(ev.deviceTime)),
    });
  }
});

// ------------------------------------------------------------------ validateCommand
export const validateCommand = onDocumentCreated(
  { document: "sites/{siteId}/commands/{cmdId}", region: REGION, secrets: [SIGNING_KEY] },
  async (e) => {
    const cmd = e.data?.data();
    if (!cmd) return;
    const { siteId } = e.params;
    const member = await db.doc(`memberships/${cmd.issuedBy}`).get();
    if (member.get(siteId) !== "admin" || cmd.mfa !== true) {
      await e.data!.ref.update({ status: "rejected", reason: "admin with MFA required" });
      return;
    }
    const nonce = randomBytes(9).toString("base64url");
    const exp = Math.floor(Date.now() / 1000) + 10;                       // 10 s time-to-live
    const msg = `${cmd.action}|${nonce}|${exp}|${cmd.deviceId}`;
    const sig = sign(null, Buffer.from(msg), createPrivateKey(SIGNING_KEY.value())).toString("hex");
    await e.data!.ref.update({ status: "approved", signed: { action: cmd.action, nonce, exp, sig } });
  },
);

// ------------------------------------------------------------------ dailyAggregate (+ nightly model refit)
export const dailyAggregate = onSchedule({ schedule: "10 0 * * *", timeZone: "Asia/Kathmandu", region: REGION }, async () => {
  const sites = await db.collection("sites").get();
  const since = new Date(Date.now() - 30 * 86400_000).toISOString();
  for (const site of sites.docs) {
    const evs = (await site.ref.collection("events").where("deviceTime", ">=", since).orderBy("deviceTime").get()).docs.map(
      (d) => d.data() as AccessEvent);
    const byDay: Record<string, { granted: number; denied: number; byHour: number[]; byMethod: Record<string, number>; batteryMin: number }> = {};
    for (const ev of evs) {
      const day = ev.deviceTime.slice(0, 10);
      const a = (byDay[day] ??= { granted: 0, denied: 0, byHour: new Array(24).fill(0), byMethod: {}, batteryMin: 100 });
      a[ev.result]++;
      a.byHour[Math.floor(hourOf(ev.deviceTime))]++;
      a.byMethod[ev.method] = (a.byMethod[ev.method] ?? 0) + 1;
      a.batteryMin = Math.min(a.batteryMin, ev.batteryPct);
    }
    const batch = db.batch();
    for (const [day, a] of Object.entries(byDay)) batch.set(site.ref.collection("daily").doc(day), { date: day, ...a });
    // Per-user learned profile (self-tuning access profile, design §8.2)
    const users: Record<string, number[]> = {};
    for (const ev of evs) if (ev.userRef && ev.result === "granted") (users[ev.userRef] ??= []).push(hourOf(ev.deviceTime));
    for (const [u, hs] of Object.entries(users)) {
      const ang = hs.map((h) => (2 * Math.PI * h) / 24);
      const mean = ((Math.atan2(avg(ang.map(Math.sin)), avg(ang.map(Math.cos))) * 24) / (2 * Math.PI) + 24) % 24;
      const dev = hs.map((h) => Math.min(Math.abs(h - mean), 24 - Math.abs(h - mean)));
      const methods = evs.filter((e) => e.userRef === u).map((e) => e.method);
      const primaryMethod = mode(methods);
      batch.set(site.ref.collection("users").doc(u), { profile: { mean, std: Math.max(std(dev) + 1, 1), primaryMethod } }, { merge: true });
    }
    // Refit the Isolation Forest once ≥ 200 events exist (cold-start rule-only mode before that)
    if (evs.length >= 200) {
      const X = evs.map((ev, i) => buildFeatures(ev, evs.slice(Math.max(0, i - 8), i)));
      batch.set(site.ref.collection("models").doc("iforest"), { json: JSON.stringify(fit(X)), fittedAt: FieldValue.serverTimestamp(), n: X.length });
    }
    await batch.commit();
  }
});
const avg = (a: number[]) => a.reduce((s, x) => s + x, 0) / Math.max(a.length, 1);
const std = (a: number[]) => Math.sqrt(avg(a.map((x) => (x - avg(a)) ** 2)));
const mode = (a: string[]) => Object.entries(a.reduce<Record<string, number>>((m, x) => ((m[x] = (m[x] ?? 0) + 1), m), {})).sort((x, y) => y[1] - x[1])[0]?.[0] ?? "fingerprint";

// ------------------------------------------------------------------ deviceWatchdog
export const deviceWatchdog = onSchedule({ schedule: "every 1 minutes", region: REGION }, async () => {
  const cutoff = Timestamp.fromMillis(Date.now() - 3 * 60_000);             // 3 missed heartbeats
  const stale = await db.collectionGroup("devices").where("lastSeen", "<", cutoff).where("online", "==", true).get();
  for (const d of stale.docs) {
    await d.ref.update({ online: false });
    await d.ref.parent.parent!.collection("alerts").add({
      risk: 70, status: "open", summary: "lock stopped reporting", attribution: { device_silent: 70 },
      createdAt: FieldValue.serverTimestamp(), deviceId: d.id,
    });
  }
});

// ------------------------------------------------------------------ notify
export const notify = onDocumentWritten(
  { document: "sites/{siteId}/alerts/{alertId}", region: REGION, secrets: [TELEGRAM_TOKEN] },
  async (e) => {
    const before = e.data?.before.data(), a = e.data?.after.data();
    if (!a || before || a.risk < 60) return;                                // new alerts with risk ≥ 60 only
    const site = await db.doc(`sites/${e.params.siteId}`).get();
    const why = Object.entries(a.attribution ?? {}).map(([k, v]) => `${k} +${v}`).join(", ");
    const text = `🚨 <b>SmartLock alert — risk ${a.risk}</b>\n${site.get("name") ?? e.params.siteId} · ${a.method ?? ""}\n` +
      `<b>${a.summary ?? "unusual access"}</b>\nWhy: ${why}`;
    for (const chatId of (site.get("telegramChats") as string[] | undefined) ?? [])
      await telegramSend(TELEGRAM_TOKEN.value(), chatId, text, e.params.alertId);
    const tokens = (site.get("fcmTokens") as string[] | undefined) ?? [];
    if (tokens.length)
      await getMessaging().sendEachForMulticast({ tokens, notification: { title: `SmartLock risk ${a.risk}`, body: a.summary ?? why } });
    if (a.risk >= 80) await db.collection("mail").add({ to: site.get("ownerEmail"), message: { subject: `SmartLock alert ${a.risk}`, text } });
  },
);

// ------------------------------------------------------------------ community anonymiser
export const shareSignal = onDocumentCreated({ document: "sites/{siteId}/alerts/{alertId}", region: REGION }, async (e) => {
  const a = e.data?.data();
  const site = await db.doc(`sites/${e.params.siteId}`).get();
  if (!a || site.get("communityOptIn") !== true || a.risk < 60) return;
  const hour = new Date((a.createdAt as Timestamp).toMillis()).getUTCHours();
  await db.collection("community").add({                                    // no userRef, exact time or address
    area: site.get("area") ?? "unspecified", hourBucket: `${String(hour).padStart(2, "0")}:00`,
    signalType: Object.keys(a.attribution ?? {}).sort().join("+"), helpful: 0, createdAt: FieldValue.serverTimestamp(),
  });
});

// ------------------------------------------------------------------ Telegram button callbacks
export const telegramWebhook = onRequest({ region: REGION, secrets: [TELEGRAM_TOKEN] }, async (req, res) => {
  const cb = req.body?.callback_query;
  if (cb?.data) {
    const [action, alertId] = String(cb.data).split(":");
    const hit = await db.collectionGroup("alerts").where("alertId", "==", alertId).limit(1).get();
    if (!hit.empty) {
      const ref = hit.docs[0].ref;
      await ref.update({ feedback: action === "mine" ? "this_was_me" : "not_me", status: action === "mine" ? "resolved" : "open" });
      if (action === "lock") await ref.parent.parent!.collection("commands").add({ action: "lockdown", via: "telegram", status: "pending-admin" });
    }
  }
  res.sendStatus(200);
});

export { calendarSync } from "./integrations/calendar";
export { sheetsExport } from "./integrations/sheets";

// ------------------------------------------------------------------ publishBundle
// Any credential change re-issues a signed, versioned bundle (valid 24 h) for every device on the site.
// The bridge publishes it retained on home/{site}/lock/{device}/bundle; firmware verifies the Ed25519 signature.
export const publishBundle = onDocumentWritten(
  { document: "sites/{siteId}/credentials/{credId}", region: REGION, secrets: [SIGNING_KEY] },
  async (e) => {
    const site = db.doc(`sites/${e.params.siteId}`);
    const now = Date.now();
    const creds = (await site.collection("credentials").get()).docs.map((d) => d.data())
      .filter((c) => (!c.validFrom || c.validFrom.toMillis() <= now + 86400_000) && (!c.validTo || c.validTo.toMillis() > now));
    const users = (await site.collection("users").get()).docs;
    const entries = creds.map((c) => c.type === "pin" ? { t: "pin", h: c.pinHash, u: c.userRef ?? c.label }
      : { t: c.type === "fingerprint" ? "fp" : "card", id: c.credentialId, u: c.userRef, r: c.role === "resident" ? 1 : 0 });
    const profiles = users.filter((u) => u.get("profile")).map((u) => {
      const p = u.get("profile") as Profile;
      return { u: u.id, pm: p.primaryMethod, mh: Math.round(p.mean * 10) / 10, sh: Math.round(p.std * 10) / 10 };
    });
    const version = Math.floor(now / 1000);
    const body = JSON.stringify({ v: version, exp: version + 86400, e: entries, p: profiles });
    const sig = sign(null, Buffer.from(body), createPrivateKey(SIGNING_KEY.value())).toString("hex");
    for (const dev of (await site.collection("devices").get()).docs)
      await dev.ref.collection("bundle").doc("current").set({ body, sig, version });
  },
);
