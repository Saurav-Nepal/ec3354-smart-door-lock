"""Train, threshold, quantise and export the on-device anomaly model.

    python train_autoencoder.py            # writes export/, ../firmware/src/model_data.{h,cpp}, results.md

Data: synthetic household traffic (data/generate.py logic below) — 12 households × 60 days of normal
use, plus a held-out fortnight with four injected anomaly types. Training uses normal events only.
"""
import json
import math
import os
import random
import time

import numpy as np
import tensorflow as tf

from features import METHODS, N_FEATURES, build_features

HERE = os.path.dirname(os.path.abspath(__file__))
EXPORT = os.path.join(HERE, "export")
FW_SRC = os.path.join(HERE, "..", "firmware", "src")
os.makedirs(EXPORT, exist_ok=True)
SEED = 3354
random.seed(SEED)
np.random.seed(SEED)
tf.random.set_seed(SEED)


# ------------------------------------------------------------------ synthetic households
def make_household(hid):
    rng = random.Random(SEED + hid)
    people = []
    for p in range(rng.randint(2, 5)):
        windows = [(rng.uniform(6, 9), 0.6), (rng.uniform(16.5, 21), 1.0)]
        if rng.random() < 0.4:
            windows.append((rng.uniform(11, 14), 0.8))
        people.append({"user": f"h{hid}u{p}", "primary": rng.choice(["fingerprint", "fingerprint", "rfid", "nfc"]),
                       "windows": windows, "weekend_shift": rng.uniform(1, 3)})
    return people


def normal_days(people, days, start_t, rng):
    evs = []
    for d in range(days):
        weekday = d % 7
        for p in people:
            for (centre, spread) in p["windows"]:
                if rng.random() < (0.55 if weekday >= 5 else 0.85):
                    hour = centre + (p["weekend_shift"] if weekday >= 5 else 0) + rng.gauss(0, spread * 0.35)
                    hour = min(max(hour, 5.2), 22.8)
                    method = p["primary"] if rng.random() < 0.92 else rng.choice(["keypad", "fingerprint", "rfid", "remote"])
                    fails = 1 if (method == "fingerprint" and rng.random() < 0.05) else 0
                    t = start_t + d * 86400 + hour * 3600
                    for k in range(fails):      # occasional wet-finger rejection, then success
                        evs.append(dict(t=t - 6, hour=hour, weekday=weekday, method=method, granted=False, known=True,
                                        fail=k + 1, dwell=0, tamper=False, user=p["user"]))
                    evs.append(dict(t=t, hour=hour, weekday=weekday, method=method, granted=True, known=True, fail=0,
                                    dwell=rng.uniform(3, 25), tamper=False, user=p["user"]))
    for e in evs:
        e.update(on_battery=rng.random() < 0.01, offline=rng.random() < 0.02, rssi=rng.randint(-72, -52))
    evs.sort(key=lambda e: e["t"])
    return evs


def inject(kind, day_t, weekday, people, rng):
    """Returns a list of anomalous events (the last one is the scored anomaly)."""
    p = rng.choice(people)
    hour = rng.uniform(0.5, 4.5)
    base = dict(weekday=weekday, on_battery=False, offline=False, rssi=-62, tamper=False, dwell=0)
    t = day_t + hour * 3600
    if kind == "night_pin_burst":       # 3 wrong PINs then a valid PIN at night (the report's scenario)
        evs = [dict(base, t=t + 9 * i, hour=hour, method="keypad", granted=False, known=False, fail=i + 1, user=None) for i in range(3)]
        evs.append(dict(base, t=t + 40, hour=hour, method="keypad", granted=True, known=True, fail=3, dwell=46, user=p["user"]))
        return evs
    if kind == "unknown_card_burst":    # cloned / unknown cards tried repeatedly
        return [dict(base, t=t + 7 * i, hour=hour, method="rfid", granted=False, known=False, fail=i + 1, user=None) for i in range(4)]
    if kind == "method_switch_night":   # valid credential, wrong method, wrong hour
        m = next(x for x in ["keypad", "rfid", "nfc", "fingerprint"] if x != p["primary"])
        return [dict(base, t=t, hour=hour, method=m, granted=True, known=True, fail=0, dwell=rng.uniform(60, 240), user=p["user"])]
    if kind == "tamper_attempt":        # vibration followed by a denied attempt
        return [dict(base, t=t, hour=hour, method="keypad", granted=False, known=False, fail=1, tamper=True, user=None)]
    raise ValueError(kind)


def profiles_from(evs):
    by = {}
    for e in evs:
        if e["user"] and e["granted"]:
            by.setdefault(e["user"], []).append(e["hour"])
    out = {}
    for u, hs in by.items():
        ang = [2 * math.pi * h / 24 for h in hs]
        mean = (math.atan2(np.mean(np.sin(ang)), np.mean(np.cos(ang))) * 24 / (2 * math.pi)) % 24
        dev = [min(abs(h - mean), 24 - abs(h - mean)) for h in hs]
        out[u] = {"mean": mean, "std": max(float(np.std(dev)) + 1.0, 1.0)}
    return out


def featurise(evs, profiles):
    X, hist = [], []
    for e in evs:
        X.append(build_features(e, hist, profiles.get(e["user"])))
        hist.append(e)
    return np.array(X, dtype=np.float32)


# ------------------------------------------------------------------ build datasets
rng = random.Random(SEED)
T0 = 1_760_000_000
train_X, val_X, normal_test, anomaly_sets = [], [], [], {k: [] for k in
                                                        ["night_pin_burst", "unknown_card_burst", "method_switch_night", "tamper_attempt"]}
for hid in range(12):
    people = make_household(hid)
    hist_evs = normal_days(people, 60, T0, rng)
    prof = profiles_from(hist_evs)
    X = featurise(hist_evs, prof)
    idx = np.random.permutation(len(X))
    cut = int(0.8 * len(X))
    train_X.append(X[idx[:cut]])
    val_X.append(X[idx[cut:]])
    # held-out fortnight: normal traffic, scored as a stream
    test_evs = normal_days(people, 14, T0 + 60 * 86400, rng)
    normal_test.append(featurise(hist_evs[-8:] + test_evs, prof)[8:])
    # injected anomalies, each scored in the context of that day's normal traffic
    for k in anomaly_sets:
        for _ in range(50 // 12 + 1):
            day = rng.randint(0, 13)
            day_t = T0 + (60 + day) * 86400
            ctx = [e for e in test_evs if e["t"] < day_t][-8:]
            anom = inject(k, day_t, day % 7, people, rng)
            Xa = featurise(ctx + anom, prof)
            anomaly_sets[k].append(Xa[-1])

train_X, val_X = np.concatenate(train_X), np.concatenate(val_X)
normal_test = np.concatenate(normal_test)
anomaly_sets = {k: np.array(v[:50]) for k, v in anomaly_sets.items()}
print(f"train {train_X.shape}, val {val_X.shape}, normal test {normal_test.shape}, anomalies {[len(v) for v in anomaly_sets.values()]}")

# ------------------------------------------------------------------ model
inp = tf.keras.Input(shape=(N_FEATURES,))
x = tf.keras.layers.Dense(12, activation="relu")(inp)
z = tf.keras.layers.Dense(6, activation="relu")(x)
x = tf.keras.layers.Dense(12, activation="relu")(z)
out = tf.keras.layers.Dense(N_FEATURES)(x)
ae = tf.keras.Model(inp, out)
ae.compile(tf.keras.optimizers.Adam(1e-3), "mse")
hist = ae.fit(train_X, train_X, validation_data=(val_X, val_X), epochs=120, batch_size=64, verbose=0,
              callbacks=[tf.keras.callbacks.EarlyStopping(patience=10, restore_best_weights=True)])
epochs = len(hist.history["loss"])
mse = lambda m, X: np.mean((m(X) - X) ** 2, axis=1)
val_err = mse(lambda X: ae.predict(X, verbose=0), val_X)
THRESHOLD = float(np.percentile(val_err, 99.5))

# ------------------------------------------------------------------ int8 conversion
def rep():
    for row in train_X[np.random.choice(len(train_X), 300, replace=False)]:
        yield [row.reshape(1, N_FEATURES)]

# Keras 3 models must go through a SavedModel export before int8 conversion (TF 2.16 converter issue).
import tempfile
_sm = os.path.join(tempfile.mkdtemp(), "door_ae_savedmodel")
ae.export(_sm)
conv = tf.lite.TFLiteConverter.from_saved_model(_sm)
conv.optimizations = [tf.lite.Optimize.DEFAULT]
conv.representative_dataset = rep
conv.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS_INT8]
conv.inference_input_type = tf.int8
conv.inference_output_type = tf.int8
tfl = conv.convert()
open(os.path.join(EXPORT, "door_ae_int8.tflite"), "wb").write(tfl)

interp = tf.lite.Interpreter(model_content=tfl)
interp.allocate_tensors()
ind, outd = interp.get_input_details()[0], interp.get_output_details()[0]


def int8_predict(X):
    s_in, z_in = ind["quantization"]
    s_out, z_out = outd["quantization"]
    res = []
    for row in X:
        q = np.clip(np.round(row / s_in + z_in), -128, 127).astype(np.int8).reshape(1, -1)
        interp.set_tensor(ind["index"], q)
        interp.invoke()
        res.append((interp.get_tensor(outd["index"]).astype(np.float32) - z_out) * s_out)
    return np.vstack(res)


def edge(model_fn, X):
    return mse(model_fn, X) / THRESHOLD

# ------------------------------------------------------------------ evaluation
f32 = lambda X: ae.predict(X, verbose=0)
results = {}
for k, X in anomaly_sets.items():
    results[k] = float(np.mean(edge(int8_predict, X) >= 1.0))
all_anom = np.concatenate(list(anomaly_sets.values()))
detect = float(np.mean(edge(int8_predict, all_anom) >= 1.0))
normal_edge = edge(int8_predict, normal_test)
fa_rate = float(np.mean(normal_edge >= 1.0))
events_per_site_fortnight = len(normal_test) / 12
fa_per_fortnight = fa_rate * events_per_site_fortnight
agree_X = np.concatenate([val_X, all_anom])
agreement = float(np.mean((edge(f32, agree_X) >= 1.0) == (edge(int8_predict, agree_X) >= 1.0)))
t0 = time.perf_counter()
int8_predict(val_X[:1000])
host_us = (time.perf_counter() - t0) / min(1000, len(val_X)) * 1e6

# ------------------------------------------------------------------ export to firmware
with open(os.path.join(FW_SRC, "model_data.h"), "w") as f:
    f.write("// Generated by tinyml/train_autoencoder.py — do not edit.\n#pragma once\n")
    f.write("extern const unsigned char g_door_ae_model[];\nextern const int g_door_ae_model_len;\n")
    f.write(f"constexpr float kDoorAeThreshold = {THRESHOLD:.8f}f;   // 99.5th percentile of validation MSE\n")
with open(os.path.join(FW_SRC, "model_data.cpp"), "w") as f:
    f.write('// Generated by tinyml/train_autoencoder.py — do not edit.\n#include "model_data.h"\n')
    f.write("alignas(16) const unsigned char g_door_ae_model[] = {\n")
    for i in range(0, len(tfl), 16):
        f.write("  " + ", ".join(f"0x{b:02x}" for b in tfl[i:i + 16]) + ",\n")
    f.write(f"}};\nconst int g_door_ae_model_len = {len(tfl)};\n")

params = ae.count_params()
summary = {
    "train_events": int(len(train_X)), "val_events": int(len(val_X)), "normal_test_events": int(len(normal_test)),
    "anomalies": int(len(all_anom)), "epochs": epochs, "final_val_loss": float(hist.history["val_loss"][-1]),
    "parameters": int(params), "tflite_int8_bytes": len(tfl), "threshold_mse": THRESHOLD,
    "detection_rate": detect, "detection_by_type": results, "false_alarm_rate_per_event": fa_rate,
    "false_alarms_per_site_fortnight": fa_per_fortnight, "int8_float_agreement": agreement,
    "host_int8_latency_us": host_us,
}
json.dump(summary, open(os.path.join(EXPORT, "metrics.json"), "w"), indent=2)

with open(os.path.join(HERE, "results.md"), "w") as f:
    f.write("# TinyML results\n\nGenerated by `train_autoencoder.py` (seed 3354). Data are synthetic: 12 households × 60 days of "
            "normal use for training, a held-out fortnight per household for false-alarm measurement, and 200 injected "
            "anomalies (50 per type). On-device latency must be measured on the ESP32-S3 (`[EVENT] … us` in the serial log).\n\n")
    f.write("| Metric | Target | Result |\n|---|---|---|\n")
    f.write(f"| Detection rate on injected anomalies | ≥ 85 % | {detect*100:.1f} % |\n")
    for k, v in results.items():
        f.write(f"| — {k.replace('_', ' ')} | | {v*100:.1f} % |\n")
    f.write(f"| False alarms (edge score ≥ 1.0) per site per fortnight | ≤ 1 | {fa_per_fortnight:.2f} |\n")
    f.write(f"| Int8 vs float decision agreement | ≥ 98 % | {agreement*100:.1f} % |\n")
    f.write(f"| Int8 model size | ≤ 20 KB | {len(tfl)/1024:.1f} KB ({len(tfl)} B) |\n")
    f.write(f"| Parameters | — | {params} |\n")
    f.write(f"| Threshold (99.5th pct validation MSE) | — | {THRESHOLD:.6f} |\n")
    f.write(f"| Epochs (early stopping) | ≤ 120 | {epochs} |\n")
    f.write(f"| Int8 inference on host (Python, for reference) | — | {host_us:.0f} µs |\n")
print(json.dumps(summary, indent=2))
