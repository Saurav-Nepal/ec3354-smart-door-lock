// Cloud copy of the 24-feature vector (same order as firmware/src/tinyml.cpp and tinyml/features.py).
export const METHODS = ["fingerprint", "rfid", "nfc", "keypad", "remote"] as const;

export interface AccessEvent {
  eventId: string; seq: number; deviceTime: string; userRef: string | null; method: string;
  result: "granted" | "denied"; failStreak: number; dwellSeconds: number; tamper: boolean;
  batteryPct: number; powerSource: "mains" | "battery"; rssi: number; edgeScore: number; prevHash: string;
}

export interface Profile { mean: number; std: number; primaryMethod: string }

const hourOf = (iso: string) => {
  const m = /T(\d\d):(\d\d)/.exec(iso);
  return m ? Number(m[1]) + Number(m[2]) / 60 : 12;
};
const weekdayOf = (iso: string) => (new Date(iso).getUTCDay() + 6) % 7;      // Mon = 0
const log1pNorm = (v: number, max: number) => Math.log1p(Math.min(Math.max(v, 0), max)) / Math.log1p(max);

export function buildFeatures(ev: AccessEvent, history: AccessEvent[], profile?: Profile): number[] {
  const f = new Array(24).fill(0);
  const h = hourOf(ev.deviceTime);
  f[0] = Math.sin((2 * Math.PI * h) / 24);
  f[1] = Math.cos((2 * Math.PI * h) / 24);
  const weekend = weekdayOf(ev.deviceTime) >= 5;
  f[2] = weekend ? 0 : 1;
  f[3] = weekend ? 1 : 0;
  const mi = METHODS.indexOf(ev.method as (typeof METHODS)[number]);
  if (mi >= 0) f[4 + mi] = 1;
  f[9] = ev.result === "granted" ? 1 : 0;
  f[10] = Math.min(ev.failStreak, 10) / 10;
  const t = Date.parse(ev.deviceTime) / 1000;
  const prev = history.length ? Date.parse(history[history.length - 1].deviceTime) / 1000 : t - 86400;
  f[11] = log1pNorm(t - prev, 86400);
  f[12] = log1pNorm(ev.dwellSeconds, 600);
  f[13] = ev.tamper ? 1 : 0;
  if (profile) {
    let d = Math.abs(h - profile.mean);
    d = Math.min(d, 24 - d);
    f[14] = Math.min(Math.max(d / Math.max(profile.std, 0.5), 0), 4) / 4;
  } else f[14] = 1;
  const last = history.slice(-8);
  if (last.length) {
    const n = last.length;
    const counts = METHODS.map((m) => last.filter((p) => p.method === m).length);
    const ent = -counts.filter((c) => c).reduce((s, c) => s + (c / n) * Math.log(c / n), 0);
    f[15] = last.filter((p) => p.result === "denied").length / n;
    f[16] = ent / Math.log(5);
    f[17] = last.filter((p) => { const x = hourOf(p.deviceTime); return x < 5 || x >= 23; }).length / n;
    f[18] = last.filter((p) => t - Date.parse(p.deviceTime) / 1000 <= 60).length / 8;
  }
  f[19] = ev.powerSource === "battery" ? 1 : 0;
  f[20] = 0;
  f[21] = ev.rssi < -75 ? 1 : 0;
  f[22] = ev.rssi >= -75 && ev.rssi < -65 ? 1 : 0;
  f[23] = ev.userRef ? 0 : 1;
  return f;
}

export function hourZ(ev: AccessEvent, p?: Profile): number {
  if (!p) return 0;
  const h = hourOf(ev.deviceTime);
  let d = Math.abs(h - p.mean);
  d = Math.min(d, 24 - d);
  return d / Math.max(p.std, 0.5);
}
export { hourOf };
