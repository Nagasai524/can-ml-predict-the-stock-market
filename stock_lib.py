"""Shared helpers for the stock-market ML demo.

Used by BOTH the Jupyter notebook and the Streamlit app, so the numbers you
show in the two places always match.

Pipeline:  load_prices -> add_features -> make_target -> split -> train/evaluate
"""
from __future__ import annotations

import zlib
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, precision_score, recall_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

DATA_DIR = Path(__file__).parent / "data"

UNIVERSES = {
    "India (NSE)": {
        "NIFTY 50 index": "^NSEI",
        "Reliance": "RELIANCE.NS",
        "TCS": "TCS.NS",
        "Infosys": "INFY.NS",
        "HDFC Bank": "HDFCBANK.NS",
        "ITC": "ITC.NS",
    },
    "USA": {
        "S&P 500 index": "^GSPC",
        "Apple": "AAPL",
        "Microsoft": "MSFT",
        "Nvidia": "NVDA",
        "Tesla": "TSLA",
    },
}

FEATURES = [
    "ret_1d", "ret_2d", "ret_5d", "ret_10d",
    "ma_ratio_5_20", "ma_ratio_10_50",
    "volatility_10d", "rsi_14", "volume_change",
]


# ----------------------------------------------------------------------------
# 1. DATA
# ----------------------------------------------------------------------------
def _safe_name(ticker: str) -> str:
    return ticker.replace("^", "IDX_").replace(".", "_")


def _synthetic_prices(ticker: str, start: str, end: str | None) -> pd.DataFrame:
    """Random-walk fallback so the demo never dies without internet.
    Clearly flagged via df.attrs['source'] == 'synthetic'."""
    rng = np.random.default_rng(zlib.crc32(ticker.encode()))
    idx = pd.bdate_range(start=start, end=end or pd.Timestamp.today().normalize())
    ret = rng.normal(0.0004, 0.015, len(idx))
    close = 100 * np.exp(np.cumsum(ret))
    df = pd.DataFrame(
        {
            "Open": close * (1 + rng.normal(0, 0.003, len(idx))),
            "High": close * 1.01,
            "Low": close * 0.99,
            "Close": close,
            "Volume": rng.integers(1_000_000, 5_000_000, len(idx)),
        },
        index=idx,
    )
    df.index.name = "Date"
    df.attrs["source"] = "synthetic"
    return df


def load_prices(ticker: str, start: str = "2015-01-01", end: str | None = None,
                refresh: bool = False) -> pd.DataFrame:
    """Daily OHLCV. Order of preference: cached CSV -> yfinance -> synthetic.

    Caching to data/<ticker>.csv means the live demo works offline.
    """
    DATA_DIR.mkdir(exist_ok=True)
    path = DATA_DIR / f"{_safe_name(ticker)}.csv"

    df = None
    if path.exists() and not refresh:
        df = pd.read_csv(path, index_col=0, parse_dates=True)
        df.attrs["source"] = "cache"
    else:
        try:
            import yfinance as yf

            raw = yf.download(ticker, start=start, end=end, progress=False, auto_adjust=True)
            if isinstance(raw.columns, pd.MultiIndex):
                raw.columns = raw.columns.get_level_values(0)
            raw = raw[["Open", "High", "Low", "Close", "Volume"]].dropna(how="all")
            if len(raw) > 200:
                raw.to_csv(path)
                df = raw
                df.attrs["source"] = "yfinance"
        except Exception:
            df = None

    if df is None:
        if path.exists():  # refresh failed, fall back to old cache
            df = pd.read_csv(path, index_col=0, parse_dates=True)
            df.attrs["source"] = "cache"
        else:
            df = _synthetic_prices(ticker, start, end)

    df = df.sort_index()
    df = df.loc[start:] if end is None else df.loc[start:end]
    return df


# ----------------------------------------------------------------------------
# 2. FEATURES + TARGET
# ----------------------------------------------------------------------------
def _rsi(close: pd.Series, n: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0).rolling(n).mean()
    loss = (-delta.clip(upper=0)).rolling(n).mean()
    rs = gain / loss.replace(0, np.nan)
    return 100 - 100 / (1 + rs)


def add_features(df: pd.DataFrame) -> pd.DataFrame:
    """Turn raw prices into model inputs. Every feature uses ONLY past data."""
    out = df.copy()
    c = out["Close"]
    out["ret_1d"] = c.pct_change(1)
    out["ret_2d"] = c.pct_change(2)
    out["ret_5d"] = c.pct_change(5)
    out["ret_10d"] = c.pct_change(10)
    out["ma_5"] = c.rolling(5).mean()
    out["ma_10"] = c.rolling(10).mean()
    out["ma_20"] = c.rolling(20).mean()
    out["ma_50"] = c.rolling(50).mean()
    out["ma_ratio_5_20"] = out["ma_5"] / out["ma_20"] - 1
    out["ma_ratio_10_50"] = out["ma_10"] / out["ma_50"] - 1
    out["volatility_10d"] = out["ret_1d"].rolling(10).std()
    out["rsi_14"] = _rsi(c)
    out["volume_change"] = out["Volume"].pct_change().replace([np.inf, -np.inf], np.nan)
    return out


def make_target(df: pd.DataFrame) -> pd.DataFrame:
    """target = 1 if TOMORROW's close is higher than today's, else 0.

    shift(-1) looks one row into the future. That's fine for a label, but it
    is exactly why we must never use it as a feature.
    """
    out = df.copy()
    out["next_ret"] = out["Close"].pct_change().shift(-1)
    out["target"] = (out["next_ret"] > 0).astype(int)
    out = out.iloc[:-1]  # last row has no "tomorrow"
    return out


def prepare_dataset(ticker: str, start: str = "2015-01-01", end: str | None = None) -> pd.DataFrame:
    df = load_prices(ticker, start, end)
    src = df.attrs.get("source", "unknown")
    out = make_target(add_features(df)).dropna(subset=FEATURES + ["target"])
    out.attrs["source"] = src
    return out


# ----------------------------------------------------------------------------
# 3. SPLITS
# ----------------------------------------------------------------------------
def time_split(data: pd.DataFrame, test_frac: float = 0.2):
    """Correct for time series: train on the past, test on the future."""
    cut = int(len(data) * (1 - test_frac))
    train, test = data.iloc[:cut], data.iloc[cut:]
    return train, test


def random_split(data: pd.DataFrame, test_frac: float = 0.2, seed: int = 42):
    """WRONG for time series (leaks the future into training). Used on purpose
    to show how leakage inflates scores."""
    train, test = train_test_split(data, test_size=test_frac, random_state=seed, shuffle=True)
    return train.sort_index(), test.sort_index()


# ----------------------------------------------------------------------------
# 4. MODELS + EVALUATION
# ----------------------------------------------------------------------------
def build_model(name: str):
    if name == "Logistic Regression":
        return make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))
    if name == "Random Forest":
        return RandomForestClassifier(
            n_estimators=200, max_depth=6, min_samples_leaf=20, random_state=42, n_jobs=-1
        )
    raise ValueError(name)


MODEL_NAMES = ["Logistic Regression", "Random Forest"]


def evaluate(model, train: pd.DataFrame, test: pd.DataFrame) -> dict:
    model.fit(train[FEATURES], train["target"])
    pred = model.predict(test[FEATURES])
    y = test["target"]
    baseline = int(train["target"].mean() >= 0.5)  # "always predict the majority class"
    return {
        "model": model,
        "pred": pred,
        "accuracy": accuracy_score(y, pred),
        "baseline_accuracy": accuracy_score(y, np.full(len(y), baseline)),
        "precision": precision_score(y, pred, zero_division=0),
        "recall": recall_score(y, pred, zero_division=0),
        "confusion": confusion_matrix(y, pred, labels=[0, 1]),
        "train_accuracy": accuracy_score(train["target"], model.predict(train[FEATURES])),
    }


def backtest(test: pd.DataFrame, pred: np.ndarray, cost: float = 0.0) -> pd.DataFrame:
    """Toy strategy: hold the stock on days the model says 'up', stay in cash otherwise.
    Compared with simply buying and holding. `cost` = per-trade cost (fraction)."""
    bt = pd.DataFrame(index=test.index)
    bt["buy_hold"] = (1 + test["next_ret"]).cumprod()
    position = pd.Series(pred, index=test.index)
    trades = position.diff().abs().fillna(position.iloc[0])
    strat_ret = test["next_ret"] * position - trades * cost
    bt["model_strategy"] = (1 + strat_ret).cumprod()
    return bt


def feature_importance(model) -> pd.Series:
    if hasattr(model, "feature_importances_"):
        imp = model.feature_importances_
    else:  # pipeline with logistic regression
        imp = np.abs(model[-1].coef_[0])
    return pd.Series(imp, index=FEATURES).sort_values(ascending=False)


def run_experiment(data: pd.DataFrame, model_name: str, split: str = "time", test_frac: float = 0.2):
    splitter = time_split if split == "time" else random_split
    train, test = splitter(data, test_frac)
    res = evaluate(build_model(model_name), train, test)
    res["train"], res["test"] = train, test
    return res


# ----------------------------------------------------------------------------
# 5. CLI: refresh the cached data (needs internet)
#    python stock_lib.py --refresh
# ----------------------------------------------------------------------------
if __name__ == "__main__":
    import sys

    if "--refresh" in sys.argv:
        for market, stocks in UNIVERSES.items():
            for label, tk in stocks.items():
                d = load_prices(tk, refresh=True)
                print(f"{tk:12s} {d.attrs.get('source'):10s} {len(d):5d} rows  last: {d.index.max():%Y-%m-%d}")
    else:
        print("Usage: python stock_lib.py --refresh   (re-download all cached price data)")
