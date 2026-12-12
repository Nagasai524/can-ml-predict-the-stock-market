"""Runs the experiments once and saves results.json, which the slide builder reads,
so slide numbers match the notebook and dashboard exactly.

Run from the repo root: python tools/compute_results.py
"""
import json
import sys
import warnings
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))  # so `import stock_lib` works from tools/
import stock_lib as sl  # noqa: E402

warnings.filterwarnings("ignore")

MARKET, HEADLINE = "India (NSE)", "Reliance"
START = "2015-01-01"

out = {"market": MARKET, "stocks": [], "leak": {}, "sources": {}}

# --- every stock in the universe, random forest, time split
for name, tk in sl.UNIVERSES[MARKET].items():
    d = sl.prepare_dataset(tk, START)
    r = sl.run_experiment(d, "Random Forest", "time")
    out["stocks"].append({"name": name, "acc": r["accuracy"], "base": r["baseline_accuracy"]})
    out["sources"][name] = d.attrs.get("source")

# --- headline stock
d = sl.prepare_dataset(sl.UNIVERSES[MARKET][HEADLINE], START)
ret = d["ret_1d"].dropna() * 100
counts, edges = np.histogram(ret.clip(-6, 6), bins=24, range=(-6, 6))
labels = [f"{(edges[i] + edges[i + 1]) / 2:.1f}" for i in range(len(counts))]

r_rf = sl.run_experiment(d, "Random Forest", "time")
bt = sl.backtest(r_rf["test"], r_rf["pred"], cost=0.001)
for m in sl.MODEL_NAMES:
    out["leak"][m] = {
        "time": sl.run_experiment(d, m, "time")["accuracy"],
        "random": sl.run_experiment(d, m, "random")["accuracy"],
    }

out["headline"] = {
    "name": HEADLINE,
    "rows": int(len(d)),
    "acc": r_rf["accuracy"],
    "base": r_rf["baseline_accuracy"],
    "edge": (r_rf["accuracy"] - r_rf["baseline_accuracy"]) * 100,
    "mean_ret": float(ret.mean()),
    "std_ret": float(ret.std()),
    "autocorr": float(d["ret_1d"].corr(d["ret_1d"].shift(1))),
    "strat": float(bt["model_strategy"].iloc[-1]),
    "bh": float(bt["buy_hold"].iloc[-1]),
}
out["hist"] = {"labels": labels, "counts": counts.tolist()}

# --- extras for the "worked example" and "confusion matrix" slides
ex = d.iloc[1000:1005]
out["example_rows"] = [
    {"date": f"{i:%d %b %Y}", "close": float(r["Close"]), "ret_1d": float(r["ret_1d"] * 100),
     "ma_ratio": float(r["ma_ratio_5_20"] * 100), "rsi": float(r["rsi_14"]), "target": int(r["target"])}
    for i, r in ex.iterrows()
]
cm = r_rf["confusion"]
out["confusion"] = {"tn": int(cm[0][0]), "fp": int(cm[0][1]), "fn": int(cm[1][0]), "tp": int(cm[1][1]),
                    "precision": float(r_rf["precision"]), "recall": float(r_rf["recall"])}

# --- story slides: NIFTY 50 buy-and-hold vs a hypothetical "crystal ball"
nifty = sl.load_prices(sl.UNIVERSES["India (NSE)"]["NIFTY 50 index"], START)["Close"].dropna()
daily = nifty.pct_change().dropna()
growth = (1 + daily).cumprod() * 100_000
sample = growth.iloc[::21]
out["story"] = {
    "start_date": f"{nifty.index[0]:%d %b %Y}", "end_date": f"{nifty.index[-1]:%d %b %Y}",
    "years": round((nifty.index[-1] - nifty.index[0]).days / 365.25, 1),
    "invested": 100_000,
    "buy_hold": float(growth.iloc[-1]),
    "oracle": float(100_000 * (1 + daily[daily > 0]).prod()),
    "up_days": float((daily > 0).mean()),
    "curve_labels": [f"{i:%b %Y}" for i in sample.index],
    "curve_values": [round(float(v)) for v in sample.values],
}

with open(HERE / "results.json", "w") as f:
    json.dump(out, f, indent=2)
print(json.dumps(out["headline"], indent=2))
print("sources:", out["sources"])
for s in out["stocks"]:
    print(f"{s['name']:16s} model {s['acc']:.3f}  base {s['base']:.3f}")
print("leak:", {k: {a: round(b, 3) for a, b in v.items()} for k, v in out["leak"].items()})
