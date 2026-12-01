"""24-dimensional feature vector — identical to firmware/src/tinyml.cpp (Table 12 of the report)."""
import math
import numpy as np

METHODS = ["fingerprint", "rfid", "nfc", "keypad", "remote"]   # same order as firmware enum Method
N_FEATURES = 24


def _log1p_norm(v, max_v):
    return math.log1p(min(max(v, 0.0), max_v)) / math.log1p(max_v)


def build_features(ev, history, profile):
    """ev: dict(t=epoch s, hour=float, weekday=0..6 (Mon=0), method, granted, known, fail, dwell, tamper,
    on_battery, offline, rssi). history: list of previous events (most recent last). profile: dict(mean, std) or None."""
    f = np.zeros(N_FEATURES, dtype=np.float32)
    h = ev["hour"]
    f[0], f[1] = math.sin(2 * math.pi * h / 24), math.cos(2 * math.pi * h / 24)
    weekend = ev["weekday"] >= 5
    f[2], f[3] = (0, 1) if weekend else (1, 0)
    if ev["method"] in METHODS:
        f[4 + METHODS.index(ev["method"])] = 1
    f[9] = 1 if ev["granted"] else 0
    f[10] = min(ev["fail"], 10) / 10
    prev_t = history[-1]["t"] if history else ev["t"] - 86400
    f[11] = _log1p_norm(ev["t"] - prev_t, 86400)
    f[12] = _log1p_norm(ev["dwell"], 600)
    f[13] = 1 if ev["tamper"] else 0
    if profile:
        d = abs(h - profile["mean"])
        d = min(d, 24 - d)
        f[14] = min(max(d / max(profile["std"], 0.5), 0), 4) / 4
    else:
        f[14] = 1.0
    last = history[-8:]
    n = len(last)
    if n:
        denied = sum(not p["granted"] for p in last)
        night = sum(p["hour"] < 5 or p["hour"] >= 23 for p in last)
        burst = sum(ev["t"] - p["t"] <= 60 for p in last)
        counts = [sum(p["method"] == m for p in last) for m in METHODS]
        ent = -sum((c / n) * math.log(c / n) for c in counts if c)
        f[15], f[16], f[17], f[18] = denied / n, ent / math.log(5), night / n, burst / 8
    f[19] = 1 if ev["on_battery"] else 0
    f[20] = 1 if ev["offline"] else 0
    f[21] = 1 if ev["rssi"] < -75 else 0
    f[22] = 1 if -75 <= ev["rssi"] < -65 else 0
    f[23] = 0 if ev["known"] else 1
    return f
