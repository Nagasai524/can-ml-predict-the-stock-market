# Can Machine Learning Predict the Stock Market?

A hands-on data science and machine learning demo for students. You walk through a complete
project, from raw prices to a trained model, and discover why predicting stocks is much harder
than it looks.

> Educational use only. Nothing here is financial advice.

## What's inside

| Path | What it is |
|---|---|
| `stock_ml_demo.ipynb` | The main teaching notebook: the whole data science lifecycle, cell by cell (outputs included). |
| `app.py` | Interactive Streamlit dashboard: explore data, features, models, and the data-leakage trap. |
| `stock_lib.py` | Shared code (data loading, features, models, evaluation) used by both of the above. |
| `data/` | Cached daily prices (CSV) for 11 tickers, so everything works **offline**. |
| `slides/stock_ml_demo.pptx` | The lecture deck (34 slides, with speaker notes). |
| `tools/` | Scripts that regenerate the notebook and slides. Students can ignore this folder. |

## Quick start

You need Python 3.10 or newer.

```bash
git clone https://github.com/Nagasai524/can-ml-predict-the-stock-market.git
cd can-ml-predict-the-stock-market

python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Then pick one:

```bash
jupyter lab stock_ml_demo.ipynb    # the notebook
streamlit run app.py               # the dashboard (opens in your browser)
```

Run both commands from the repository root (the folder containing `app.py`).

## The idea in one picture

```
Yahoo Finance --> data/ (CSV cache) --> stock_lib.py --+--> Jupyter notebook   (learn step by step)
                                         features,     |
                                         split, models,+--> Streamlit dashboard (explore and experiment)
                                         evaluation
```

The question we ask: *given today's data, will tomorrow's close be higher than today's?*
That is a binary classification problem, trained on the past and tested on the future.

## What you should discover

1. The model scores about the same as a trivial baseline ("always guess the more common direction").
2. Shuffling the data before splitting makes the score look better. That is **data leakage**, one of the
   most common mistakes in applied ML.
3. Some problems suit ML (fraud detection, recommendations, demand forecasting) and some do not.
   Knowing the difference is part of the skill.

## Try it yourself

- In the notebook's first code cell change `MARKET, NAME` to e.g. `"USA", "Apple"`.
- Add a new feature in `stock_lib.py` (`add_features` and the `FEATURES` list) and see if anything changes.
- Predict 5 days ahead instead of 1 (`make_target`).
- In the dashboard, switch the split to *Random shuffle* and compare with *Time-based*.
- Raise the trading cost slider and watch the toy strategy's edge disappear.

## Data

Prices come from Yahoo Finance through the [`yfinance`](https://github.com/ranaroussi/yfinance) library
and are cached in `data/`. The code never re-downloads unless you ask it to:

```bash
python stock_lib.py --refresh      # needs internet; falls back to the old cache if a download fails
```

If a ticker has no cache and no internet, the code falls back to synthetic random-walk data and the
dashboard shows a warning. Yahoo's data is for personal and educational use; check their terms before
using it for anything else.

## Troubleshooting

| Problem | Fix |
|---|---|
| `ModuleNotFoundError: stock_lib` | Start Jupyter/Streamlit from the repo root, not from a subfolder. |
| Dashboard says "synthetic data" | The `data/` folder is missing files. Run `python stock_lib.py --refresh`. |
| `--refresh` fails or is rate limited | Wait a few minutes and retry; the existing cache stays in use meanwhile. |
| Notebook kernel not found | `python -m ipykernel install --user --name stock-ml-demo`, then pick that kernel. |

## Rebuilding the slides and notebook (optional)

```bash
pip install -r requirements-dev.txt
python tools/compute_results.py         # recompute the numbers used on the slides
python tools/build_notebook.py          # regenerate the notebook (re-run it afterwards to refresh outputs)
cd tools && npm install && node build_deck.js    # regenerate slides/stock_ml_demo.pptx
```

## License

MIT, see [LICENSE](LICENSE).
