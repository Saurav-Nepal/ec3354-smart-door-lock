"""Generates the seeded demonstration dataset for the Smart Door Lock dashboard.

Writes data.js (for the standalone dashboard) and seed.json (for seed_firestore.mjs,
which loads the same documents into a real Firestore project).
The data is synthetic: a five-person household with habitual access windows over
14 days, plus a handful of injected anomalies, scored with the same rules as the
`scoreEvent` Cloud Function.
"""
import json, math, random, uuid, hashlib, os
from datetime import datetime, timedelta, timezone

random.seed(3354)
HERE = os.path.dirname(os.path.abspath(__file__))
TZ = timezone(timedelta(hours=5, minutes=45))
END = datetime(2026, 11, 30, 22, 0, tzinfo=TZ)
START = END - timedelta(days=14)

USERS = [
    {"userRef": "u_7c41", "name": "Aarati Nepal", "role": "admin", "primary": "fingerprint",
     "windows": [(7.5, 8.3), (17.5, 19.0)], "weekend": [(10, 12), (16, 20)], "rate": 2.2},
    {"userRef": "u_3e02", "name": "Raj Nepal", "role": "resident", "primary": "nfc",
     "windows": [(8.5, 9.2), (18.5, 20.5)], "weekend": [(9, 11), (18, 21)], "rate": 2.0},
    {"userRef": "u_51bd", "name": "Sita Nepal", "role": "resident", "primary": "fingerprint",
     "windows": [(6.8, 7.4), (15.0, 16.0)], "weekend": [(11, 13)], "rate": 2.0},
    {"userRef": "u_88f0", "name": "Kiran Nepal", "role": "resident", "primary": "rfid",
     "windows": [(12.0, 13.5), (21.0, 22.5)], "weekend": [(13, 15), (21, 23)], "rate": 1.6},
    {"userRef": "u_19aa", "name": "Guest — Plumber", "role": "guest", "primary": "keypad",
     "windows": [(10.0, 11.0)], "weekend": [], "rate": 0.2},
]
METHODS = ["fingerprint", "rfid", "nfc", "keypad", "remote"]

events = []
prev_hash = "0" * 64
seq = 18000


def add(t, u, method, result, fail=0, dwell=None, tamper=False, edge=None, note=None):
    global prev_hash, seq
    seq += 1
    ev = {
        "schemaVersion": 3, "eventId": str(uuid.UUID(int=random.getrandbits(128), version=4)),
        "siteId": "site_res01", "deviceId": "lock_front_01", "seq": seq,
        "deviceTime": t.isoformat(timespec="seconds"),
        "userRef": u["userRef"] if u else None, "userName": u["name"] if u else "Unknown",
        "method": method, "result": result, "failStreak": fail,
        "doorState": "closed", "dwellSeconds": dwell if dwell is not None else (random.randint(4, 14) if result == "granted" else 0),
        "tamper": tamper, "batteryPct": None, "powerSource": "mains",
        "rssi": random.randint(-68, -55),
        "edgeScore": round(edge if edge is not None else abs(random.gauss(0.16, 0.09)), 2),
        "prevHash": prev_hash,
    }
    prev_hash = hashlib.sha256((prev_hash + json.dumps(ev, sort_keys=True)).encode()).hexdigest()
    if note:
        ev["_note"] = note
    events.append(ev)


day = START.replace(hour=0, minute=0, second=0)
while day < END:
    weekend = day.weekday() >= 5
    for u in USERS:
        if u["role"] == "guest" and day.weekday() not in (1,):
            continue
        for (a, b) in (u["weekend"] if weekend else u["windows"]):
            if random.random() < min(1, u["rate"] / 2 + 0.25):
                h = random.uniform(a, b)
                t = day + timedelta(hours=h, seconds=random.randint(0, 59))
                if t > END:
                    continue
                m = u["primary"] if random.random() < 0.9 else random.choice(["keypad", "rfid", "fingerprint"])
                if m == "fingerprint" and random.random() < 0.06:  # wet / dirty finger
                    add(t, u, m, "denied", fail=1, edge=0.2)
                    t += timedelta(seconds=6)
                add(t, u, m, "granted")
    day += timedelta(days=1)

# injected anomalies (the scenarios demonstrated in the video)
def at(d, hh, mm):
    return (END - timedelta(days=d)).replace(hour=hh, minute=mm, second=random.randint(0, 59))

aarati, raj, kiran = USERS[0], USERS[1], USERS[3]
t = at(9, 3, 11)
for i in range(3):
    add(t + timedelta(seconds=9 * i), None, "keypad", "denied", fail=i + 1, edge=0.7 + 0.15 * i, note="wrong PIN at night (%d of 3)" % (i + 1))
add(t + timedelta(seconds=40), aarati, "keypad", "granted", fail=3, dwell=46, edge=1.34, note="night keypad after 3 fails")
add(at(6, 23, 40), raj, "rfid", "granted", dwell=12, edge=0.88, note="card at unusual hour")
add(at(4, 14, 22), None, "keypad", "denied", fail=0, tamper=True, edge=1.12, note="vibration on lock body")
add(at(2, 1, 52), None, "rfid", "denied", fail=1, edge=0.64, note="unknown card (MIFARE Classic)")
add(at(1, 19, 5), kiran, "fingerprint", "granted", dwell=380, edge=0.71, note="door ajar 6 min")
add(at(0, 21, 42), aarati, "fingerprint", "granted")
events.sort(key=lambda e: e["deviceTime"])
# firmware semantics: seq increases with time and each event hashes its predecessor
prev_hash = "0" * 64
for i, e in enumerate(events):
    e["seq"] = 18001 + i
    e["prevHash"] = prev_hash
    body = {k: v for k, v in e.items() if k not in ("prevHash", "_note")}
    prev_hash = hashlib.sha256((prev_hash + json.dumps(body, sort_keys=True)).encode()).hexdigest()

# battery: slow decline with one recharge
for i, e in enumerate(events):
    e["batteryPct"] = max(61, 96 - int(i * 0.17))

# risk scoring (mirrors functions/src/scoreEvent.ts)
alerts = []
for e in events:
    risk, why = int(max(0, min(1, (e["edgeScore"] - 0.2))) * 50), {}
    hr = int(e["deviceTime"][11:13])
    def addr(k, p):
        nonlocal_risk[0] += p; why[k] = p
    nonlocal_risk = [risk]
    if e["failStreak"] >= 3: addr("failed_attempts", 20)
    if e["tamper"]: addr("tamper", 30)
    if hr < 5 or hr >= 23: addr("unusual_hour", 12)
    u = next((x for x in USERS if x["userRef"] == e["userRef"]), None)
    if u and e["method"] != u["primary"]: addr("method_change", 8)
    if e["userRef"] is None and e["result"] == "denied": addr("unknown_credential", 10)
    if e["dwellSeconds"] > 300: addr("door_ajar", 25)
    if e["edgeScore"] >= 1.0: addr("edge_model_agrees", 5)
    r = min(100, nonlocal_risk[0])
    e["risk"] = r
    if r >= 30:
        alerts.append({"alertId": "al_" + e["eventId"][:8], "eventId": e["eventId"], "risk": r,
                       "attribution": why, "status": "open", "createdAt": e["deviceTime"],
                       "summary": e.get("_note", "unusual access"), "userName": e["userName"],
                       "method": e["method"]})
alerts.sort(key=lambda a: -a["risk"])
# two alerts already labelled through the feedback buttons
for a in alerts:
    if a["summary"] == "card at unusual hour":
        a.update(status="resolved", feedback="this_was_me", feedbackBy="Raj Nepal")
    if a["summary"] == "door ajar 6 min":
        a.update(status="resolved", feedback="this_was_me", feedbackBy="Kiran Nepal")

# daily aggregates
daily = {}
for e in events:
    d = e["deviceTime"][:10]
    a = daily.setdefault(d, {"date": d, "granted": 0, "denied": 0, "byHour": [0] * 24,
                             "byMethod": {m: 0 for m in METHODS}, "batteryMin": 100})
    a[e["result"]] += 1
    a["byHour"][int(e["deviceTime"][11:13])] += 1
    a["byMethod"][e["method"]] += 1
    a["batteryMin"] = min(a["batteryMin"], e["batteryPct"])

state = {"locked": True, "doorOpen": False, "batteryPct": events[-1]["batteryPct"], "powerSource": "mains",
         "rssi": -61, "online": True, "firmware": "1.4.2", "modelVersion": "ae-int8-2026.11.27",
         "bundleVersion": 57, "bundleExpires": (END + timedelta(hours=19)).isoformat(timespec="minutes"),
         "lastSeen": END.isoformat(timespec="seconds")}

community = [
    {"area": "Nilai, Bandar Baru", "signal": "3 failed-keypad bursts between 01:00 and 03:00", "sites": 4, "helpful": 12, "age": "2 days ago",
     "tip": "Switch residents to 6-digit PINs and enable exponential back-off."},
    {"area": "Nilai, Putra Nilai", "signal": "Unknown MIFARE Classic card presented at 2 sites", "sites": 2, "helpful": 7, "age": "4 days ago",
     "tip": "Keep 'DESFire only' enabled in Devices → Credential policy."},
    {"area": "Seremban 2", "signal": "Tamper vibration after midnight, no entry", "sites": 1, "helpful": 3, "age": "6 days ago",
     "tip": "Check the enclosure screws and the reed-switch alignment."},
]
engagement = {"score": 91, "components": [["Firmware & bundle up to date", 20, 20], ["Battery > 30 % and healthy", 15, 15],
              ["Admin MFA enabled", 20, 20], ["No stale credentials (60 d)", 15, 9], ["Alerts reviewed within 24 h", 20, 17],
              ["Weekly digest opened", 10, 10]], "badge": "Silver Guardian", "streakWeeks": 5,
              "history": [64, 71, 78, 83, 86, 88, 91]}

data = {"site": {"siteId": "site_res01", "name": "Residence 01", "timezone": "Asia/Kathmandu"},
        "users": [{k: u[k] for k in ("userRef", "name", "role", "primary")} for u in USERS],
        "events": events, "alerts": alerts, "daily": list(daily.values()), "state": state,
        "community": community, "engagement": engagement, "generatedAt": END.isoformat()}

with open(os.path.join(HERE, "data.js"), "w") as f:
    f.write("window.DEMO = " + json.dumps(data, ensure_ascii=False) + ";\n")
with open(os.path.join(HERE, "seed.json"), "w") as f:
    json.dump(data, f, ensure_ascii=False, indent=1)
print(len(events), "events,", len(alerts), "alerts,", len(daily), "days")
