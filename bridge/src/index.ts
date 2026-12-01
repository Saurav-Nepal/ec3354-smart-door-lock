// MQTT → Firestore bridge (Cloud Run, min-instances = 1).
// Subscribes to every lock's event/state/status/ack topics with a shared subscription, validates each event,
// guards against replays and broken hash chains, writes to Firestore, and publishes signed commands and
// credential bundles back to the devices.
import { createHash } from "node:crypto";
import { createServer } from "node:http";
import { initializeApp } from "firebase-admin/app";
import { FieldValue, getFirestore } from "firebase-admin/firestore";
import mqtt from "mqtt";
import { z } from "zod";

initializeApp();
const db = getFirestore();

const EventSchemaV3 = z.object({
  schemaVersion: z.literal(3), eventId: z.string().uuid(), siteId: z.string(), deviceId: z.string(),
  seq: z.number().int().positive(), deviceTime: z.string(), userRef: z.string().nullable(),
  method: z.enum(["fingerprint", "rfid", "nfc", "keypad", "remote", "none"]), result: z.enum(["granted", "denied"]),
  reason: z.string().optional(), failStreak: z.number().int().min(0), doorState: z.enum(["open", "closed"]),
  dwellSeconds: z.number().min(0), tamper: z.boolean(), batteryPct: z.number().min(0).max(100),
  powerSource: z.enum(["mains", "battery"]), rssi: z.number(), edgeScore: z.number().min(0),
  priority: z.boolean().optional(), prevHash: z.string().length(64),
});

const client = mqtt.connect(process.env.MQTT_URL ?? "mqtts://broker.hivemq.com:8883", {
  username: process.env.MQTT_USER, password: process.env.MQTT_PASS,
  clientId: `bridge-${process.env.K_REVISION ?? "local"}`, clean: false, protocolVersion: 5,
});

client.on("connect", () => {
  client.subscribe("$share/bridge/home/+/lock/+/+", { qos: 1 });
  console.log("bridge connected to broker");
});

client.on("message", async (topic, buf) => {
  const [, siteId, , deviceId, kind] = topic.split("/");
  const dev = db.doc(`sites/${siteId}/devices/${deviceId}`);
  try {
    if (kind === "event") {
      const ev = EventSchemaV3.parse(JSON.parse(buf.toString()));
      if (ev.siteId !== siteId || ev.deviceId !== deviceId) throw new Error("topic/payload identity mismatch");
      await db.runTransaction(async (tx) => {
        const d = (await tx.get(dev)).data() ?? {};
        if (ev.seq <= (d.lastSeq ?? 0)) throw new Error(`replay seq=${ev.seq}`);
        const chainOk = !d.lastHash || ev.prevHash === d.lastHash;
        tx.create(db.doc(`sites/${siteId}/events/${ev.eventId}`), { ...ev, chainOk, serverTime: FieldValue.serverTimestamp() });
        const next = createHash("sha256").update(ev.prevHash + buf.toString()).digest("hex");
        tx.set(dev, { lastSeq: ev.seq, lastHash: next, lastSeen: FieldValue.serverTimestamp(), online: true }, { merge: true });
      });
    } else if (kind === "state") {
      await dev.collection("state").doc("current").set({ ...JSON.parse(buf.toString()), updatedAt: FieldValue.serverTimestamp() });
      await dev.set({ lastSeen: FieldValue.serverTimestamp(), online: true }, { merge: true });
    } else if (kind === "status") {
      await dev.set({ online: buf.toString() === "online", statusAt: FieldValue.serverTimestamp() }, { merge: true });
    } else if (kind === "ack") {
      const ack = JSON.parse(buf.toString());
      const q = await db.collection(`sites/${siteId}/commands`).where("signed.nonce", "==", ack.nonce).limit(1).get();
      if (!q.empty) await q.docs[0].ref.update({ status: "done", ackedAt: FieldValue.serverTimestamp(), locked: ack.locked });
    }
  } catch (err) {
    console.warn(`rejected ${topic}: ${(err as Error).message}`);
  }
});

// Approved commands and new credential bundles flow back to the devices.
db.collectionGroup("commands").where("status", "==", "approved").onSnapshot((snap) => {
  for (const ch of snap.docChanges()) {
    if (ch.type !== "added") continue;
    const c = ch.doc.data(), siteId = ch.doc.ref.parent.parent!.id;
    client.publish(`home/${siteId}/lock/${c.deviceId}/cmd`, JSON.stringify(c.signed), { qos: 1 });
    ch.doc.ref.update({ status: "sent" });
  }
});
db.collectionGroup("bundle").onSnapshot((snap) => {
  for (const ch of snap.docChanges()) {
    const b = ch.doc.data(), dev = ch.doc.ref.parent.parent!, siteId = dev.parent.parent!.id;
    client.publish(`home/${siteId}/lock/${dev.id}/bundle`, JSON.stringify({ body: b.body, sig: b.sig }), { qos: 1, retain: true });
  }
});

// Cloud Run needs an HTTP listener for health checks.
createServer((_, res) => res.end(client.connected ? "ok" : "connecting")).listen(Number(process.env.PORT ?? 8080));
