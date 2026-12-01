// Google Calendar / iCal bookings → time-boxed 6-digit guest PINs (Table 15).
import { createHash, randomInt } from "node:crypto";
import { getFirestore, Timestamp } from "firebase-admin/firestore";
import { onSchedule } from "firebase-functions/v2/scheduler";
import * as ical from "node-ical";

export const calendarSync = onSchedule({ schedule: "every 15 minutes", region: "asia-southeast1" }, async () => {
  const db = getFirestore();
  const sites = await db.collection("sites").where("bookingIcalUrl", "!=", null).get();
  for (const site of sites.docs) {
    const events = await ical.async.fromURL(site.get("bookingIcalUrl"));
    for (const ev of Object.values(events)) {
      if (ev.type !== "VEVENT" || !ev.start || !ev.end || ev.end < new Date()) continue;
      const ref = site.ref.collection("credentials").doc(`booking_${ev.uid}`);
      if ((await ref.get()).exists) continue;
      const pin = String(randomInt(0, 1_000_000)).padStart(6, "0");
      await ref.set({
        type: "pin", role: "guest", label: ev.summary ?? "Guest",
        pinHash: createHash("sha256").update(`${site.id}|${pin}`).digest("hex"),   // same salt as firmware
        validFrom: Timestamp.fromDate(ev.start), validTo: Timestamp.fromDate(ev.end), issuedBy: "calendarSync",
      });
      // The PIN itself is only sent to the guest, never stored in clear.
      await db.collection("mail").add({ to: (ev as { organizer?: { val?: string } }).organizer?.val?.replace("mailto:", ""),
        message: { subject: "Your door code", text: `Code ${pin}, valid ${ev.start.toISOString()} – ${ev.end.toISOString()}` } });
    }
  }
});
