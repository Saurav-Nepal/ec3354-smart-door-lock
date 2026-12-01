"""Greyscale diagrams for the EC3354 Final System report (Smart IoT Door Lock)."""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Rectangle, Circle

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "figures")
os.makedirs(OUT, exist_ok=True)
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "text.color": "black",
                     "axes.edgecolor": "black", "axes.labelcolor": "black",
                     "xtick.color": "black", "ytick.color": "black"})
G1, G2, G3 = "#f2f2f2", "#e0e0e0", "#c8c8c8"


def canvas(w, h, xl=100, yl=100):
    fig, ax = plt.subplots(figsize=(w, h))
    ax.set_xlim(0, xl); ax.set_ylim(0, yl); ax.axis("off")
    return fig, ax


def box(ax, x, y, w, h, text, fs=9, bold=False, fill="white", lw=1.3, dashed=False, style="round,pad=0.02", align="center"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=style, fc=fill, ec="black", lw=lw,
                                linestyle="--" if dashed else "-"))
    if align == "center":
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs,
                fontweight="bold" if bold else "normal")
    else:
        ax.text(x + 1, y + h - 1, text, ha="left", va="top", fontsize=fs,
                fontweight="bold" if bold else "normal")


def arrow(ax, x1, y1, x2, y2, dashed=False, both=False, lw=1.2, label=None, fs=7.5, lx=0, ly=0, rad=0):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="<|-|>" if both else "-|>",
                                 mutation_scale=11, lw=lw, color="black",
                                 linestyle="--" if dashed else "-",
                                 connectionstyle="arc3,rad=%s" % rad))
    if label:
        ax.text((x1 + x2) / 2 + lx, (y1 + y2) / 2 + ly, label, ha="center", va="center", fontsize=fs,
                bbox=dict(fc="white", ec="none", pad=0.6))


def save(fig, name):
    fig.savefig(os.path.join(OUT, name), dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)


# ------------------------------------------------------------ 1 architecture
def architecture():
    fig, ax = canvas(11, 8.2)
    layers = [
        (76, "LAYER 4 — APPLICATION", ["React web dashboard\n(Firebase Hosting)", "Telegram bot\n(alerts + commands)",
                                       "FCM web push\nnotifications", "Community Board\n(shared signals)"]),
        (52, "LAYER 3 — CLOUD (Google Firebase, asia-southeast1)", ["Cloud Firestore\n(events, state, alerts)",
                                       "Cloud Functions\n(score, aggregate, notify)", "Firebase Auth\n(roles, MFA)",
                                       "Cloud Run MQTT bridge\n(Node.js, Admin SDK)"]),
        (28, "LAYER 2 — EDGE & CONNECTIVITY", ["ESP32-S3 controller\n(FreeRTOS firmware)", "TinyML anomaly model\n(TFLite Micro, int8)",
                                       "LittleFS offline outbox\n(512 KB, ≈1 100 events)", "HiveMQ Cloud broker\n(MQTT 3.1.1, TLS 8883)"]),
        (4, "LAYER 1 — SENSING & ACTUATION", ["R307 fingerprint\n+ PN532 RFID/NFC", "4×4 keypad\n+ 0.96\" OLED",
                                       "Reed switch\n+ SW-420 vibration", "12 V solenoid via\nMOSFET + buzzer"]),
    ]
    for y, title, items in layers:
        ax.add_patch(Rectangle((1, y), 98, 20, fc=G1, ec="black", lw=1.4))
        ax.text(3, y + 17.3, title, fontsize=10, fontweight="bold", va="center")
        for i, it in enumerate(items):
            box(ax, 3 + i * 24, y + 2, 22, 11.5, it, fs=8.5)
    for x in (14, 38, 62, 86):
        arrow(ax, x, 24.2, x, 29.8, both=True)
        arrow(ax, x, 48.2, x, 53.8, both=True)
        arrow(ax, x, 72.2, x, 77.8, both=True)
    ax.text(100.5, 26, "UART / I²C / GPIO", rotation=90, fontsize=7.5, va="center")
    ax.text(100.5, 50, "MQTT over TLS", rotation=90, fontsize=7.5, va="center")
    ax.text(100.5, 74, "HTTPS / WebSocket", rotation=90, fontsize=7.5, va="center")
    save(fig, "f01_architecture.png")


# ------------------------------------------------------------ 2 hardware block diagram
def hardware():
    fig, ax = canvas(11, 7.6)
    box(ax, 38, 30, 24, 40, "ESP32-S3-DevKitC-1\n\n240 MHz dual-core\n8 MB flash · 8 MB PSRAM\nWi-Fi 2.4 GHz · BLE 5\nSecure boot v2\nFlash encryption",
        fs=9, bold=False, fill=G2, lw=1.8)
    left = [(82, "R307 fingerprint", "UART1  TX17 / RX18\n57 600 baud, 3.3 V"),
            (62, "PN532 RFID/NFC", "I²C  SDA8 / SCL9\naddr 0x24, IRQ GPIO7"),
            (42, "4×4 matrix keypad", "Rows GPIO4-5-6-15\nCols GPIO16-21-47-48"),
            (22, "0.96\" OLED SSD1306", "I²C (shared bus)\naddr 0x3C")]
    right = [(82, "Reed switch", "GPIO10, pull-up\nfalling-edge ISR"),
             (62, "SW-420 vibration", "GPIO11 digital out\nrising-edge ISR"),
             (42, "IRLZ44N MOSFET\n+ 1N4007 flyback", "GPIO12 (LEDC PWM)\n→ 12 V solenoid"),
             (22, "Piezo buzzer + LEDs", "GPIO13 buzzer\nGPIO14 / 1 green, red")]
    for y, name, pins in left:
        box(ax, 2, y - 5, 20, 10, name, fs=8.5, bold=True)
        ax.text(23, y + 5.6 if y > 22 else y - 9, pins, fontsize=7, va="center")
        arrow(ax, 22, y, 38, min(max(y, 33), 67), both=True)
    for y, name, pins in right:
        box(ax, 78, y - 5, 20, 10, name, fs=8.5, bold=True)
        ax.text(77, y + 5.6 if y > 22 else y - 9, pins, fontsize=7, va="center", ha="right")
        arrow(ax, 62, min(max(y, 33), 67), 78, y, both=y != 42)
    box(ax, 30, 4, 40, 13, "Power: 12 V 2 A adapter → solenoid rail\nLM2596 buck → 5 V → AMS1117 3.3 V\n18650 + TP4056 backup · INA219 on I²C (0x40)",
        fs=8, fill=G1)
    arrow(ax, 50, 17, 50, 30)
    save(fig, "f02_hardware_block.png")


# ------------------------------------------------------------ 3 firmware tasks
def firmware_tasks():
    fig, ax = canvas(11, 6.8)
    tasks = [(4, 72, "credentialTask\nprio 5 · core 1\nR307, PN532, keypad"),
             (4, 48, "sensorTask\nprio 4 · core 1\nreed, SW-420, INA219"),
             (4, 24, "uiTask\nprio 2 · core 1\nOLED, LEDs, buzzer")]
    for x, y, t in tasks:
        box(ax, x, y, 22, 16, t, fs=8.5)
    box(ax, 38, 60, 24, 22, "accessController\nprio 6 · core 1\n\nverify credential\nschedule + lockout\ndrive solenoid\nbuild event JSON", fs=8.5, fill=G2, lw=1.7)
    box(ax, 38, 24, 24, 22, "TinyML module\n(called by access)\n\nring buffer (64)\nfeature vector (24)\nTFLM invoke\nedgeScore", fs=8.5, fill=G2)
    box(ax, 76, 60, 22, 22, "netTask\nprio 4 · core 0\n\nWi-Fi + MQTT\nTLS session reuse\nheartbeat 60 s", fs=8.5)
    box(ax, 76, 24, 22, 22, "LittleFS outbox\n512 KB ring\n\nappend when offline\nreplay in order\non reconnect", fs=8.5, fill=G1)
    box(ax, 38, 3, 24, 11, "NVS: signed credential\nbundle v·n, expiry 24 h", fs=8, fill=G1)
    arrow(ax, 26, 80, 38, 74, label="credQueue", ly=2)
    arrow(ax, 26, 56, 38, 66, label="sensorQueue", ly=-2.5)
    arrow(ax, 38, 62, 26, 32, label="uiQueue", lx=-2)
    arrow(ax, 50, 60, 50, 46, both=True, label="features / edgeScore")
    arrow(ax, 62, 71, 76, 71, label="eventQueue", ly=2)
    arrow(ax, 76, 66, 62, 66, dashed=True, label="cmdQueue", ly=-2)
    arrow(ax, 87, 60, 87, 46, both=True, label="offline")
    arrow(ax, 50, 14, 50, 24, dashed=True)
    ax.text(51, 18.5, "cache lookup", fontsize=7.5)
    ax.text(50, 96, "FreeRTOS task layout — time-critical work pinned to core 1, networking isolated on core 0",
            ha="center", fontsize=9, style="italic")
    save(fig, "f03_firmware_tasks.png")


# ------------------------------------------------------------ 4 state machine
def state_machine():
    fig, ax = canvas(11, 7)
    S = {"BOOT": (10, 80), "IDLE": (38, 80), "AUTH": (68, 80), "UNLOCKED": (68, 48),
         "RELOCK": (38, 48), "LOCKOUT": (90, 60), "TAMPER": (14, 20), "EMERGENCY": (50, 14), "OFFLINE": (10, 48)}
    labels = {"BOOT": "BOOT\nsecure boot,\nload bundle", "IDLE": "IDLE\nlight sleep,\nISR wake",
              "AUTH": "AUTHENTICATING\nmatch + rules\n+ TinyML", "UNLOCKED": "UNLOCKED\nbolt open\n8 s timer",
              "RELOCK": "RELOCK\nwait reed =\nclosed", "LOCKOUT": "LOCKOUT\nback-off\n60·2ⁿ s",
              "TAMPER": "TAMPER ALARM\nbuzzer, priority\nevent", "EMERGENCY": "EMERGENCY\nfire input →\nhold open",
              "OFFLINE": "OFFLINE flag\n(orthogonal):\nqueue events"}
    for k, (x, y) in S.items():
        fill = G2 if k in ("IDLE", "AUTH", "UNLOCKED") else ("white" if k != "OFFLINE" else G1)
        box(ax, x - 8.5, y - 7, 17, 14, labels[k], fs=7.8, fill=fill, dashed=(k == "OFFLINE"))
    arrow(ax, 18.5, 80, 29.5, 80, label="ok", ly=2)
    arrow(ax, 46.5, 82, 59.5, 82, label="credential", ly=2)
    arrow(ax, 59.5, 77, 46.5, 77, label="deny (<3)", ly=-2.2)
    arrow(ax, 68, 73, 68, 55, label="grant", lx=-4)
    arrow(ax, 59.5, 48, 46.5, 48, label="timeout", ly=2)
    arrow(ax, 38, 55, 38, 73, label="closed", lx=-4.5)
    arrow(ax, 76.5, 78, 84, 67, label="3rd fail", lx=4, ly=1)
    arrow(ax, 88, 53, 46.5, 75, dashed=True, rad=-0.35)
    ax.text(90, 49, "cool-down over → IDLE", ha="center", fontsize=7.5)
    arrow(ax, 33, 73, 18, 27, dashed=True, label="vibration", lx=-3)
    arrow(ax, 22.5, 20, 41.5, 15, dashed=True, label="ack / 120 s", ly=-2.5)
    arrow(ax, 58.5, 15, 70, 41, dashed=True, label="alarm input", lx=7)
    ax.text(50, 2, "Solid = normal path · dashed = exceptional path · OFFLINE never blocks a state; it only reroutes events to the outbox",
            ha="center", fontsize=8, style="italic")
    save(fig, "f04_state_machine.png")


# ------------------------------------------------------------ 5 pipeline
def pipeline():
    fig, ax = canvas(12, 4.4, 120, 44)
    stages = [("Sensors", "R307 / PN532 /\nkeypad / reed /\nSW-420"), ("ESP32-S3", "decide locally,\nTinyML score,\nJSON event"),
              ("HiveMQ Cloud", "MQTT broker\nTLS 8883\nper-device ACL"), ("MQTT bridge", "Cloud Run\nNode.js 20\nvalidate + write"),
              ("Firestore", "events · state\nalerts · daily"), ("Functions", "risk score\naggregate\nnotify"),
              ("Web / Telegram", "live listener\ncharts, alerts\npush + bot")]
    for i, (t, d) in enumerate(stages):
        x = 1 + i * 17
        box(ax, x, 14, 14.5, 20, "", fill=G2 if i in (1, 4) else "white")
        ax.text(x + 7.25, 30.5, t, ha="center", fontsize=9, fontweight="bold")
        ax.text(x + 7.25, 21.5, d, ha="center", va="center", fontsize=7.6)
        if i < 6:
            arrow(ax, x + 14.5, 24, x + 17, 24)
    protos = ["UART/I²C\nGPIO", "MQTT QoS 1\nTLS 1.2", "MQTT sub\nshared", "Admin SDK\ngRPC", "onCreate\ntrigger", "onSnapshot\nWebSocket"]
    for i, p in enumerate(protos):
        ax.text(1 + i * 17 + 15.75, 38, p, ha="center", fontsize=6.8)
    arrow(ax, 112, 12.5, 26, 12.5, dashed=True, rad=0)
    ax.text(69, 8, "Control path: remote unlock / lockdown / bundle refresh → Firestore command doc → bridge → home/{site}/lock/{dev}/cmd → device ack",
            ha="center", fontsize=7.8, style="italic")
    save(fig, "f05_pipeline.png")


# ------------------------------------------------------------ sequence helper
def sequence(name, actors, msgs, h=7.4, title=None):
    fig, ax = canvas(11.5, h)
    n = len(actors)
    xs = [6 + i * (88 / (n - 1)) for i in range(n)]
    for x, a in zip(xs, actors):
        box(ax, x - 6, 90, 12, 7, a, fs=7.8, bold=True, fill=G2)
        ax.plot([x, x], [4, 90], color="black", lw=0.8, ls=(0, (3, 3)))
    y = 85
    step = 80 / (len(msgs) + 0.5)
    for i, (a, b, txt, ret) in enumerate(msgs):
        x1, x2 = xs[a], xs[b]
        if a == b:
            ax.add_patch(Rectangle((x1, y - step * 0.55), 2.2, step * 0.55, fc=G3, ec="black", lw=0.8))
            ax.text(x1 + 3, y - step * 0.27, "%d. %s" % (i + 1, txt), fontsize=7.3, va="center")
        else:
            arrow(ax, x1, y, x2, y, dashed=ret, lw=1)
            ax.text((x1 + x2) / 2, y + 1.3, "%d. %s" % (i + 1, txt), fontsize=7.3, ha="center")
        y -= step
    if title:
        ax.text(50, 1, title, ha="center", fontsize=8, style="italic")
    save(fig, name)


def seq_event():
    sequence("f06_seq_event.png",
             ["Sensor", "ESP32-S3", "HiveMQ\nbroker", "Cloud Run\nbridge", "Firestore", "Cloud\nFunctions", "Dashboard"],
             [(0, 1, "UID / template id", False), (1, 1, "verify vs signed bundle, rules", False),
              (1, 1, "TinyML edgeScore (≈1 ms)", False), (1, 1, "drive solenoid, start relock timer", False),
              (1, 2, "PUBLISH …/event QoS 1", False), (2, 1, "PUBACK", True),
              (2, 3, "deliver (shared subscription)", False), (3, 3, "schema + seq + hash-chain check", False),
              (3, 4, "events/{eventId}.create", False), (3, 4, "devices/{id}/state.set", False),
              (4, 6, "onSnapshot push (≈ 1 s)", True), (4, 5, "onCreate trigger", False),
              (5, 5, "IsolationForest-style score + rules", False), (5, 4, "alerts/{id} if risk ≥ 30", False),
              (4, 6, "risk queue update", True)],
             h=10, title="Credential presented → door decision → cloud record → live dashboard")


def seq_unlock():
    sequence("f07_seq_unlock.png",
             ["Admin\n(web)", "Firestore", "Cloud\nFunction", "Cloud Run\nbridge", "HiveMQ", "ESP32-S3"],
             [(0, 1, "commands/{id} {unlock, nonce}", False), (1, 2, "onCreate: check role + MFA", False),
              (2, 1, "status = approved", False), (1, 3, "snapshot listener", True),
              (3, 4, "PUBLISH …/cmd (signed, TTL 10 s)", False), (4, 5, "deliver", False),
              (5, 5, "verify Ed25519 sig, nonce, TTL", False), (5, 5, "unlock 8 s", False),
              (5, 4, "PUBLISH …/ack", False), (4, 3, "deliver", True), (3, 1, "commands/{id}.status = done", False),
              (1, 0, "UI: pending → UNLOCKED", True)],
             h=7.6, title="Remote unlock: the UI shows 'pending' until the device confirms the bolt has moved")


# ------------------------------------------------------------ 8 firestore model
def firestore_model():
    fig, ax = canvas(11, 7.4)
    box(ax, 2, 78, 26, 16, "sites/{siteId}\nname, timezone,\nprofile, policy", fs=8.5, bold=False, fill=G2, lw=1.7)
    subs = [("devices/{deviceId}", "model, fw, lastSeen,\nbattery, rssi, bundleVer"), ("…/state (live)", "locked, doorOpen,\nupdatedAt"),
            ("users/{userRef}", "role, displayName,\nprofile, schedule"), ("events/{eventId}", "append-only, seq,\nprevHash, edgeScore"),
            ("alerts/{alertId}", "risk, attribution,\nstatus, feedback"), ("daily/{yyyy-mm-dd}", "granted, denied,\nbyHour[24], byMethod"),
            ("credentials/{id}", "type, keyRef,\nvalidFrom/To"), ("commands/{id}", "action, nonce,\nstatus, issuedBy")]
    for i, (t, d) in enumerate(subs):
        col, row = i % 4, i // 4
        x, y = 2 + col * 24.5, 48 - row * 24
        box(ax, x, y, 22.5, 18, "", fill="white")
        ax.text(x + 11.25, y + 14, t, ha="center", fontsize=8.2, fontweight="bold")
        ax.text(x + 11.25, y + 6.5, d, ha="center", va="center", fontsize=7.4)
        ax.plot([15, 15], [78, 70], color="black", lw=1)
        if row == 0:
            ax.plot([x + 11.25, x + 11.25], [y + 18, 70], color="black", lw=0.8)
        else:
            gx = x - 1
            ax.plot([gx, gx, x], [70, y + 9, y + 9], color="black", lw=0.8)
    ax.plot([1, 87], [70, 70], color="black", lw=1)
    top = [("memberships/{uid}", "siteId → role\n(drives rules)"), ("feedback/{id}", "type, rating, text,\nappVersion"),
           ("community/{postId}", "region, signalType,\nupvotes (anonymised)")]
    for i, (t, d) in enumerate(top):
        x = 34 + i * 22
        box(ax, x, 80, 20, 14, "", fill=G1, dashed=True)
        ax.text(x + 10, 90, t, ha="center", fontsize=8, fontweight="bold")
        ax.text(x + 10, 84, d, ha="center", va="center", fontsize=7.2)
    ax.text(50, 2, "Shaded = root site document · dashed = top-level collections outside the site tree", ha="center", fontsize=8, style="italic")
    save(fig, "f08_firestore_model.png")


# ------------------------------------------------------------ 9 sitemap
def sitemap():
    fig, ax = canvas(11, 5.6)
    box(ax, 40, 82, 20, 11, "Sign in\n(email + TOTP MFA)", fs=8.5, fill=G2)
    box(ax, 40, 60, 20, 11, "Live Dashboard", fs=9, bold=True, fill=G2)
    arrow(ax, 50, 82, 50, 71)
    pages = ["History &\nAnalytics", "Alerts &\nFeedback", "Users &\nCredentials", "Devices &\nHealth", "Guest\nBookings",
             "Community\nBoard", "Engagement\n(Score, badges)", "Settings &\nProfile"]
    for i, p in enumerate(pages):
        x = 1 + i * 12.4
        box(ax, x, 30, 11, 14, p, fs=7.8)
        ax.plot([x + 5.5, x + 5.5], [44, 50], color="black", lw=0.9)
    ax.plot([6.5, 93.3], [50, 50], color="black", lw=0.9)
    ax.plot([50, 50], [50, 60], color="black", lw=0.9)
    roles = ["admin, resident", "admin, resident", "admin only", "admin only", "admin only", "all members", "all members", "all members"]
    for i, r in enumerate(roles):
        ax.text(1 + i * 12.4 + 5.5, 26, r, ha="center", fontsize=6.8, style="italic")
    box(ax, 2, 4, 96, 12, "Cross-cutting: real-time Firestore listeners · role-based route guards · FCM web push · responsive layout (≥ 360 px)",
        fs=8, fill=G1)
    save(fig, "f09_sitemap.png")


# ------------------------------------------------------------ 10 dashboard wireframe
def wireframe():
    fig, ax = canvas(11, 7.2)
    ax.add_patch(Rectangle((1, 1), 98, 97, fc="white", ec="black", lw=1.6))
    ax.add_patch(Rectangle((1, 91), 98, 7, fc=G3, ec="black", lw=1))
    ax.text(3, 94.5, "SmartLock  |  Site: Residence 01", fontsize=9, fontweight="bold", va="center")
    ax.text(97, 94.5, "Dashboard  History  Alerts  Community  ⚙", fontsize=8, va="center", ha="right")
    cards = [("Front door", "LOCKED"), ("Door leaf", "CLOSED"), ("Battery", "82 %"), ("Today", "14 ✓ / 2 ✗"), ("Security score", "91 / 100")]
    for i, (t, v) in enumerate(cards):
        x = 3 + i * 19.2
        box(ax, x, 76, 17.5, 12, "", fill=G1, style="round,pad=0.01")
        ax.text(x + 8.75, 85, t, ha="center", fontsize=7.8)
        ax.text(x + 8.75, 79.5, v, ha="center", fontsize=10.5, fontweight="bold")
    box(ax, 3, 40, 58, 33, "", fill="white", style="round,pad=0.01")
    ax.text(5, 70, "Access events — last 14 days (from daily aggregates)", fontsize=8)
    import numpy as np
    g = [12, 15, 11, 14, 16, 9, 7, 13, 15, 12, 14, 17, 10, 14]
    d = [1, 0, 2, 0, 1, 0, 0, 3, 0, 1, 0, 0, 1, 2]
    for i in range(14):
        x = 6 + i * 3.9
        ax.add_patch(Rectangle((x, 43), 2.6, g[i] * 1.4, fc=G3, ec="black", lw=0.5))
        ax.add_patch(Rectangle((x, 43 + g[i] * 1.4), 2.6, d[i] * 1.4, fc="black", ec="black", lw=0.5))
    box(ax, 63, 40, 34, 33, "", style="round,pad=0.01")
    ax.text(65, 70, "Risk queue (open alerts)", fontsize=8, fontweight="bold")
    for i, (r, t) in enumerate([("87", "03:14 keypad after 3 fails"), ("62", "Card at 23:40, unusual"), ("35", "Door ajar 6 min")]):
        y = 63.5 - i * 7.2
        box(ax, 65, y - 3, 30, 6, "", fill=G1 if i else G3, style="round,pad=0.01")
        ax.text(66.5, y + 0.2, r, fontsize=9, fontweight="bold", va="center")
        ax.text(71, y + 0.2, t, fontsize=7.4, va="center")
    ax.text(65, 41.6, "[This was me]   [Not me → lockdown]", fontsize=7.3)
    box(ax, 3, 4, 94, 33, "", style="round,pad=0.01")
    ax.text(5, 34, "Live event stream (onSnapshot, newest first)", fontsize=8, fontweight="bold")
    hdr = ["Time", "User", "Method", "Result", "Edge score", "Risk"]
    rows = [["21:42:07", "u_7c41 (Aarati)", "fingerprint", "granted", "0.08", "4"],
            ["21:15:52", "u_19aa (Guest)", "keypad", "granted", "0.21", "18"],
            ["20:58:31", "—", "rfid", "denied", "0.44", "33"],
            ["20:12:10", "u_3e02 (Raj)", "nfc phone", "granted", "0.05", "2"]]
    for j, hcell in enumerate(hdr):
        ax.text(6 + j * 15.5, 29, hcell, fontsize=7.8, fontweight="bold")
    for i, r in enumerate(rows):
        for j, c in enumerate(r):
            ax.text(6 + j * 15.5, 23 - i * 5, c, fontsize=7.5)
    save(fig, "f10_wireframe.png")


# ------------------------------------------------------------ 11 engagement score
def engagement():
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.2), gridspec_kw={"width_ratios": [1.25, 1]})
    comps = ["Firmware & bundle up to date", "Battery > 30 % and healthy", "Admin MFA enabled", "No stale credentials (60 d)",
             "Alerts reviewed within 24 h", "Weekly digest opened"]
    w = [20, 15, 20, 15, 20, 10]
    a1.barh(comps[::-1], w[::-1], color=G3, edgecolor="black")
    for i, v in enumerate(w[::-1]):
        a1.text(v + 0.4, i, "%d pts" % v, va="center", fontsize=8)
    a1.set_xlim(0, 26); a1.set_xlabel("Weight in Home Security Score (total 100)")
    a1.spines[["top", "right"]].set_visible(False)
    a1.set_title("(a) Score composition", fontsize=10)
    a2.axis("off"); a2.set_xlim(0, 100); a2.set_ylim(0, 100)
    a2.set_title("(b) Badge levels and streaks", fontsize=10)
    levels = [("Bronze Guardian", "score ≥ 60"), ("Silver Guardian", "score ≥ 75 for 7 days"),
              ("Gold Guardian", "score ≥ 90 for 30 days"), ("Community Sentinel", "5 helpful community reports")]
    for i, (n, c) in enumerate(levels):
        y = 78 - i * 22
        a2.add_patch(Circle((12, y), 7, fc=[G1, G2, G3, "white"][i], ec="black", lw=1.2))
        a2.text(12, y, str(i + 1), ha="center", va="center", fontsize=10, fontweight="bold")
        a2.text(24, y + 3, n, fontsize=9, fontweight="bold", va="center")
        a2.text(24, y - 4, c, fontsize=8, va="center")
    fig.tight_layout()
    save(fig, "f11_engagement.png")


# ------------------------------------------------------------ 12 tinyml pipeline
def tinyml_pipeline():
    fig, ax = canvas(12, 4.6, 120, 46)
    steps = [("1 Collect", "Firestore export\n(events ≥ 200)\n+ BigQuery"), ("2 Features", "24-dim vector\nsin/cos hour,\none-hot method…"),
             ("3 Train", "Keras dense AE\nnormal events only\n80/20 split"), ("4 Threshold", "99.5th pct of\nval. reconstruction\nerror"),
             ("5 Quantise", "TFLite converter\nfull-int8 PTQ\nrep. dataset"), ("6 Embed", "model_data.cpp\n3.6 KB in\nflash"),
             ("7 Infer", "TFLM on ESP32-S3\n16 KB arena\nint8 kernels"), ("8 Act", "buzzer / hold /\npriority event\n+ edgeScore up")]
    for i, (t, d) in enumerate(steps):
        x = 1 + i * 14.9
        fill = G1 if i < 5 else G2
        box(ax, x, 12, 13, 24, "", fill=fill)
        ax.text(x + 6.5, 32.5, t, ha="center", fontsize=8.8, fontweight="bold")
        ax.text(x + 6.5, 21.5, d, ha="center", va="center", fontsize=7.2)
        if i < 7:
            arrow(ax, x + 13, 24, x + 14.9, 24)
    ax.plot([1, 73.5], [40, 40], color="black", lw=0.8); ax.text(37, 42.5, "Off-device (Python, TensorFlow 2.16, train_autoencoder.py)", ha="center", fontsize=8)
    ax.plot([75.5, 119], [40, 40], color="black", lw=0.8); ax.text(97, 42.5, "On-device (Arduino-ESP32 2.0, PlatformIO)", ha="center", fontsize=8)
    arrow(ax, 112, 10, 8, 10, dashed=True, rad=0)
    ax.text(60, 5, "Nightly retrain on new labelled feedback → signed OTA model update when validation improves", ha="center", fontsize=7.8, style="italic")
    save(fig, "f12_tinyml_pipeline.png")


# ------------------------------------------------------------ 13 autoencoder
def autoencoder():
    fig, ax = canvas(10, 4.6)
    sizes = [24, 12, 6, 12, 24]
    names = ["Input\n24", "Dense 12\nReLU", "Bottleneck\n6, ReLU", "Dense 12\nReLU", "Output 24\nlinear"]
    xs = [10, 30, 50, 70, 90]
    pts = []
    for x, s in zip(xs, sizes):
        n = min(s, 12)
        ys = [50 + (j - (n - 1) / 2) * 6 for j in range(n)]
        pts.append([(x, y) for y in ys])
    for a, b in zip(pts[:-1], pts[1:]):
        for p in a:
            for q in b:
                ax.plot([p[0], q[0]], [p[1], q[1]], color="#bbbbbb", lw=0.3)
    for i, (layer, nm) in enumerate(zip(pts, names)):
        for (x, y) in layer:
            ax.add_patch(matplotlib.patches.Ellipse((x, y), 3.0, 3.0 * 10 / 4.6, fc=G3 if i == 2 else "white", ec="black", lw=0.8))
        ax.text(xs[i], 8, nm, ha="center", fontsize=8.5)
        if sizes[i] > 12:
            ax.text(xs[i] + 3, 50, "⋮ ×2", fontsize=7)
    ax.text(30, 92, "Encoder", ha="center", fontsize=9, fontweight="bold")
    ax.text(70, 92, "Decoder", ha="center", fontsize=9, fontweight="bold")
    ax.text(50, 98, "edgeScore = mean squared error(input, output) / threshold", ha="center", fontsize=9, style="italic")
    save(fig, "f13_autoencoder.png")


# ------------------------------------------------------------ 14 inference → action
def inference_action():
    fig, ax = canvas(11, 5)
    box(ax, 2, 40, 16, 20, "Event in\nAUTH state", fs=9, fill=G2)
    box(ax, 24, 40, 18, 20, "TFLM invoke\nMSE → edgeScore", fs=9)
    arrow(ax, 18, 50, 24, 50); arrow(ax, 42, 50, 50, 50)
    bands = [(78, "edgeScore < 0.6", "Normal: log only; event QoS 1"),
             (52, "0.6 ≤ edgeScore < 1.0", "Suspicious: amber LED, OLED 'checking',\npriority flag on event"),
             (26, "edgeScore ≥ 1.0", "Anomalous: 2 s buzzer,\nlockout ×2, hold relock,\nimmediate uplink"),
             (0, "tamper ISR active", "Override: alarm regardless of score")]
    for y, cond, act in bands:
        box(ax, 50, y + 2, 18, 18, cond, fs=8.2, fill=G1)
        box(ax, 72, y + 2, 27, 18, act, fs=7.8)
        arrow(ax, 68, y + 11, 72, y + 11)
    ax.plot([50, 50], [11, 89], color="black", lw=1)
    ax.text(32, 26, "Credential validity is never\ndecided by the model:\nit only adds alarms and delay", ha="center", fontsize=8, style="italic")
    save(fig, "f14_inference_action.png")


# ------------------------------------------------------------ 15 domain integration
def domain():
    fig, ax = canvas(11, 7.2, 100, 106)
    ax.add_patch(Circle((50, 50), 15, fc=G2, ec="black", lw=1.8))
    ax.text(50, 50, "Smart Door Lock\nplatform\n(Firestore + Functions)", ha="center", va="center", fontsize=9, fontweight="bold")
    sats = [(14, 84, "Telegram Bot API", "alerts with inline\n'Lock now' / 'Mine' buttons"),
            (86, 84, "Google Calendar /\niCal bookings", "guest PIN valid only for\nbooking window"),
            (14, 20, "Fire-alarm panel\n(dry contact → GPIO)", "EMERGENCY state:\nfail-safe release, logged"),
            (86, 20, "Google Sheets\nvisitor register", "daily audit export for\noffice / lab managers"),
            (50, 96, "Google Home (Matter\nroadmap) / IFTTT", "webhook: 'door unlocked'\n→ hall lights on"),
            (50, 10, "Email (Firebase\nTrigger Email ext.)", "weekly security digest\n+ critical alerts")]
    for x, y, t, d in sats:
        box(ax, x - 13, y - 7, 26, 14, "", fill="white")
        ax.text(x, y + 2.8, t, ha="center", va="center", fontsize=8, fontweight="bold")
        ax.text(x, y - 3.6, d, ha="center", va="center", fontsize=7)
        dx, dy = 50 - x, 50 - y
        L = (dx ** 2 + dy ** 2) ** 0.5
        arrow(ax, x + dx / L * 9, y + dy / L * 8, 50 - dx / L * 15.5, 50 - dy / L * 15.5, both=True)
    save(fig, "f15_domain_integration.png")


# ------------------------------------------------------------ 16 feedback loop
def feedback_loop():
    fig, ax = canvas(10, 6.6)
    import math
    nodes = ["Alert raised\n(edge or cloud)", "User taps\n'This was me' / 'Not me'", "alerts/{id}.feedback\n+ feedback/{id}",
             "Nightly job:\nprecision, FP rate\nper site", "Retrain + tune\nthreshold", "Signed OTA model\n+ release notes", ]
    R = 32
    pos = []
    for i, n in enumerate(nodes):
        a = math.pi / 2 - i * 2 * math.pi / len(nodes)
        x, y = 50 + R * math.cos(a), 50 + R * math.sin(a)
        pos.append((x, y))
        box(ax, x - 12, y - 7, 24, 14, n, fs=7.8, fill=G1 if i % 2 else "white")
    for i in range(len(pos)):
        x1, y1 = pos[i]; x2, y2 = pos[(i + 1) % len(pos)]
        dx, dy = x2 - x1, y2 - y1; L = (dx * dx + dy * dy) ** 0.5
        arrow(ax, x1 + dx / L * 11, y1 + dy / L * 8.5, x2 - dx / L * 11, y2 - dy / L * 8.5)
    ax.text(50, 53, "Continuous-\nimprovement loop", ha="center", va="center", fontsize=10, fontweight="bold")
    ax.text(50, 42, "+ in-app feedback form\n→ GitHub Issues (triaged weekly)", ha="center", va="center", fontsize=7.8, style="italic")
    save(fig, "f16_feedback_loop.png")


# ------------------------------------------------------------ 17 community
def community():
    fig, ax = canvas(11, 6)
    for i, s in enumerate(["Site A\n(home)", "Site B\n(office)", "Site C\n(lab)"]):
        box(ax, 2, 70 - i * 26, 16, 16, s, fs=8.5, fill=G1)
        arrow(ax, 18, 78 - i * 26, 34, 52)
    box(ax, 34, 38, 22, 26, "Anonymiser\n(Cloud Function)\n\ndrop userRef, exact\ntime → hour bucket,\naddress → area", fs=7.8)
    box(ax, 62, 56, 34, 22, "Community Board\n\n'3 failed-keypad bursts in\nNilai area, 01:00–03:00'\n▲ 12 helpful   ✎ tips", fs=7.8, fill=G2)
    box(ax, 62, 22, 34, 22, "Household collaboration\n\nshared roles, guest hand-off,\nnotes on alerts, family digest", fs=7.8, fill=G1)
    box(ax, 62, 0, 34, 16, "Open-source repo + Discussions\nfeature votes, issue templates", fs=7.8)
    arrow(ax, 56, 55, 62, 64)
    arrow(ax, 79, 56, 79, 44, dashed=True, label="opt-in only", lx=6)
    arrow(ax, 79, 22, 79, 16, both=True)
    arrow(ax, 62, 70, 18, 86, dashed=True, label="area alert", ly=3)
    save(fig, "f17_community.png")


# ------------------------------------------------------------ 18 security layers
def security_layers():
    fig, ax = canvas(10, 6)
    layers = [("Physical", "capacitive-class fingerprint · DESFire-only allow-list · electronics inside · tamper ISR"),
              ("Device", "secure boot v2 · flash encryption · JTAG off · signed OTA · keys in eFuse"),
              ("Credential", "signed, versioned bundle (Ed25519) · 24 h validity · 6-digit PIN · exponential back-off"),
              ("Network", "WPA2/3 + PMF · IoT VLAN · TLS 1.2 to HiveMQ · per-device user + topic ACL"),
              ("Cloud", "Firestore rules · least-privilege service accounts · App Check · audit logs"),
              ("Data", "append-only events · SHA-256 hash chain · pseudonymous userRef · 90-day retention"),
              ("People", "TOTP MFA for admins · role-based UI · 'Not me' feedback · drift alert")]
    for i, (n, d) in enumerate(layers):
        y = 88 - i * 12.5
        ax.add_patch(Rectangle((2 + i * 1.5, y), 96 - i * 3, 10.5, fc=[ "white", G1, G2, G3][i % 4], ec="black", lw=1.1))
        ax.text(5 + i * 1.5, y + 5.25, n, fontsize=9, fontweight="bold", va="center")
        ax.text(22, y + 5.25, d, fontsize=7.8, va="center")
    save(fig, "f18_security_layers.png")


# ------------------------------------------------------------ 19 ci/cd
def cicd():
    fig, ax = canvas(11.5, 4.8, 115, 48)
    box(ax, 1, 16, 16, 20, "GitHub repo\nmonorepo\n(main + PRs)", fs=8.2, fill=G2)
    box(ax, 23, 16, 18, 20, "GitHub Actions\nlint · unit tests\nrules emulator", fs=8.2)
    outs = [(34, "PlatformIO build\n→ sign image\n→ OTA bucket"), (19, "firebase deploy\nhosting, functions,\nrules, indexes"),
            (4, "docker build →\nCloud Run bridge\n(min 1 instance)")]
    for y, t in outs:
        box(ax, 50, y, 22, 12, t, fs=7.6)
        arrow(ax, 41, 26, 50, y + 6)
    tgt = [(34, "ESP32-S3 fleet\n(A/B partitions,\nrollback)"), (19, "Firebase project\niot-final-sem"), (4, "Bridge service\nasia-southeast1")]
    for y, t in tgt:
        box(ax, 80, y, 22, 12, t, fs=7.6, fill=G1)
        arrow(ax, 72, y + 6, 80, y + 6)
    arrow(ax, 17, 26, 23, 26)
    ax.text(57, 1, "", fontsize=1)
    save(fig, "f19_cicd.png")


# ------------------------------------------------------------ 20 gantt
def gantt():
    tasks = [("Design report (C1)", 0, 4, "All"), ("Evaluation report (C2)", 4, 4, "All"),
             ("Hardware assembly & wiring", 7, 3, "Shweath, Alan"), ("Firmware: credentials & lock", 8, 4, "Shweath"),
             ("Firmware: net, outbox, OTA", 9, 4, "Saurav"), ("Broker + bridge + Firestore", 9, 3, "Saurav"),
             ("Cloud Functions & rules", 11, 3, "Saurav, Raunak"), ("Web dashboard & charts", 10, 5, "Raunak"),
             ("TinyML train/quantise/deploy", 11, 4, "Alan"), ("Domain & community features", 13, 3, "Raunak, Shweath"),
             ("Integration & testing", 14, 3, "All"), ("Video & documentation", 16, 2, "All")]
    fig, ax = plt.subplots(figsize=(11, 5))
    for i, (t, s, d, who) in enumerate(tasks):
        y = len(tasks) - i
        ax.barh(y, d, left=s, color=G3 if who == "All" else "white", edgecolor="black", hatch="" if who == "All" else "///")
        ax.text(s + d + 0.15, y, who, va="center", fontsize=7.5)
    ax.set_yticks(range(len(tasks), 0, -1)); ax.set_yticklabels([t[0] for t in tasks], fontsize=8.5)
    weeks = ["Aug W1", "Aug W3", "Sep W1", "Sep W3", "Oct W1", "Oct W3", "Nov W1", "Nov W3", "Dec W1"]
    ax.set_xticks(range(0, 18, 2)); ax.set_xticklabels(weeks, fontsize=8)
    ax.set_xlim(0, 20.5); ax.grid(axis="x", color="#dddddd"); ax.set_axisbelow(True)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    save(fig, "f20_gantt.png")


# ------------------------------------------------------------ 21 contribution matrix
def contribution():
    import numpy as np
    members = ["Saurav Nepal", "Shweath Gaire", "Alan Gaire", "Raunak Dahal"]
    areas = ["Architecture", "Hardware", "Firmware", "Cloud/DB", "Web app", "TinyML", "Domain/Comm.", "Testing", "Video/Docs"]
    M = np.array([[3, 1, 2, 3, 1, 1, 1, 2, 3],
                  [1, 3, 3, 1, 1, 1, 2, 2, 2],
                  [1, 2, 1, 1, 1, 3, 1, 3, 2],
                  [1, 1, 1, 2, 3, 1, 3, 2, 2]])
    fig, ax = plt.subplots(figsize=(10.5, 3.6))
    ax.imshow(M, cmap="Greys", vmin=0, vmax=4.2, aspect="auto")
    lab = {1: "Support", 2: "Co-own", 3: "Lead"}
    for i in range(4):
        for j in range(len(areas)):
            ax.text(j, i, lab[M[i, j]], ha="center", va="center", fontsize=8,
                    color="white" if M[i, j] == 3 else "black", fontweight="bold" if M[i, j] == 3 else "normal")
    ax.set_xticks(range(len(areas))); ax.set_xticklabels(areas, fontsize=8.5)
    ax.set_yticks(range(4)); ax.set_yticklabels(members, fontsize=9)
    ax.tick_params(length=0)
    fig.tight_layout()
    save(fig, "f21_contribution.png")


# ------------------------------------------------------------ 22 latency budget (targets)
def latency_targets():
    fig, ax = plt.subplots(figsize=(10, 3.8))
    paths = ["Keypad (last key → bolt)", "RFID DESFire (tap → bolt)", "Fingerprint R307 (touch → bolt)",
             "Event → dashboard (live)", "Remote unlock (tap → ack)"]
    target = [400, 400, 1200, 2000, 3000]
    est = [50, 245, 1000, 1100, 1300]
    y = range(len(paths))
    ax.barh([i + 0.18 for i in y], est, height=0.34, color=G3, edgecolor="black", label="Engineering estimate (Component 2)")
    ax.barh([i - 0.18 for i in y], target, height=0.34, color="white", edgecolor="black", hatch="..", label="Acceptance target (this prototype)")
    ax.set_yticks(list(y)); ax.set_yticklabels(paths, fontsize=8.5); ax.invert_yaxis()
    ax.set_xlabel("milliseconds"); ax.legend(fontsize=8, frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.18), ncol=2)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    save(fig, "f22_latency_targets.png")


# ------------------------------------------------------------ screenshot placeholders
PLACEHOLDERS = {
    "p01_hardware_photo.png": ("PHOTO", "Assembled prototype: ESP32-S3, R307, PN532, keypad, OLED,\nsolenoid and reed switch mounted on the test door panel"),
    "p02_serial_monitor.png": ("SCREENSHOT", "Serial monitor: boot log (secure boot, bundle v·n loaded),\ncredential events and TinyML edgeScore per event"),
    "p03_hivemq_console.png": ("SCREENSHOT", "HiveMQ Cloud console: connected client lock_front_01,\nmessage rate on home/site_res01/lock/+/event"),
    "p04_firestore_console.png": ("SCREENSHOT", "Firebase console → Firestore: sites/site_res01/events\nwith a newly written event document expanded"),
    "p05_dashboard_live.png": ("SCREENSHOT", "Web dashboard (live): status cards, 14-day chart,\nrisk queue and live event stream"),
    "p06_history.png": ("SCREENSHOT", "History & Analytics page: filters, paged history table,\nhour-of-day heat-strip and method breakdown"),
    "p07_alert_feedback.png": ("SCREENSHOT", "Alert detail with explanation and the\n'This was me' / 'Not me' feedback buttons"),
    "p08_telegram.png": ("SCREENSHOT", "Telegram bot: anomaly alert with inline\n'Lock now' and 'It was me' buttons"),
    "p09_community.png": ("SCREENSHOT", "Community Board and Home Security Score page\nwith badges and the weekly streak"),
    "p10_tinyml_demo.png": ("SCREENSHOT", "TinyML demo: anomalous keypad burst at night → edgeScore ≥ 1.0,\nbuzzer sounds, OLED shows 'ALERT', event flagged priority"),
}


def placeholders():
    for name, (kind, text) in PLACEHOLDERS.items():
        fig, ax = canvas(10, 4.2)
        ax.add_patch(Rectangle((1, 2), 98, 96, fc="#f7f7f7", ec="black", lw=1.4, linestyle=(0, (6, 4))))
        ax.text(50, 70, "[ INSERT %s HERE ]" % kind, ha="center", va="center", fontsize=15, fontweight="bold")
        ax.text(50, 40, text, ha="center", va="center", fontsize=11)
        ax.text(50, 12, "Replace this box with the real capture from the prototype before submission", ha="center",
                fontsize=8.5, style="italic")
        save(fig, name)


if __name__ == "__main__":
    for f in (architecture, hardware, firmware_tasks, state_machine, pipeline, seq_event, seq_unlock, firestore_model,
              sitemap, wireframe, engagement, tinyml_pipeline, autoencoder, inference_action, domain, feedback_loop,
              community, security_layers, cicd, gantt, contribution, latency_targets, placeholders):
        f()
    print("done", len(os.listdir(OUT)))
