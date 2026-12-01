// Daily pseudonymised visitor register for office / lab managers (Google Sheets API).
import { getFirestore } from "firebase-admin/firestore";
import { onSchedule } from "firebase-functions/v2/scheduler";
import { google } from "googleapis";

export const sheetsExport = onSchedule({ schedule: "30 0 * * *", timeZone: "Asia/Kathmandu", region: "asia-southeast1" }, async () => {
  const db = getFirestore();
  const auth = new google.auth.GoogleAuth({ scopes: ["https://www.googleapis.com/auth/spreadsheets"] });
  const sheets = google.sheets({ version: "v4", auth });
  const yesterday = new Date(Date.now() - 86400_000).toISOString().slice(0, 10);
  const sites = await db.collection("sites").where("registerSheetId", "!=", null).get();
  for (const site of sites.docs) {
    const evs = await site.ref.collection("events").where("deviceTime", ">=", yesterday).where("deviceTime", "<", `${yesterday}T99`).get();
    const rows = evs.docs.map((d) => { const e = d.data(); return [e.deviceTime, e.userRef ?? "unknown", e.method, e.result, e.risk ?? ""]; });
    if (!rows.length) continue;
    await sheets.spreadsheets.values.append({
      spreadsheetId: site.get("registerSheetId"), range: "Register!A:E", valueInputOption: "RAW", requestBody: { values: rows },
    });
  }
});
