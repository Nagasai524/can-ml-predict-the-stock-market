"""Streamlit dashboard: Can ML predict the stock market?

Run:  streamlit run app.py
"""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

import stock_lib as sl

st.set_page_config(page_title="Can ML predict stocks?", page_icon="📈", layout="wide")


# ---------------------------------------------------------------- data (cached)
@st.cache_data(show_spinner="Loading prices...")
def get_data(ticker: str, start: str):
    d = sl.prepare_dataset(ticker, start)
    return d, d.attrs.get("source", "unknown")


# ---------------------------------------------------------------- sidebar
st.sidebar.title("Controls")
market = st.sidebar.selectbox("Market", list(sl.UNIVERSES))
name = st.sidebar.selectbox("Stock / index", list(sl.UNIVERSES[market]))
ticker = sl.UNIVERSES[market][name]
start_year = st.sidebar.slider("Start year", 2010, 2023, 2015)
model_name = st.sidebar.selectbox("Model", sl.MODEL_NAMES)
test_frac = st.sidebar.slider("Test set size", 0.1, 0.4, 0.2, 0.05)
st.sidebar.markdown("---")
split_choice = st.sidebar.radio(
    "Train/test split",
    ["Time-based (correct)", "Random shuffle (leaky!)"],
    help="Random shuffling lets the model peek at the future. Try it and watch accuracy jump.",
)
cost_bps = st.sidebar.slider("Trading cost per trade (basis points)", 0, 50, 10)
st.sidebar.caption("Educational demo. Not financial advice.")

data, source = get_data(ticker, f"{start_year}-01-01")

st.title("📈 Can Machine Learning Predict the Stock Market?")
st.caption(f"{name} ({ticker}) · {len(data):,} trading days · "
           f"{data.index.min():%d %b %Y} → {data.index.max():%d %b %Y}")
if source == "synthetic":
    st.warning("No internet and no cached data: showing **synthetic random-walk data** "
               "(which is, ironically, a fair stand-in for the real thing).")
elif source == "cache":
    st.info("Using cached data from the `data/` folder (offline mode).")

tab1, tab2, tab3, tab4 = st.tabs(
    ["1 · Explore the data", "2 · Features", "3 · Model & evaluation", "4 · The leakage trap"]
)

# ---------------------------------------------------------------- TAB 1: EDA
with tab1:
    c1, c2, c3, c4 = st.columns(4)
    daily = data["ret_1d"]
    c1.metric("Latest close", f"{data['Close'].iloc[-1]:,.2f}")
    c2.metric("Avg daily return", f"{daily.mean() * 100:.3f}%")
    c3.metric("Daily volatility", f"{daily.std() * 100:.2f}%")
    c4.metric("% days price rose", f"{data['target'].mean() * 100:.1f}%")

    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.75, 0.25],
                        vertical_spacing=0.03)
    fig.add_trace(go.Scatter(x=data.index, y=data["Close"], name="Close", line=dict(width=1.5)), 1, 1)
    fig.add_trace(go.Scatter(x=data.index, y=data["ma_20"], name="20-day MA", line=dict(width=1)), 1, 1)
    fig.add_trace(go.Scatter(x=data.index, y=data["ma_50"], name="50-day MA", line=dict(width=1)), 1, 1)
    fig.add_trace(go.Bar(x=data.index, y=data["Volume"], name="Volume", marker_color="#9aa5b1"), 2, 1)
    fig.update_layout(height=480, margin=dict(t=10, b=10), legend=dict(orientation="h"))
    st.plotly_chart(fig, width="stretch")

    left, right = st.columns(2)
    with left:
        st.subheader("Distribution of daily returns")
        h = go.Figure(go.Histogram(x=daily * 100, nbinsx=80))
        h.update_layout(height=300, xaxis_title="Daily return (%)", margin=dict(t=10))
        st.plotly_chart(h, width="stretch")
        st.caption("Roughly bell-shaped with fat tails: most days are boring, a few are wild.")
    with right:
        st.subheader("Is yesterday's return related to today's?")
        s = go.Figure(go.Scattergl(x=daily.shift(1) * 100, y=daily * 100, mode="markers",
                                   marker=dict(size=3, opacity=0.4)))
        s.update_layout(height=300, xaxis_title="Yesterday's return (%)",
                        yaxis_title="Today's return (%)", margin=dict(t=10))
        st.plotly_chart(s, width="stretch")
        corr = daily.corr(daily.shift(1))
        st.caption(f"Correlation = **{corr:.3f}**. Close to zero means almost no linear signal. "
                   "This is why prediction is hard.")

# ---------------------------------------------------------------- TAB 2: features
with tab2:
    st.markdown("**Feature engineering** turns raw prices into signals a model can learn from. "
                "Every feature below only uses *past* information.")
    show = st.multiselect("Features to plot", sl.FEATURES, default=["rsi_14", "volatility_10d"])
    for f in show:
        ff = go.Figure(go.Scatter(x=data.index, y=data[f], line=dict(width=1)))
        ff.update_layout(height=220, title=f, margin=dict(t=35, b=10))
        st.plotly_chart(ff, width="stretch")
    st.subheader("Feature correlation")
    cm = data[sl.FEATURES + ["target"]].corr()
    fig_h = go.Figure(go.Heatmap(z=cm.values, x=cm.columns, y=cm.columns, zmin=-1, zmax=1,
                                 colorscale="RdBu", reversescale=True))
    fig_h.update_layout(height=520, margin=dict(t=10))
    st.plotly_chart(fig_h, width="stretch")
    st.caption("Look at the last row/column: every feature has near-zero correlation with the target.")

# ---------------------------------------------------------------- TAB 3: model
split_key = "time" if split_choice.startswith("Time") else "random"
res = sl.run_experiment(data, model_name, split_key, test_frac)
with tab3:
    if split_key == "random":
        st.error("⚠️ Random split is ON. Results are inflated by data leakage. See tab 4.")
    train, test = res["train"], res["test"]
    st.write(f"Training on **{len(train):,}** days "
             f"({train.index.min():%b %Y} → {train.index.max():%b %Y}), "
             f"testing on **{len(test):,}** days ({test.index.min():%b %Y} → {test.index.max():%b %Y}).")

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Model accuracy (test)", f"{res['accuracy'] * 100:.1f}%")
    m2.metric("Baseline: always guess one side", f"{res['baseline_accuracy'] * 100:.1f}%",
              delta=f"{(res['accuracy'] - res['baseline_accuracy']) * 100:+.1f} pts vs baseline")
    m3.metric("Precision", f"{res['precision'] * 100:.1f}%")
    m4.metric("Recall", f"{res['recall'] * 100:.1f}%")
    st.caption(f"Train accuracy was {res['train_accuracy'] * 100:.1f}%. A big gap between train and "
               "test accuracy is the signature of overfitting.")

    left, right = st.columns(2)
    with left:
        st.subheader("Confusion matrix")
        cmx = res["confusion"]
        cfig = go.Figure(go.Heatmap(
            z=cmx, x=["Pred: down", "Pred: up"], y=["Actual: down", "Actual: up"],
            text=cmx, texttemplate="%{text}", colorscale="Blues", showscale=False))
        cfig.update_yaxes(autorange="reversed")
        cfig.update_layout(height=320, margin=dict(t=10))
        st.plotly_chart(cfig, width="stretch")
    with right:
        st.subheader("What did the model look at?")
        imp = sl.feature_importance(res["model"]).sort_values()
        ifig = go.Figure(go.Bar(x=imp.values, y=imp.index, orientation="h"))
        ifig.update_layout(height=320, margin=dict(t=10))
        st.plotly_chart(ifig, width="stretch")

    st.subheader("Toy trading backtest")
    bt = sl.backtest(test, res["pred"], cost=cost_bps / 10_000)
    bfig = go.Figure()
    bfig.add_trace(go.Scatter(x=bt.index, y=bt["buy_hold"], name="Buy & hold"))
    bfig.add_trace(go.Scatter(x=bt.index, y=bt["model_strategy"], name="Follow the model"))
    bfig.update_layout(height=340, yaxis_title="Growth of 1 unit", margin=dict(t=10),
                       legend=dict(orientation="h"))
    st.plotly_chart(bfig, width="stretch")
    if split_key == "time":
        st.caption("Try raising the trading cost: frequent trading eats the (tiny) edge. "
                   "Also remember this is one stock over one period, so luck matters.")

# ---------------------------------------------------------------- TAB 4: leakage
with tab4:
    st.subheader("Same model, same data, two ways of splitting")
    st.markdown("Shuffling rows before splitting puts *neighbouring days* in both train and test. "
                "The model effectively gets to peek at the future.")
    rows = []
    for mn in sl.MODEL_NAMES:
        for sk, label in [("time", "Time-based (correct)"), ("random", "Random shuffle (leaky)")]:
            r = sl.run_experiment(data, mn, sk, test_frac)
            rows.append({"Model": mn, "Split": label, "Test accuracy": r["accuracy"],
                         "Baseline": r["baseline_accuracy"]})
    cmp_df = pd.DataFrame(rows)
    figc = go.Figure()
    for label, color in [("Time-based (correct)", "#2a9d8f"), ("Random shuffle (leaky)", "#e76f51")]:
        sub = cmp_df[cmp_df["Split"] == label]
        figc.add_trace(go.Bar(x=sub["Model"], y=sub["Test accuracy"] * 100, name=label,
                              marker_color=color, text=(sub["Test accuracy"] * 100).round(1),
                              textposition="outside"))
    figc.add_hline(y=50, line_dash="dot", annotation_text="coin flip")
    figc.update_layout(barmode="group", yaxis_title="Test accuracy (%)", yaxis_range=[40, 75],
                       height=380, margin=dict(t=10))
    st.plotly_chart(figc, width="stretch")
    st.markdown("""
**Takeaways**
- Accuracy that looks too good usually *is*. Check for leakage first.
- For time series, always **train on the past, test on the future**.
- Always compare against a **baseline**. Without one, 52% means nothing.
- Stock direction is close to a coin flip because the signal is weak and markets adapt. ML shines where
  the signal is stable: fraud, recommendations, demand forecasting, parking occupancy.
""")
