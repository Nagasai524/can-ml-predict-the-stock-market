"""Generates stock_ml_demo.ipynb at the repo root. Run from the repo root: python tools/build_notebook.py

The notebook is written to be read on its own (students will open it after the talk), so
every step says WHAT we do, WHY we do it, and HOW to read the output.
"""
from pathlib import Path

import nbformat as nbf

nb = nbf.v4.new_notebook()
cells = []
md = lambda s: cells.append(nbf.v4.new_markdown_cell(s.strip()))
code = lambda s: cells.append(nbf.v4.new_code_cell(s.strip()))

# =============================================================================
# TITLE + HOW TO USE
# =============================================================================
md("""
# Can Machine Learning Predict the Stock Market?
### A hands-on tour of the data science lifecycle

This notebook is a complete, small data science project. You will go from a raw price file to a
trained model, and then learn to **judge that model honestly**. The stock market is just the
playground: the real subject is the *workflow* you can reuse on any dataset.

> ⚠️ Educational demo only. Nothing here is financial advice.

---

### How to use this notebook
- Run the cells **top to bottom** (`Run → Run All Cells`, or `Shift + Enter` one cell at a time).
- Every step follows the same pattern, so you always know where you are:
  - 💡 **Why** — the reason this step exists
  - 🔍 **How to read it** — what to look for in the output
  - ✏️ **Your turn** — a small experiment for you to try
- Don't just run it. After each output, **say out loud what you expected and what you got.**

### The roadmap

| # | Stage | The question we answer |
|---|---|---|
| 0 | The hook | Why would anyone want this? |
| 1 | Frame the problem | What exactly are we predicting? |
| 2 | Collect data | What do we have to work with? |
| 3 | Clean + explore (EDA) | Is the data sane? Is there any signal? |
| 4 | Engineer features | How do we turn prices into model inputs? |
| 5 | Split the data | How do we test fairly? |
| 6 | **Baseline** | What score does a lazy guess get? (the bar to beat) |
| 7 | Train models | How does a model learn? |
| 8 | Evaluate | Is it actually any good? |
| 9 | Overfitting | Why can a model look great and be useless? |
| 10 | Data leakage | How do scores get inflated by mistake? |
| 11 | Is it luck? | Does the result hold across several stocks? |
| 12 | Takeaways | What should you remember? |
""")

code("""
import warnings; warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import stock_lib as sl          # our helper module (stock_lib.py) shared with the Streamlit app

plt.rcParams.update({"figure.figsize": (11, 4), "axes.grid": True, "grid.alpha": 0.3})

# Pick a market and a stock. Change these two names to explore others, then Run All again.
#   India (NSE): "NIFTY 50 index", "Reliance", "TCS", "Infosys", "HDFC Bank", "ITC"
#   USA        : "S&P 500 index", "Apple", "Microsoft", "Nvidia", "Tesla"
MARKET, NAME = "India (NSE)", "Reliance"
TICKER = sl.UNIVERSES[MARKET][NAME]
CUR = "₹" if MARKET.startswith("India") else "$"
print(f"Analysing {NAME} ({TICKER}) in the {MARKET} market")
""")

md("""
**What is `stock_lib`?** To keep this notebook readable, the repetitive code (downloading data,
building features, training, scoring) lives in `stock_lib.py`. We call it here and show the
important results. The Streamlit dashboard uses the *same* file, so the numbers match everywhere.
Open `stock_lib.py` any time you want to see exactly what a function does.
""")

# =============================================================================
# 0. HOOK
# =============================================================================
md("""
## 0. The hook: what if you had a crystal ball?

Let's start with a thought experiment. Suppose you invested a sum of money in the **market index** on the
first day of our data and simply **held it**. Now suppose you had a *crystal ball* that told you,
each morning, whether the price would rise that day, and you only held the stock on "up" days.

💡 **Why start here?** It shows what a perfect prediction would be worth, and so why people are
tempted to try. It also sets up the question the rest of the notebook answers.
""")
code("""
# For the hook we use the market INDEX (the whole market), the same example as in the slides.
INDEX_NAME, INDEX_TICKER = list(sl.UNIVERSES[MARKET].items())[0]
close = sl.load_prices(INDEX_TICKER, start="2015-01-01")["Close"]
daily = close.pct_change().dropna()

buy_and_hold = (1 + daily).cumprod().iloc[-1]                 # just hold on every day
crystal_ball = (1 + daily.clip(lower=0)).cumprod().iloc[-1]   # hold only on days that go UP
years = (close.index[-1] - close.index[0]).days / 365.25

print(f"{INDEX_NAME}, {close.index[0]:%d %b %Y} to {close.index[-1]:%d %b %Y}  ({years:.1f} years)")
if CUR == "₹":
    print(f"Buy and hold : ₹1 lakh -> ₹{buy_and_hold:.2f} lakh")
    print(f"Crystal ball : ₹1 lakh -> ₹{crystal_ball / 100:,.0f} crore")
else:
    print(f"Buy and hold : $1,000 -> ${buy_and_hold * 1000:,.0f}")
    print(f"Crystal ball : $1,000 -> ${crystal_ball * 1000:,.0f}")
print(f"The crystal ball is {crystal_ball / buy_and_hold:,.0f}x better than just holding.")
""")
md("""
🔍 **How to read it.** The crystal ball number is absurdly large, because compounding every single
up day (and dodging every down day) is something no human or model can do, and we charged **no trading
costs**. It is a *ceiling*, not a target.

The honest question for the rest of the notebook: **can a machine learning model get anywhere
near that, or even beat simple buy-and-hold?** Let's find out the careful way.
""")

# =============================================================================
# 1. FRAMING
# =============================================================================
md("""
## 1. Problem framing

A vague goal like "use ML on stocks" is not a project. Every data science project starts by turning
the goal into a **precise, answerable question**:

> *Given what we know at the close today, will tomorrow's close be higher than today's?*

Notice what we did:

| Choice | Our decision | Why |
|---|---|---|
| **Type of problem** | **Classification** (output is a category: up / down) | We predict a label, not a number. Predicting the exact price would be *regression*. |
| **Type of learning** | **Supervised** | We have thousands of past days where the right answer ("did it go up?") is already known. |
| **Prediction horizon** | 1 day ahead | Simple, and gives us lots of training examples. |
| **Success metric** | Accuracy **compared with a baseline** | 55% accuracy sounds good until you learn a lazy guess also gets 55%. |

**Vocabulary you'll see all notebook long**
- **Feature** (`X`): an input the model looks at, e.g. "how much did the price move in the last 5 days".
- **Target / label** (`y`): the answer we want the model to predict, here `1` = up, `0` = down.
- **Training**: letting the model study examples where it can see both `X` and `y`.
- **Testing**: checking the model on examples it has *never seen*, to find out if it really learned something.
""")

# =============================================================================
# 2. DATA COLLECTION
# =============================================================================
md("""
## 2. Data collection

💡 **Why:** a model is only as good as its data. Before anything else, we need to know exactly what we have.

We use **daily price data** from Yahoo Finance (via the `yfinance` library). To make sure the demo works
without internet, the data is **cached in the `data/` folder** as CSV files, and `load_prices` checks the
cache first.
""")
code("""
raw = sl.load_prices(TICKER, start="2015-01-01")
print("Data source:", raw.attrs.get("source"), "(cache = loaded from the data/ folder)")
print("Shape (rows, columns):", raw.shape)
raw.head()
""")
md("""
🔍 **How to read it.** Each row is **one trading day**. The columns are the standard "OHLCV" set:

| Column | Meaning |
|---|---|
| `Open` | Price at the start of the day |
| `High` / `Low` | Highest / lowest price during the day |
| `Close` | Price at the end of the day (the number we care most about) |
| `Volume` | How many shares were traded |

Weekends and market holidays are missing, which is normal: the market is closed.
""")
code("raw.tail()   # the most recent days: always check both ends of a dataset")

# =============================================================================
# 3. CLEANING + EDA
# =============================================================================
md("""
## 3. Data cleaning and exploration (EDA)

💡 **Why:** "Garbage in, garbage out." Before modelling, we **look at the data** to check it is sane
and to build intuition about what a model could possibly learn.

**EDA** = *Exploratory Data Analysis*. We check three things: data types, missing values, and basic statistics.
""")
code("""
print("Column types:\\n", raw.dtypes, "\\n")
print("Missing values per column:\\n", raw.isna().sum(), "\\n")
print(f"Duplicate dates: {raw.index.duplicated().sum()}")
raw.describe().round(2)
""")
md("""
🔍 **How to read it.**
- **Types:** prices should be numbers (`float64`), not text. The row labels (index) are dates.
- **Missing values:** we want zeros. If you saw gaps, you'd have to decide whether to drop or fill them.
- **`describe()`** gives count, mean, spread (`std`), min and max. Look for anything impossible, such as
  a negative price or a volume of zero on every day.
""")
code("""
fig, ax = plt.subplots(2, 1, sharex=True, gridspec_kw={"height_ratios": [3, 1]})
raw["Close"].plot(ax=ax[0], title=f"{NAME}: closing price", lw=1.2)
raw["Close"].rolling(50).mean().plot(ax=ax[0], label="50-day moving average", lw=1)
ax[0].legend()
raw["Volume"].plot(ax=ax[1], color="grey", lw=0.6, title="Volume (shares traded per day)")
plt.tight_layout(); plt.show()
""")
md("""
🔍 **How to read it.** The orange line is a **50-day moving average**: the average of the last 50 closes,
which smooths out daily noise and shows the trend. Notice the price mostly drifts upward over the years,
with sharp drops (the 2020 market crash is easy to spot).

**Prices vs returns.** Because prices trend upward, a model fed raw prices could "learn" only that *later = bigger*,
which says nothing about tomorrow. So we work with **daily returns** (the % change from one day to the next).
Returns hover around zero and look similar across years, which is much better behaved for ML.

**Formulas used in the next cell** (P = closing price, *t* = today, *n* = number of days):

- **Daily return:** $r_t = \\dfrac{P_t}{P_{t-1}} - 1$  → the % change in price since yesterday.
- **Average daily return:** $\\bar{r} = \\dfrac{1}{n}\\sum_{t=1}^{n} r_t$  → the "typical" day.
- **Volatility (standard deviation):** $\\sigma = \\sqrt{\\dfrac{1}{n-1}\\sum_{t=1}^{n}\\left(r_t - \\bar{r}\\right)^2}$  → how far daily returns typically stray from the average. Bigger = jumpier stock.
- **Share of up days (class balance):** $\\dfrac{\\text{number of days with } r_t > 0}{n}$
""")
code("""
ret = raw["Close"].pct_change().dropna()      # (today / yesterday) - 1

fig, ax = plt.subplots(1, 2)
ret.plot(ax=ax[0], lw=0.5, title="Daily returns over time")
ret.hist(bins=80, ax=ax[1]); ax[1].set_title("Distribution of daily returns")
plt.tight_layout(); plt.show()

print(f"Average daily return : {ret.mean():.4%}")
print(f"Typical daily swing  : {ret.std():.4%}  (standard deviation, a.k.a. volatility)")
print(f"Share of up days     : {(ret > 0).mean():.1%}")
""")
md("""
🔍 **How to read it.**
- **Left:** returns bounce around zero. Calm stretches and wild stretches come in clusters (the 2020 spike).
- **Right:** a rough bell shape, but with **fat tails**: a few extreme days are far bigger than a normal
  bell curve would allow. Most days are boring; a few are dramatic.
- **Share of up days** is our **class balance**. If it is close to 50%, up and down are almost equally common.
  Remember this number, because it becomes our *baseline* later.

### A quick signal check: does yesterday predict today?

Before building any model, ask the simplest possible question: *does yesterday's return tell us anything about today's?*
If the answer were yes, there would be an easy pattern to exploit ("after a good day, expect another").

**How the chart is built.** Each dot is **one trading day**:
- the **x-axis** is the *previous* day's return,
- the **y-axis** is *that day's* return.

So a day that gained +1% right after a +2% day sits at the point (2, 1).

**What each possible shape would mean**

| Shape of the cloud | What it would mean | Correlation |
|---|---|---|
| Rising diagonal (bottom-left to top-right) | Good days follow good days: **momentum** | close to **+1** |
| Falling diagonal (top-left to bottom-right) | Good days follow bad days: **bounce-back** | close to **−1** |
| Shapeless blob | Yesterday tells you nothing about today | close to **0** |

**Correlation** is a single number from −1 to +1 that scores how well the dots fit a *straight line*.
The red line below is the best straight-line fit through the cloud: if it is **flat**, yesterday's return doesn't help.

**Formulas**

- **Correlation** (Pearson's $r$) between two series $x$ (yesterday's return) and $y$ (today's return):

$$ r = \\frac{\\sum_i (x_i - \\bar{x})(y_i - \\bar{y})}{\\sqrt{\\sum_i (x_i - \\bar{x})^2}\\;\\sqrt{\\sum_i (y_i - \\bar{y})^2}} $$

  It always lands between −1 and +1. In words: *when x is above its average, is y usually above its average too?*
- **Share of variation explained:** $r^2$. A correlation of 0.3 explains only $0.3^2 = 9\\%$.
""")
code("""
x, y = ret.shift(1).dropna(), ret.iloc[1:]          # yesterday's return vs today's return
slope, intercept = np.polyfit(x, y, 1)             # best straight-line fit through the cloud

plt.figure(figsize=(6, 5))
plt.scatter(x, y, s=4, alpha=0.4)
xs = np.array([x.min(), x.max()])
plt.plot(xs, slope * xs + intercept, c="red", lw=2, label=f"best straight line (slope = {slope:.3f})")
plt.axhline(0, c="k", lw=0.5); plt.axvline(0, c="k", lw=0.5)
plt.xlabel("Yesterday's return"); plt.ylabel("Today's return")
plt.title(f"Correlation = {ret.corr(ret.shift(1)):.3f}")
plt.legend(); plt.show()

r = ret.corr(ret.shift(1))
print(f"Correlation = {r:.3f}.  Squared, that is {r**2:.2%}: yesterday's return explains about "
      f"{r**2:.2%} of the day-to-day variation in today's return.")
""")
md("""
🔍 **How to read it.**
- The dots form a **shapeless cloud centred on (0, 0)**: dense in the middle (most days are small) and thin at the edges (the fat tails again).
- The **red line is almost flat** and the correlation is near **0**. Yesterday's return explains only a tiny fraction of today's;
  the rest is unexplained.
- Squaring the correlation (`r²`) gives the **share of variation explained**. Even a correlation of 0.3 explains only 9%, so a value
  near zero here means "almost nothing".
""")

md("""
### From correlation (r) to "share explained" (r²)

You will see the phrase *"explains X% of the variation"* a lot, so let's make it concrete.

**The idea.** The thing we want to predict (today's return) varies from day to day. The best straight line through the cloud
splits that variation into two parts:

1. **Explained:** the part the line captures (when x is high, the line says y tends to be higher or lower, and it is usually right about the *tendency*).
2. **Unexplained:** the leftover scatter of dots above and below the line.

$$ r^2 = \\frac{\\text{variation explained by the line}}{\\text{total variation}} $$

So **r² = 0.09 means the line accounts for 9% of the variation, and 91% is left unexplained.**

**Why square r?** Correlation is built from standard deviations, but "variation" means *variance*, which is the standard deviation squared.
The share of variance explained is therefore $r \\times r$. Squaring also removes the sign: $r = +0.5$ and $r = -0.5$ both explain 25%.
The sign tells you the *direction* of the link; r² tells you how *much* it explains.

| Correlation r | r² | Share explained | Reading |
|---|---|---|---|
| 0.03 | 0.0009 | **0.09%** | roughly where our features are |
| 0.10 | 0.01 | 1% | weak |
| 0.30 | 0.09 | 9% | clear but modest |
| 0.50 | 0.25 | 25% | strong |
| 0.70 | 0.49 | **49%** | about what tomorrow's return (the answer) gives |
| 0.90 | 0.81 | 81% | very strong |
| 1.00 | 1.00 | 100% | perfect |

Let's check the claim on our real data. We compute the explained and total variation directly and compare with $r^2$:
""")
code("""
x, y = ret.shift(1).dropna(), ret.iloc[1:]          # yesterday's return (x) and today's return (y)
slope, intercept = np.polyfit(x, y, 1)
line = slope * x + intercept                        # what the straight line predicts for today

total_variation     = y.var()                       # how much today's return varies in total
explained_variation = line.var()                    # how much of that the line captures
r = np.corrcoef(x, y)[0, 1]

print(f"Total variation of today's return : {total_variation:.3e}")
print(f"Variation the line explains       : {explained_variation:.3e}")
print(f"Explained / total                 : {explained_variation / total_variation:.4%}")
print(f"r squared (r = {r:+.3f})            : {r ** 2:.4%}   <- the same number")
""")
md("""
🔍 **How to read it.** Both routes give the **same number**, so r² really is "explained variation ÷ total variation".
For our data it is a tiny fraction of a percent: yesterday's return accounts for almost none of today's ups and downs.

**See what different strengths look like.** The charts below use *artificial* data (not stock data), built to have a chosen correlation, so you
can build intuition for what r and r² mean:
""")
code("""
rng = np.random.default_rng(0)                      # fixed seed: same picture every time
fig, axes = plt.subplots(1, 4, figsize=(14, 3.4), sharey=True)
for ax, rho in zip(axes, [0.03, 0.3, 0.7, 0.95]):
    xs = rng.normal(size=400)
    ys = rho * xs + np.sqrt(1 - rho ** 2) * rng.normal(size=400)   # builds in a correlation of about rho
    ax.scatter(xs, ys, s=5, alpha=0.5)
    m, b = np.polyfit(xs, ys, 1)
    grid = np.array([-3, 3]); ax.plot(grid, m * grid + b, c="red", lw=2)
    r_hat = np.corrcoef(xs, ys)[0, 1]
    ax.set_title(f"r = {r_hat:.2f}\\nr² = {r_hat ** 2:.1%} explained")
    ax.set_xlim(-3.5, 3.5); ax.set_ylim(-4, 4)
plt.tight_layout(); plt.show()
""")
md("""
🔍 **How to read it.**
- **Left (r ≈ 0.03):** a shapeless cloud and a flat line. This is what our stock features look like.
- **r ≈ 0.3:** a faint upward tilt; the line explains only about 9%. Many people overestimate how strong "0.3" is.
- **r ≈ 0.7:** a clear, visible trend, yet it still explains only about half of the variation.
- **Right (r ≈ 0.95):** a tight band around the line: this is a strong signal.

**Take-aways**
1. **r exaggerates.** A correlation of 0.5 sounds like "halfway" but explains only 25%. To explain half the variation you need $r \\approx 0.71$.
2. **Our features are far below even the weak end**, so there is almost nothing for a model to learn from.
3. **"Explains" does not mean "causes".** r² says two things *move together*, not that one makes the other happen.
4. **r² only measures straight-line fit.** A real but curved pattern can have r² near zero.
""")

md("""
**The same question in plain English.** Let's split the days into "yesterday was up" and "yesterday was down",
and check how often today was up in each case:
""")
code("""
yesterday = ret.shift(1)
after_up   = ret[yesterday > 0]       # days that came right after an up day
after_down = ret[yesterday < 0]       # days that came right after a down day

print(f"After an UP day   : today was up {(after_up   > 0).mean():.1%} of the time  ({len(after_up)} days)")
print(f"After a DOWN day  : today was up {(after_down > 0).mean():.1%} of the time  ({len(after_down)} days)")
""")
md("""
🔍 **How to read it.** If yesterday's direction mattered, these two percentages would be clearly different
(say 58% vs 45%). They are almost identical. **Knowing yesterday's direction barely changes the odds of today's.**

**Two important limits of a correlation check**
1. **It only sees straight-line relationships.** A pattern that is curved, or that only appears when *several* things happen together, can show
   zero correlation and still exist. That is why we still train a flexible model (random forest) later: it can search for such patterns.
2. **Direction has no signal, but the *size* of moves does.** Let's check: do big days follow big days?
""")
code("""
# Use ABSOLUTE returns: we ignore the direction (up/down) and look only at the size of the move.
size_corr = ret.abs().corr(ret.abs().shift(1))
print(f"Correlation of yesterday's move SIZE with today's move SIZE: {size_corr:.3f}")
print(f"Correlation of yesterday's DIRECTION-aware return with today's: {ret.corr(ret.shift(1)):.3f}")
""")
md("""
🔍 **How to read it.** The correlation of move *sizes* is clearly higher than the correlation of *directions*.
Big days tend to follow big days (volatility clustering, which you saw on the left chart). So volatility is partly predictable,
but **which way the price will go is not**, and direction is exactly what our model has to predict.

> **Why would the easy pattern be missing?** If "up days tend to be followed by up days" were reliably true, traders would
> exploit it until it disappeared. Markets quickly erase simple, well-known patterns.

✏️ **Your turn:** change `NAME` at the top to a different stock and re-run. Is the cloud still shapeless? Is the "after up vs after down" gap still tiny?
""")

# =============================================================================
# 4. FEATURES
# =============================================================================
md("""
## 4. Feature engineering

💡 **Why:** a model can't "look at a chart" the way you do. It needs **numbers that describe the situation**.
Feature engineering means turning raw data into informative inputs. This is where domain knowledge helps most.

We build nine features. **Golden rule: every feature uses only information available at the close today.**

| Feature | What it measures | Reading it |
|---|---|---|
| `ret_1d`, `ret_2d`, `ret_5d`, `ret_10d` | Return over the last 1, 2, 5, 10 days | Recent **momentum** |
| `ma_ratio_5_20` | 5-day average ÷ 20-day average − 1 | Positive = short-term price above longer-term trend |
| `ma_ratio_10_50` | 10-day average ÷ 50-day average − 1 | Same idea over a longer window |
| `volatility_10d` | Standard deviation of the last 10 daily returns | How **jumpy** the stock has been lately |
| `rsi_14` | Relative Strength Index, scale 0–100 | Above ~70 = "overbought", below ~30 = "oversold" |
| `volume_change` | % change in volume vs yesterday | Unusual trading activity |

**The exact formulas** (P = closing price, V = volume, *t* = today):

| Feature | Formula |
|---|---|
| `ret_1d`, `ret_2d`, `ret_5d`, `ret_10d` | $\\text{ret}_N = \\dfrac{P_t}{P_{t-N}} - 1$ for $N = 1, 2, 5, 10$ |
| Moving average (helper) | $\\text{MA}_k = \\dfrac{1}{k}\\sum_{i=0}^{k-1} P_{t-i}$ (the average of the last $k$ closes) |
| `ma_ratio_5_20` | $\\dfrac{\\text{MA}_5}{\\text{MA}_{20}} - 1$ |
| `ma_ratio_10_50` | $\\dfrac{\\text{MA}_{10}}{\\text{MA}_{50}} - 1$ |
| `volatility_10d` | standard deviation of the last 10 daily returns, $\\text{std}(r_{t-9}, \\dots, r_t)$ |
| `rsi_14` | $\\text{RS} = \\dfrac{\\text{average gain over 14 days}}{\\text{average loss over 14 days}}$, then $\\text{RSI} = 100 - \\dfrac{100}{1 + \\text{RS}}$ |
| `volume_change` | $\\dfrac{V_t}{V_{t-1}} - 1$ |

**Why "− 1"?** Dividing two prices gives a ratio around 1 (1.05 = "5% higher", 0.95 = "5% lower").
Subtracting 1 re-centres it on **0**, so a positive value means "up", a negative value means "down", and 0 means "no change".

**The target:** $y_t = 1$ if $P_{t+1} > P_t$ (tomorrow's close is higher than today's), otherwise $y_t = 0$.
""")
code("""
data = sl.prepare_dataset(TICKER, start="2015-01-01")
print(f"{len(data)} usable rows (the first ~50 days are dropped: the 50-day average needs 50 days of history)")
data[sl.FEATURES + ["target"]].tail(8).round(4)
""")
md("""
🔍 **How to read it.** Every row is one day, described by nine numbers (the features), plus the answer
we are trying to learn (`target`). **This table is the whole dataset from the model's point of view.**
It never sees a chart or a company name, only these columns.

**Let's prove one feature is no magic.** Below we compute two features by hand for the latest day and
check they match the library's answer.
""")
code("""
last_day = data.index[-1]
i = raw.index.get_loc(last_day)
c = raw["Close"]

by_hand_ret_1d  = c.iloc[i] / c.iloc[i - 1] - 1                                  # today vs yesterday
by_hand_ma_5_20 = c.iloc[i-4:i+1].mean() / c.iloc[i-19:i+1].mean() - 1           # 5-day avg / 20-day avg - 1

print(f"{last_day:%d %b %Y}")
print(f"ret_1d       by hand = {by_hand_ret_1d:+.5f}   library = {data.loc[last_day, 'ret_1d']:+.5f}")
print(f"ma_ratio_5_20 by hand = {by_hand_ma_5_20:+.5f}   library = {data.loc[last_day, 'ma_ratio_5_20']:+.5f}")
""")
md("""
They match: a feature is just arithmetic on past prices.

**How the target is built, and why it is dangerous.** The label looks one row into the **future**
(`shift(-1)`). That is fine for a *label* (it's the answer), but it would be a disaster if it leaked into a *feature*.
We'll prove that in section 10.
""")
code("""
demo = pd.DataFrame({"Close": c})
demo["tomorrow_close"] = demo["Close"].shift(-1)       # look ONE row ahead
demo["tomorrow_return"] = demo["tomorrow_close"] / demo["Close"] - 1
demo["target"] = (demo["tomorrow_return"] > 0).astype(int)
demo.iloc[100:106].round(2)
""")
md("""
🔍 **How to read it.** Row by row: each day's `tomorrow_close` is simply the *next row's* `Close`.
If tomorrow's return is positive, the target is `1`. The very last row of the dataset has no "tomorrow",
so we drop it.

Now two more checks on the real dataset: the class balance, and how related each feature is to the target.
""")
code("""
print("How often does the stock go up the next day?")
print(data["target"].value_counts(normalize=True).rename({1: "up", 0: "down"}).round(3))

corr = data[sl.FEATURES + ["target"]].corr()["target"].drop("target").sort_values()
corr.plot.barh(title="Correlation of each feature with tomorrow's direction")
plt.axvline(0, c="k", lw=0.8); plt.show()
""")
md("""
🔍 **How to read it.**
- **Class balance:** roughly half up, half down, so the problem is balanced. "Always guess the more common side" is therefore a
  tough baseline to beat (see section 6, which is all about baselines).
- **The bar chart** repeats the correlation idea from section 3, but for **all nine features at once**. Each bar answers:
  *"If this feature is high today, is tomorrow more likely to be up (bar to the right) or down (bar to the left)?"*
  (The target is 0/1, so this is still a number between −1 and +1.)
- **Every bar is tiny.** As a rough guide: **above ±0.3** is a clear relationship, **±0.1 to 0.3** is weak but may be useful,
  and **below ±0.05** is essentially noise. Ours are all in that last group. The longest bar is only a few hundredths (about 0.03).

**For contrast, here is what a *real* signal looks like.** Below we also measure the correlation of *tomorrow's return itself* with
the target. We can never know it in advance, so it is not a usable feature. It is here only to show the scale you would expect when a
feature genuinely tells you the answer:
""")
code("""
strongest = corr.abs().idxmax()
answer_corr = data["next_ret"].corr(data["target"])
print(f"Strongest real feature : {strongest:15s} correlation = {corr[strongest]:+.3f}  "
      f"(r² = {corr[strongest]**2:.2%} of the variation explained)")
print(f"Tomorrow's return (the answer, NOT knowable in advance) : correlation = {answer_corr:+.3f}")
print(f"The answer is about {abs(answer_corr / corr[strongest]):.0f}x more strongly linked to the target than our best feature.")
""")
md("""
🔍 **How to read it.** Compare the two numbers. They are **correlations** (a score from −1 to +1), *not* percentages of accuracy or profit.

| Correlation | Rough reading |
|---|---|
| ±1.0 | perfect link |
| about ±0.7 | very strong (tomorrow's return, the answer itself) |
| about ±0.3 or more | a clear relationship |
| about ±0.1 | weak |
| about ±0.03 or less | essentially none (where all our features are) |
| 0 | no straight-line link |

A feature that truly carried the answer would have a correlation of **about 0.3 or more** (tomorrow's return has about **0.7**).
Ours are **at most about 0.03**, so they explain **well under 1%** of the variation in tomorrow's direction
(that is the r² printed above). The gap is huge, and it tells us the nine features hold
**almost no straight-line signal** about tomorrow's direction.

> **Does this mean the model is doomed?** Not strictly: correlation only measures *straight-line* links, and a random forest can
> look for more complex patterns. But it's a strong early warning, so we'll be strict about evaluation, and
> suspicious of any result that looks impressive. (In section 10 you'll see what happens when a feature really does contain the answer.)
""")

# =============================================================================
# 5. SPLIT
# =============================================================================
md("""
## 5. Train / test split (the right way)

💡 **Why:** the point of ML is to work on **new, unseen data**. If we grade a model on the same examples it
studied, it's like giving students the exam questions in advance: the score proves nothing.
So we hold back a portion of the data, the **test set**, which the model never sees during training.

For time series there is one extra rule: **train on the past, test on the future.** No shuffling,
because in real life you can never train on tomorrow.
""")
code("""
train, test = sl.time_split(data, test_frac=0.2)      # first 80% of dates = train, last 20% = test

print(f"Train: {train.index.min():%Y-%m-%d} to {train.index.max():%Y-%m-%d}  ({len(train)} days)")
print(f"Test : {test.index.min():%Y-%m-%d} to {test.index.max():%Y-%m-%d}  ({len(test)} days)")

plt.figure(figsize=(11, 3.2))
plt.plot(data.index, data["Close"], lw=1, c="k")
plt.axvspan(train.index.min(), train.index.max(), color="tab:blue", alpha=0.15, label="Train: the model studies this")
plt.axvspan(test.index.min(), test.index.max(), color="tab:orange", alpha=0.25, label="Test: the model is graded on this")
plt.legend(loc="upper left"); plt.title("A time-based split"); plt.show()
""")
md("""
🔍 **How to read it.** Blue is the past (the model learns from it), orange is the future (it is graded on it).
There is a clean wall between them.

✏️ **Your turn:** change `test_frac=0.2` to `0.3`. How do the dates change? More test data gives a more
trustworthy score but leaves less to learn from, a trade-off you'll see in every project.
""")

# =============================================================================
# 6. BASELINE
# =============================================================================
md("""
## 6. Baseline: the bar every model must clear

Before we train anything, we ask a question that is easy to forget: **what score would we get with no machine learning at all?**

💡 **Why this matters.** A score only means something *compared with something*. Imagine a student who gets 52 out of 100 on
a true/false exam. Is that good? It depends: if answering "True" to every question would have scored 55, then the student
actually did **worse than a lazy guess**. A model's accuracy is the same: **55% is impressive or worthless depending on the baseline.**

### What is a baseline?
A **baseline** is a deliberately simple, almost "dumb" prediction rule. It sets the **minimum bar** a model has to clear before
it can claim it learned anything. Good baselines are:

- **Simple and cheap:** no training, or a single trivial rule.
- **Fair:** scored with the *same metric on the same test set* as the real model.
- **Honest about information:** built only from what we would know **before** the test period (no peeking at the answers).

### Common baselines for our problem

| Baseline | The rule | Why it is a useful yardstick |
|---|---|---|
| **Majority class** (the one we use) | Always predict whichever direction was more common in the **training** data | The classic baseline for classification |
| Always UP / always DOWN | Predict the same thing every day | Shows how lopsided the test period was |
| Coin flip | Predict up or down at random | The "no information at all" case |
| Same as today | Predict that tomorrow moves the same way as today | A simple time-series rule (momentum) |
| *Buy and hold* | Never trade, just own the stock | The baseline for the **backtest** in section 8d |

**Formulas**

$$ \\text{Baseline accuracy} = \\frac{\\text{days the lazy rule gets right on the test set}}{\\text{number of test days}} $$

$$ \\text{Edge} = \\text{Model accuracy} - \\text{Baseline accuracy} \\qquad (\\text{a model must have } \\text{Edge} > 0 \\text{ to add value}) $$
""")

md("""
### Baselines on our data
Let's compute each baseline on the **test set** (the future days we will later grade our models on).
""")
code("""
test_y = test["target"]                                   # what actually happened on each test day
train_up_share = train["target"].mean()                   # share of up days in the TRAINING data
majority_label = int(train_up_share >= 0.5)               # 1 = "up" was more common in training
rng = np.random.default_rng(42)

baselines = {
    f"Majority class from training (always {'UP' if majority_label else 'DOWN'})": (test_y == majority_label).mean(),
    "Always predict UP":                    (test_y == 1).mean(),
    "Always predict DOWN":                  (test_y == 0).mean(),
    "Coin flip (random guess, one try)":    (rng.integers(0, 2, len(test_y)) == test_y).mean(),
    "Same as today (up if today rose)":     ((test["ret_1d"] > 0).astype(int) == test_y).mean(),
}
base_df = pd.Series(baselines, name="Accuracy").sort_values()
official_baseline = baselines[list(baselines)[0]]          # the first entry: majority class from training

ax = (base_df * 100).plot.barh(title="Baseline accuracies on the test set (no machine learning)")
ax.axvline(50, ls=":", c="k"); ax.set_xlabel("Accuracy (%)"); ax.set_xlim(40, 60)
plt.tight_layout(); plt.show()

print(f"Share of UP days in training : {train_up_share:.1%}  -> the training majority is '{'UP' if majority_label else 'DOWN'}'")
print(f"Share of UP days in test     : {test_y.mean():.1%}")
print(f"Our official baseline (majority class from training): {official_baseline:.1%}")
""")
md("""
🔍 **How to read it.**
- Every lazy rule lands **close to 50%**. That is the starting line: with no skill at all, you already get roughly half right.
- **Why "majority class" is built from the *training* data and scored on the *test* data.** In real life you can't know in advance
  which direction will dominate the future, so the rule has to be chosen from the past. The two shares printed above can differ a little,
  which is exactly why the baseline is **not always exactly 50%**.
- Notice that "always UP" and "always DOWN" add up to 100%. One of them is always above 50%, but *which one* only becomes clear in hindsight.
- Our baseline is the first row labelled "majority class". It is the number used as `baseline_accuracy` in the evaluation table later.

### Why accuracy alone can fool you: the imbalance trap
In our problem up and down days are roughly balanced, so the baseline sits near 50%. In many real problems the classes are
**very lopsided**, and then a high accuracy can be completely empty. A classic example is fraud detection:
""")
code("""
n_transactions, n_fraud = 1000, 10                        # 1% of transactions are fraud
actual = np.array([1] * n_fraud + [0] * (n_transactions - n_fraud))
never_flags_fraud = np.zeros(n_transactions, dtype=int)  # a "model" that predicts NOT FRAUD every time

accuracy = (never_flags_fraud == actual).mean()
caught   = ((never_flags_fraud == 1) & (actual == 1)).sum() / n_fraud   # recall for the fraud class

print(f"Accuracy of the do-nothing model : {accuracy:.1%}")
print(f"Fraud cases it actually catches   : {caught:.0%}")
""")
md("""
🔍 **How to read it.** The model that **never flags anything** scores **99% accuracy** and catches **0% of the fraud**. It looks excellent
and is useless. The baseline for this problem *is* 99%, so a model needs to clearly beat 99% (and catch real fraud) to be worth anything.
That is why we **always** report accuracy next to the baseline, and often add precision and recall (section 8b).

### How far above the baseline counts as "real"? The luck band
There is one more subtlety. Our test set is **finite** (a few hundred days), so even a pure coin-flipper will not score *exactly* 50%:
some lucky or unlucky streaks will push it a few points above or below. So an edge of +1 or +2 points could easily be **luck**.

The **margin of error** for an accuracy measured on $n$ test days, when the true skill is a coin flip ($p = 0.5$), is roughly:

$$ \\text{margin of error} \\approx 1.96 \\times \\sqrt{\\frac{p\\,(1-p)}{n}} \\;=\\; 1.96 \\times \\sqrt{\\frac{0.25}{n}} $$

Rather than just trusting the formula, let's **simulate it**: run 10,000 random coin-flip "models" on our test set and look at the spread of scores they get.
""")
code("""
n_sims = 10_000
guesses = rng.integers(0, 2, size=(n_sims, len(test_y)))      # 10,000 different random "models"
sim_acc = (guesses == test_y.to_numpy()).mean(axis=1)         # accuracy of each one on the same test days

low, high = np.percentile(sim_acc, [2.5, 97.5])
formula_margin = 1.96 * np.sqrt(0.25 / len(test_y))

plt.figure(figsize=(9, 3.5))
plt.hist(sim_acc * 100, bins=50, color="tab:blue", alpha=0.7)
plt.axvline(low * 100, c="red", ls="--"); plt.axvline(high * 100, c="red", ls="--", label="95% of pure-luck scores fall between the red lines")
plt.axvline(official_baseline * 100, c="k", label="our baseline")
plt.title(f"Scores of 10,000 coin-flip 'models' on our {len(test_y)} test days")
plt.xlabel("Accuracy (%)"); plt.legend(); plt.show()

print(f"Pure luck lands between {low:.1%} and {high:.1%} about 95% of the time.")
print(f"Formula check: 50% +/- {formula_margin:.1%}  ->  {0.5 - formula_margin:.1%} to {0.5 + formula_margin:.1%}")
""")
md("""
🔍 **How to read it.** A model with **zero skill** will routinely score anywhere inside the red lines purely by luck. So:

- If a model's accuracy is **inside the band**, we **cannot tell it apart from luck**, even if it is a point or two "above baseline".
- To be convincing, a model needs to land **clearly outside** the band, and keep doing so on other stocks and other time periods (section 11).
- More test days make the band **narrower** (the $\\sqrt{n}$ in the formula), so longer tests give more trustworthy verdicts.

> **Baseline checklist:** (1) pick a simple rule; (2) build it from training data only; (3) score it on the same test set;
> (4) require the model to beat it *by more than luck can explain*.

We'll use all of this in section 8, when we compare our two models with these baselines.

✏️ **Your turn:** change `test_frac` in section 5 to `0.4` and re-run. Does the luck band get narrower? Why?
""")

# =============================================================================
# 7. TRAINING
# =============================================================================
md("""
## 7. Training models

💡 **Why two models?** Starting with a **simple model** and a **more flexible one** is standard practice.
If the flexible one doesn't clearly beat the simple one, the extra complexity isn't paying off.

- **Logistic regression** — simple and fast. It gives each feature a weight, adds them up,
  and squashes the total into a probability between 0 and 1 (above 0.5 → predict "up").
  Its weights are easy to read.
- **Random forest** — 200 decision trees, each asking a series of yes/no questions
  ("is RSI above 60? is volatility below 1%?"), then **voting**. It can capture curved, interacting patterns,
  but also **memorise noise** if you let it grow too deep. We limit it with `max_depth=6` and
  `min_samples_leaf=20`, which act like brakes.

**What "training" means:** `model.fit(X_train, y_train)` — the model adjusts its internal numbers
(weights or tree questions) to match the training answers as well as it can.
""")
code("""
results = {}
for name in sl.MODEL_NAMES:
    model = sl.build_model(name)
    results[name] = sl.evaluate(model, train, test)   # fits on train, predicts on test, computes metrics
print("Both models trained.")

# Peek inside the simple model: which features does logistic regression weight most?
lr = results["Logistic Regression"]["model"]
weights = pd.Series(lr[-1].coef_[0], index=sl.FEATURES).sort_values()
weights.plot.barh(title="Logistic regression weights (features were standardised first)")
plt.axvline(0, c="k", lw=0.8); plt.show()
""")
md("""
🔍 **How to read it.** Positive weight = "when this feature is high, lean towards *up*"; negative = lean
towards *down*. Notice the weights are all **small**: the model found no strong pattern to lean on.
(We standardise features first with `StandardScaler` so that big-number features like volume don't drown out small ones.)
""")

# =============================================================================
# 8. EVALUATION
# =============================================================================
md("""
## 8. Evaluation: is it actually any good?

This is the most important section. Training is easy; **honest evaluation** is the skill.

### 8a. Accuracy and the edge over the baseline
**Accuracy** = the share of days the model got right. On its own it is meaningless: it only means something next to the
**baseline** from section 6 (the score of a lazy guess). The model's **edge** is the gap between the two.

**Formulas**

$$ \\text{Accuracy} = \\frac{\\text{number of correct predictions}}{\\text{total number of predictions}} $$

$$ \\text{Edge} = \\text{Test accuracy} - \\text{Baseline} \\quad (\\text{in percentage points}) $$

*Example:* 579 test days and 284 correct calls → accuracy = 284 / 579 = 49.1%. If the baseline is 49.9%, the edge is about −1 point:
**no better than the lazy guess**. And remember the "luck band" from section 6: differences of a point or two can't be told apart from chance.
""")
code("""
summary = pd.DataFrame({
    name: {
        "Train accuracy": r["train_accuracy"],
        "Test accuracy": r["accuracy"],
        "Baseline (always guess majority)": r["baseline_accuracy"],
        "Precision": r["precision"],
        "Recall": r["recall"],
    } for name, r in results.items()
}).T
display(summary.style.format("{:.1%}"))

for name, r in results.items():
    edge = (r["accuracy"] - r["baseline_accuracy"]) * 100
    verdict = "beats" if edge > 0 else "does NOT beat"
    print(f"{name:20s} test accuracy {r['accuracy']:.1%}  ->  {verdict} the lazy baseline ({edge:+.1f} points)")
""")
md("""
🔍 **How to read it.** Compare three numbers per model:
1. **Test accuracy** — the score that matters (unseen future data).
2. **Baseline** — what a lazy guess scores. The gap between 1 and 2 is the model's **edge**.
3. **Train accuracy** — if this is much higher than test accuracy, the model is **overfitting** (more in section 9).

An edge near zero (or negative) means the model hasn't found a real pattern.
""")

md("""
### 8b. The confusion matrix: *where* does the model go wrong?
Accuracy hides the details. Two models can both score 49% and make very different *kinds* of mistakes. The **confusion matrix** counts every kind.

#### Start with a doctor and a pregnancy test
Think of a doctor giving a pregnancy test. For this test, **"positive" means "pregnant"**. There are four things that can happen:

| Who walks in | The doctor says | The truth | Name | Verdict |
|---|---|---|---|---|
| A woman who **is** pregnant | "You're pregnant" | pregnant | **True positive (TP)** | ✅ correct |
| A man | "You're not pregnant" | not pregnant | **True negative (TN)** | ✅ correct |
| A man | "Congratulations, you're pregnant!" | not pregnant | **False positive (FP)**: a *false alarm* | ❌ absurd, but harmless to health |
| A woman who is **clearly pregnant** | "You're not pregnant" | pregnant | **False negative (FN)**: a *miss* | ❌ far more serious: she gets no care |

> **Memory trick.** The word **positive/negative** is what the *test says*. The word **true/false** is whether the test was *right*.
> So "false positive" = *the test said yes, and it was wrong*. "False negative" = *the test said no, and it was wrong*.
> (Statisticians also call a false positive a **Type I error** and a false negative a **Type II error**.)

The picture below shows the same four outcomes laid out as a confusion matrix:
""")
code("""
from matplotlib.patches import Rectangle

fig, ax = plt.subplots(figsize=(9, 4.8))
GREEN, RED = "#c8e6c9", "#ffcdd2"
doctor = [   # (column, row_from_bottom, colour, title, who, what the doctor says)
    (0, 1, GREEN, "TRUE NEGATIVE",  "A man",                     "\\"You are not pregnant\\""),
    (1, 1, RED,   "FALSE POSITIVE (false alarm)", "A man",       "\\"Congratulations, you are pregnant!\\""),
    (0, 0, RED,   "FALSE NEGATIVE (a miss)", "A clearly pregnant woman", "\\"You are not pregnant\\""),
    (1, 0, GREEN, "TRUE POSITIVE",  "A pregnant woman",          "\\"You are pregnant\\""),
]
for col, row, colour, title, who, says in doctor:
    ax.add_patch(Rectangle((col, row), 1, 1, color=colour, ec="white", lw=3))
    ax.text(col + .5, row + .70, title, ha="center", va="center", fontsize=11, fontweight="bold")
    ax.text(col + .5, row + .45, who, ha="center", va="center", fontsize=10)
    ax.text(col + .5, row + .25, "told  " + says, ha="center", va="center", fontsize=9, style="italic")
ax.set_xlim(0, 2); ax.set_ylim(0, 2)
ax.set_xticks([.5, 1.5]); ax.set_xticklabels(["Doctor says: NOT pregnant\\n(negative)", "Doctor says: PREGNANT\\n(positive)"])
ax.set_yticks([.5, 1.5]); ax.set_yticklabels(["Actually\\nPREGNANT", "Actually\\nNOT pregnant"])
ax.xaxis.tick_top(); ax.grid(False)
for side in ax.spines.values(): side.set_visible(False)
ax.set_title("The four outcomes of a test (green = right, red = wrong)", pad=34)
plt.tight_layout(); plt.show()
""")
md("""
Now swap the doctor for our model. **"Positive" now means "the model predicts UP".**

|  | Model says DOWN | Model says UP |
|---|---|---|
| **Actually down** | ✅ True negative (TN) | ❌ **False positive (FP)**: said UP, the stock fell (a false alarm) |
| **Actually up** | ❌ **False negative (FN)**: said DOWN, the stock rose (a missed rally) | ✅ True positive (TP) |

#### Which mistake hurts more? It depends on the problem
The two errors are rarely equally costly, which is why we look at them separately instead of just counting "wrong".

| Problem | False positive (false alarm) | False negative (miss) | Usually worse |
|---|---|---|---|
| Pregnancy / disease test | Healthy person told they are ill: stress, extra tests | Sick person told they're fine: no treatment | **False negative** |
| Spam filter | Real email sent to spam: you miss something important | Spam reaches your inbox: mild annoyance | **False positive** |
| Fraud detection | A genuine purchase blocked: annoyed customer | Fraud goes through: money lost | **False negative** |
| Our stock model | Model says UP, we buy, price falls: **a real loss** | Model says DOWN, we stay out, price rises: **a missed gain** | Depends on risk appetite |

#### Two scores that are each "about one kind of mistake"
- **Precision** = TP ÷ (TP + FP): *when the doctor says "pregnant", how often is that right?* (Penalises false alarms.)
- **Recall** (also called *sensitivity*) = TP ÷ (TP + FN): *of all the women who really are pregnant, how many did the test catch?* (Penalises misses.)

**Formulas** (TP, TN, FP, FN = the four cells of the table above):

$$ \\text{Accuracy} = \\frac{TP + TN}{TP + TN + FP + FN} \\qquad
\\text{Precision} = \\frac{TP}{TP + FP} \\qquad
\\text{Recall} = \\frac{TP}{TP + FN} $$

$$ \\text{False alarm rate} = \\frac{FP}{FP + TN} \\quad (\\text{of all the real "down" days, how many did we wrongly call "up"?}) \\qquad
\\text{Miss rate} = \\frac{FN}{FN + TP} = 1 - \\text{Recall} $$

**A useful benchmark for precision.** A model that says "up" at random is right about as often as the stock actually goes up
(roughly 50–52%). So a precision near that level means **no skill**, however many "up" calls the model makes.
""")
code("""
def plot_confusion(ax, cm, title):
    # Draw a 2x2 confusion matrix with colours, counts, the TN/FP/FN/TP labels and a plain-English note.
    total = cm.sum()
    cells = [[("TN", "correct: called DOWN", True),  ("FP", "false alarm: said UP, it fell", False)],
             [("FN", "missed rally: said DOWN, it rose", False), ("TP", "correct: called UP", True)]]
    for i in range(2):              # i = 0: actually down (top row), i = 1: actually up (bottom row)
        for j in range(2):          # j = 0: model said down, j = 1: model said up
            tag, note, good = cells[i][j]
            y = 1 - i
            ax.add_patch(Rectangle((j, y), 1, 1, color=GREEN if good else RED, ec="white", lw=3))
            ax.text(j + .5, y + .66, f"{cm[i][j]}", ha="center", va="center", fontsize=24, fontweight="bold")
            ax.text(j + .5, y + .40, f"{tag}  ({cm[i][j] / total:.0%} of days)", ha="center", va="center", fontsize=10)
            ax.text(j + .5, y + .20, note, ha="center", va="center", fontsize=8, color="#444")
    ax.set_xlim(0, 2); ax.set_ylim(0, 2)
    ax.set_xticks([.5, 1.5]); ax.set_xticklabels(["Model says DOWN", "Model says UP"])
    ax.set_yticks([.5, 1.5]); ax.set_yticklabels(["Actually\\nUP", "Actually\\nDOWN"])
    ax.xaxis.tick_top(); ax.grid(False)
    for side in ax.spines.values(): side.set_visible(False)
    ax.set_title(title, pad=30)

fig, axes = plt.subplots(1, 2, figsize=(12, 4.6))
for ax, (name, r) in zip(axes, results.items()):
    plot_confusion(ax, r["confusion"], f"{name}  (accuracy {r['accuracy']:.1%})")
plt.tight_layout(); plt.show()
""")
code("""
tn, fp, fn, tp = results["Random Forest"]["confusion"].ravel()
total = tn + fp + fn + tp
print(f"Random forest, in plain words (test set of {total} days):")
print(f"  Correctly called a DOWN day : {tn}")
print(f"  Correctly called an UP day  : {tp}")
print(f"  Said UP, but it fell        : {fp}   <- false alarms")
print(f"  Said DOWN, but it rose      : {fn}   <- missed rallies")

print()
print(f"False alarm rate : {fp / (fp + tn):.1%}   (of the {fp + tn} days that really fell, we wrongly called {fp} 'up')")
print(f"Miss rate        : {fn / (fn + tp):.1%}   (of the {fn + tp} days that really rose, we wrongly called {fn} 'down')")
print(f"Model said UP on {(tp + fp) / total:.1%} of days, but the stock really rose on {(tp + fn) / total:.1%} of days")

# The formulas by hand, checked against scikit-learn's answers
rf_res = results["Random Forest"]
print()
print(f"By hand : accuracy {(tp + tn) / total:.1%} | precision {tp / (tp + fp):.1%} | recall {tp / (tp + fn):.1%}")
print(f"sklearn : accuracy {rf_res['accuracy']:.1%} | precision {rf_res['precision']:.1%} | recall {rf_res['recall']:.1%}")
""")
md("""
🔍 **How to read it.**
- The two **green** cells (top-left, bottom-right) are the correct calls; the two **red** cells are the mistakes. A model with real skill has **big numbers on the green diagonal**.
- Read the matrix **row by row**: the top row is "what happened on the days that really fell", the bottom row is "what happened on the days that really rose".
- **Check for lopsided behaviour.** Compare *"Model said UP on x% of days"* with *"the stock really rose on y% of days"*.
  If the model says "up" **far more often** than the stock actually rises, it is leaning on the majority class. That inflates **recall** (it
  catches most up days simply because it calls almost every day "up") while **precision** stays near the share of up days.
  A high recall alone can therefore be *cheap*: always saying "up" gives 100% recall and is no skill at all.
- Remember the doctor: a test that tells **everyone** "you're pregnant" never misses a pregnancy (recall 100%) but is useless, because of all its false alarms.
""")

md("""
#### Turning the dial: the false-alarm vs miss trade-off
Most models don't just say "up" or "down". They produce a **confidence score** (here, a probability that tomorrow is up), and we pick a **threshold**:
*"say UP only if the confidence is at least this high."* The default is 0.5, but it is just a choice.

This is exactly like the sensitivity of a pregnancy test:
- A **very sensitive** test (low threshold) says "pregnant" easily: it **rarely misses** (few FN) but **raises more false alarms** (many FP).
- A **very strict** test (high threshold) says "pregnant" only when sure: **fewer false alarms** (few FP) but **more misses** (many FN).

Moving the dial **trades one mistake for the other**; it cannot remove both. Let's see it on our random forest:
""")
code("""
rf = results["Random Forest"]["model"]
p_up = rf.predict_proba(test[sl.FEATURES])[:, 1]           # the model's confidence that tomorrow is UP
y_true = test["target"].to_numpy()

cuts = sorted(set(np.round(np.quantile(p_up, [0.05, 0.2, 0.35, 0.5, 0.65, 0.8, 0.95]), 3)) | {0.5})
rows = []
for cut in cuts:
    pred = (p_up >= cut).astype(int)
    tp_ = int(((pred == 1) & (y_true == 1)).sum()); fp_ = int(((pred == 1) & (y_true == 0)).sum())
    fn_ = int(((pred == 0) & (y_true == 1)).sum())
    rows.append({"Threshold": cut, "Days it says UP": pred.mean(), "False alarms (FP)": fp_, "Misses (FN)": fn_,
                 "Precision": tp_ / max(tp_ + fp_, 1), "Recall": tp_ / max(tp_ + fn_, 1)})
dial = pd.DataFrame(rows).set_index("Threshold")
display(dial.style.format({"Days it says UP": "{:.0%}", "Precision": "{:.1%}", "Recall": "{:.1%}"}).format_index("{:.3f}"))

fig, ax = plt.subplots(figsize=(9, 3.6))
ax.plot(dial.index, dial["False alarms (FP)"], marker="o", c="tab:red", label="False alarms (FP)")
ax.plot(dial.index, dial["Misses (FN)"], marker="o", c="tab:blue", label="Misses (FN)")
ax.set_xlabel("Threshold: say UP only if confidence is at least this"); ax.set_ylabel("Number of days")
ax.set_title("Moving the threshold trades false alarms for misses"); ax.legend(); plt.show()
print(f"Share of up days in the test set (what a no-skill precision looks like): {y_true.mean():.1%}")
""")
md("""
🔍 **How to read it.**
- As the threshold rises, the model says "up" on **fewer days**: **false alarms fall, misses rise**. The two lines cross, and there is no setting where both are zero.
- **Look at the Precision column.** If the model had real signal, being *pickier* would make its "up" calls **more reliable**, so precision would **climb** as the threshold rises.
  If precision just wobbles around the share of up days printed underneath, the model's confidence carries **little or no information**, a sign of no skill.
- In real projects the threshold is chosen from the *cost of each mistake*: a cancer screen sets it low (never miss), a spam filter sets it high (never lose real email).
""")

md("""
### 8c. What did the model look at?
A random forest can tell us which features it used most when splitting its trees. Treat this with caution:
it says what the model *relied on*, **not** that those features truly *cause* price moves. On noisy data,
the model may rely on noise.
""")
code("""
fi = sl.feature_importance(results["Random Forest"]["model"]).sort_values()
fi.plot.barh(title="Random forest: feature importance")
plt.show()
""")

md("""
### 8d. Does it make money? A toy backtest
Strategy: **hold the stock on days the model says "up", sit in cash otherwise**, then compare with simply buying and holding.
A **backtest** replays a strategy on past data. Real trading has costs (brokerage, taxes, price slippage), so we charge a
small cost each time we change position.

**Formulas**

- Each day the strategy has a **position** $\\text{pos}_t$: $1$ = hold the stock, $0$ = stay in cash (decided from today's features, earning tomorrow's return).
- **Daily strategy return:**

$$ s_{t+1} = \\text{pos}_t \\cdot r_{t+1} \\;-\\; \\text{cost} \\cdot \\left|\\text{pos}_t - \\text{pos}_{t-1}\\right| $$

  The second term charges the cost only on days when the position **changes** (buy or sell).
- **Growth of 1 unit** (what the chart shows): $V_T = \\prod_{t}\\,(1 + s_t)$, i.e. each day's result is applied to everything you had the day before (compounding).
- **Buy and hold** is the same formula with $\\text{pos}_t = 1$ every day and no costs: $\\prod_t (1 + r_t)$.
""")
code("""
best = results["Random Forest"]
bt = sl.backtest(test, best["pred"], cost=0.001)   # 0.1% per trade
bt.plot(title="Growth of 1 unit on the test period (0.1% cost per trade)")
plt.ylabel("Value of 1 unit invested"); plt.show()
print(bt.iloc[-1].round(3))
""")
md("""
🔍 **How to read it.** Two lines start at 1.0. If the "model strategy" line ends **above** buy-and-hold, the model
added value on this stretch. Be careful: this is **one stock over one period**, so luck can easily decide the winner.

**How much do costs matter?** Strategies that trade often pay costs every time. Let's re-run the backtest
with different costs per trade:
""")
code("""
rows = []
for cost in [0.0, 0.0005, 0.001, 0.003, 0.005]:
    b = sl.backtest(test, best["pred"], cost=cost).iloc[-1]
    rows.append({"Cost per trade": f"{cost:.2%}", "Buy & hold": b["buy_hold"], "Follow the model": b["model_strategy"]})
pd.DataFrame(rows).set_index("Cost per trade").round(3)
""")
md("""
🔍 **How to read it.** The *Buy & hold* column never changes (it makes no trades). The *Follow the model* column
shrinks as costs rise, because the model flips its position often. A tiny edge can easily be **eaten by costs**.
This is why "it works on paper" is not the same as "it makes money".
""")

# =============================================================================
# 9. OVERFITTING
# =============================================================================
md("""
## 9. Overfitting: when a model memorises instead of learns

💡 **The idea.** Imagine a student who memorises last year's answer sheet word for word. They score 100% on the
practice test, then fail the real exam because the questions changed. A model can do the same: given enough freedom,
it memorises the quirks and random noise of the training data, so training accuracy soars while accuracy on new data stays flat.

We can **see** this by letting the random forest grow deeper and deeper (`max_depth` controls how many yes/no questions each tree may ask)
and tracking the two scores.
""")
code("""
from sklearn.ensemble import RandomForestClassifier

rows = []
for depth in [1, 2, 3, 4, 6, 8, 12, 20, None]:
    rf = RandomForestClassifier(n_estimators=200, max_depth=depth, min_samples_leaf=1,
                                random_state=42, n_jobs=-1)
    rf.fit(train[sl.FEATURES], train["target"])
    rows.append({"max_depth": "unlimited" if depth is None else depth,
                 "Train accuracy": rf.score(train[sl.FEATURES], train["target"]),
                 "Test accuracy": rf.score(test[sl.FEATURES], test["target"])})
depth_df = pd.DataFrame(rows).set_index("max_depth")

ax = (depth_df * 100).plot(marker="o", title="Deeper trees: training score climbs, test score does not")
ax.axhline(100 * results["Random Forest"]["baseline_accuracy"], ls=":", c="k", label="baseline")
ax.set_ylabel("Accuracy (%)"); ax.legend(); plt.show()
depth_df.style.format("{:.1%}")
""")
md("""
**Formula:** $\\text{Overfitting gap} = \\text{Train accuracy} - \\text{Test accuracy}$. A big positive gap = memorising, not learning.

🔍 **How to read it.** The **gap between the two lines is overfitting.** With very deep trees the model can score
close to 100% on training data (it has memorised it) while the test score stays near coin-flip level.
**Training accuracy alone is never evidence of skill.** Only the score on unseen data counts.

This is also why we set `max_depth=6` and `min_samples_leaf=20` in our main model: brakes that stop it memorising.

✏️ **Your turn:** what happens to the gap if you set `min_samples_leaf=20` inside the loop?
""")

# =============================================================================
# 10. LEAKAGE
# =============================================================================
md("""
## 10. The data leakage trap ⚠️

**Data leakage** means information from outside the training world sneaks into the model, giving it a peek at the answer.
It produces gorgeous scores that **collapse in the real world**. It is one of the most common mistakes in applied ML,
and it comes in two flavours, shown below.

### 10a. Leakage through a random split
Shuffle the days randomly before splitting, and the training set contains days from *both sides* of every test day.
Since neighbouring days look alike, the model can effectively "interpolate" the answer from the future.
""")
code("""
rows = []
for name in sl.MODEL_NAMES:
    for split in ["time", "random"]:
        r = sl.run_experiment(data, name, split)
        rows.append({"Model": name, "Split": split, "Test accuracy": r["accuracy"]})
leak = pd.DataFrame(rows).pivot(index="Model", columns="Split", values="Test accuracy")

ax = (leak * 100).plot.bar(rot=0, title="Same data, same model, different split")
ax.axhline(50, ls=":", c="k"); ax.set_ylabel("Test accuracy (%)"); plt.show()
display(leak.style.format("{:.1%}"))
print(f"Average boost from the leaky split: {(leak['random'] - leak['time']).mean() * 100:+.1f} points")
""")
md("""
🔍 **How to read it.** Same data, same models; the *only* thing we changed is how we split. The random split usually scores
higher, and that boost is **fake**: in real life you can't train on next month's prices to predict next week.
That is why the dashboard has a "Random shuffle (leaky!)" switch.

### 10b. Leakage through a cheating feature
The other common version: accidentally including information from the future as a **feature**. To make the point
vividly, let's *deliberately* add tomorrow's return as a feature. This is exactly the quantity we're trying to predict.
""")
code("""
cheat_features = sl.FEATURES + ["next_ret"]            # "next_ret" = tomorrow's return = the future!
cheater = sl.build_model("Logistic Regression")
cheater.fit(train[cheat_features], train["target"])
cheat_acc = cheater.score(test[cheat_features], test["target"])

print(f"Honest model (9 past-only features) : {results['Logistic Regression']['accuracy']:.1%}")
print(f"Cheating model (+ tomorrow's return) : {cheat_acc:.1%}")
""")
md("""
🔍 **How to read it.** The cheating model scores **~100%**, because it was handed the answer. Nobody would do this on purpose,
but subtler versions happen all the time (using a statistic computed over the *whole* dataset, or a column that is only known *after* the event).

**A rule of thumb:** if a result looks too good to be true, **assume leakage first** and hunt for it before celebrating.
Ask of every feature: *"Would I really know this value at the moment I have to make the prediction?"*
""")

# =============================================================================
# 11. IS IT LUCK
# =============================================================================
md("""
## 11. Is the result just luck? Try several stocks

💡 **Why:** one stock over one period proves very little. A coin that lands heads three times hasn't proven it's loaded.
To separate **skill** from **luck**, repeat the experiment on many cases and look at the *overall* picture.
""")
code("""
rows = []
for nm, tk in sl.UNIVERSES[MARKET].items():
    d = sl.prepare_dataset(tk, "2015-01-01")
    r = sl.run_experiment(d, "Random Forest", "time")
    rows.append({"Stock": nm, "Model acc": r["accuracy"], "Baseline": r["baseline_accuracy"],
                 "Edge (pts)": (r["accuracy"] - r["baseline_accuracy"]) * 100})
tbl = pd.DataFrame(rows).set_index("Stock")
display(tbl.style.format({"Model acc": "{:.1%}", "Baseline": "{:.1%}", "Edge (pts)": "{:+.1f}"}))

wins = int((tbl["Edge (pts)"] > 0).sum())
print(f"The model beat its baseline on {wins} of {len(tbl)} stocks. Average edge: {tbl['Edge (pts)'].mean():+.1f} points.")

tbl["Edge (pts)"].plot.bar(color=["tab:green" if v > 0 else "tab:red" for v in tbl["Edge (pts)"]],
                           title="Edge over baseline, by stock (points)", rot=20)
plt.axhline(0, c="k", lw=0.8); plt.show()
""")
md("""
🔍 **How to read it.** Edges bounce **above and below zero** and are small on average. That is what **noise** looks like.
If the model had real skill, you'd expect it to win consistently. A couple of green bars is not proof:
with six stocks, a few will beat the baseline by pure chance.

> So: *is ML the crystal ball?* On this problem, with these features, **no**. The honest finding, and a very
> normal one in data science, is that the data carries almost no learnable signal for next-day direction.

""")

# =============================================================================
# 12. TAKEAWAYS
# =============================================================================
md("""
## 12. Takeaways

1. **The workflow matters more than the model**: framing → data → EDA → features → split → train → evaluate.
2. **Always use a baseline.** "55% accuracy" means nothing on its own.
3. **Respect time.** Train on the past, test on the future. Random splits leak.
4. **Training accuracy proves nothing.** Only unseen-data performance counts (overfitting).
5. **Too good to be true usually is.** Hunt for leakage before celebrating.
6. **Don't confuse paper profits with real ones.** Trading costs and luck can erase a tiny edge.
7. **Not every problem suits ML.** Stock direction has weak, shifting signal (and the market adapts once patterns are known).
   Problems with stable patterns, such as fraud detection, recommendations, demand or occupancy forecasting and customer churn,
   are where ML pays off.

> A "negative" result like ours is still a **successful** data science project: we asked a clear question,
> tested it fairly, and learned the true answer instead of fooling ourselves.

### Metrics cheat sheet

| Metric | Formula | What it tells you | What we saw |
|---|---|---|---|
| Daily return | today ÷ yesterday − 1 | How much the price moved | Tiny on average, a few huge days |
| Volatility | standard deviation of daily returns | How jumpy the stock is | ~1.7% a day for Reliance |
| Correlation (r) | how well two series fit a straight line, −1 to +1 | Is there a linear relationship? | Between about −0.01 and +0.03 for every feature |
| r² | r × r | Share of variation explained | Well under 1% |
| Accuracy | correct ÷ total | Share of days called right | ~48–50%, a coin flip |
| Baseline (section 6) | accuracy of always guessing the majority class from training | The bar a model must clear | ~50% |
| Edge | test accuracy − baseline | Is the model better than lazy guessing? | About zero or negative |
| Precision | TP ÷ (TP + FP) | When it says "up", how often is it right? | ≈ the share of up days = no skill |
| Recall | TP ÷ (TP + FN) | How many real up days did it catch? | High only if it says "up" a lot |
| Overfitting gap | train accuracy − test accuracy | Memorising vs learning | Large for deep trees |
| Backtest value | ∏ (1 + daily strategy return) | Growth of 1 unit | Often below buy and hold after costs |
| Leakage boost | accuracy (random split) − accuracy (time split) | How much a mistake inflated the score | About +4 points |

*(The "what we saw" column uses the default Reliance run; your numbers will differ if you change the stock.)*

### Quick self-check (answer before looking back)
1. Why do we predict **returns / direction** and not the raw price?
2. What is a **baseline**, and why can't we report accuracy without one?
3. A model scores 98% on training data and 51% on test data. What happened?
4. Why is a random train/test split wrong for stock data?
5. Name one real-world problem where ML *would* work better than for stock direction, and say why.

### Glossary
| Term | Plain-English meaning |
|---|---|
| Feature | An input column the model learns from |
| Target / label | The answer we want to predict |
| Classification | Predicting a category (up/down, spam/not spam) |
| Regression | Predicting a number (price, temperature) |
| Supervised learning | Learning from examples where the answers are known |
| Train / test set | Data to learn from / data to be graded on |
| Baseline | The score of a lazy guess; the bar a model must clear |
| Overfitting | Memorising training noise; great training score, poor real-world score |
| Data leakage | Information from the future/answer sneaking into training |
| Confusion matrix | A table of the four kinds of right and wrong prediction |
| False positive / false negative | A false alarm (said yes, wrong) / a miss (said no, wrong); also called Type I / Type II errors |
| Precision / recall | How trustworthy "up" calls are / how many real ups were caught |
| Backtest | Replaying a strategy on historical data |

### ✏️ Try it yourself
- Change `NAME` at the top to another stock or to the USA market and re-run everything. Do your conclusions hold?
- Add a new feature (for example, where today's price sits between its 30-day high and low) and see if the edge changes.
  *(Edit `add_features` and `FEATURES` in `stock_lib.py`.)*
- Predict **5 days ahead** instead of 1 (change the target in `make_target`). Does anything improve?
- Next step: practise on a problem where ML shines, such as Kaggle's *Titanic* or *House Prices* competitions.
""")

nb["cells"] = cells
nb["metadata"] = {
    "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
    "language_info": {"name": "python"},
}
nbf.write(nb, Path(__file__).parent.parent / "stock_ml_demo.ipynb")
print("wrote stock_ml_demo.ipynb")
