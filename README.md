# Stock & Crypto Trend Dashboard

A dark-themed dashboard with live prices, a 30-day forecast with a confidence range, a watchlist of 18 assets, and news sentiment checked against price moves. Built as **forecasting practice** with free data.

> **This is not financial advice.** Prices are notoriously hard to predict. The forecasts and sentiment results in this project can be wrong and must never be used to make real money decisions.

## Live demo

| What | Link |
|---|---|
| Live app (Streamlit Community Cloud) | YOUR-STREAMLIT-LINK |
| Source code | YOUR-GITHUB-REPO-LINK |

## Features

- **Live price panel** that refreshes every 2 seconds, with a mini chart of recent readings
- **Candlestick chart** with 20-day and 50-day moving averages to show the trend
- **ARIMA forecast** for the next 7 to 60 days, with a shaded 95% range
- **Honest backtest:** hides the last 30 days, forecasts them, and compares the model against a simple "tomorrow equals today" guess
- **Watchlist table** of 18 crypto, US and Indian assets with price and daily change, refreshed every 30 seconds with **one combined request**
- **News sentiment:** recent headlines from a free RSS feed, scored with VADER, then compared with daily price changes (same-day and next-day correlation, with a p-value)
- Works with any symbol from Yahoo Finance through the "Custom symbol" option
- **What if I had invested?** shows what an amount in rupees would be worth today, including exchange-rate changes
- **Headline cleaning** removes duplicate and off-topic stories (can be switched off)
- Dark theme, and a clear disclaimer on screen

## Tech stack

| Purpose | Tool |
|---|---|
| App and UI | Streamlit |
| Price data | yfinance (free, from Yahoo Finance) |
| News headlines | Google News RSS, read with feedparser (free) |
| Sentiment scoring | VADER (vaderSentiment) with extra finance words |
| Forecasting | statsmodels (ARIMA) |
| Statistics | SciPy (Pearson correlation) |
| Charts | Plotly |
| Data handling | pandas, NumPy |
| Hosting | Streamlit Community Cloud (free) |

## How it works

1. `data.py` downloads daily prices, the latest live price, and prices for all 18 watchlist assets in a single request. Results are cached so the app stays fast and doesn't overload Yahoo.
2. `forecast.py` trains an ARIMA(1,1,1) model on past closing prices and predicts the next days with a 95% range. It also backtests the last 30 days against a naive baseline.
3. `news.py` downloads the last 30 days of headlines, scores each from -1 (negative) to +1 (positive), averages the score per trading day, and measures how it relates to that day's price change.
4. `app.py` builds the screen. Streamlit *fragments* re-run the live panel every 2 seconds and the watchlist every 30 seconds without redrawing the whole page.

## Project structure

```
trend-dashboard/
├── app.py              The screen (tabs, charts, live panel)
├── data.py             Prices and the watchlist, via yfinance
├── forecast.py         ARIMA forecast and backtest
├── calculator.py       Investment calculator
├── news.py             Headlines, VADER scoring, sentiment vs price
├── requirements.txt    Python packages the app needs
└── .streamlit/
    └── config.toml     Dark theme settings
```

## Run it locally

You need Python 3.10 or newer.

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

On Mac or Linux, use `source venv/bin/activate` instead of the activate line. The app opens at http://localhost:8501.

## Limitations (please read)

- **Free data has limits.** Yahoo Finance is unofficial, can be delayed (about 15 minutes for many stocks) and may slow down requests if it is called too often. That is why the watchlist uses one request every 30 seconds instead of one per asset every 2 seconds.
- **Stocks only move while their market is open.** Crypto trades 24/7, so BTC-USD changes most often.
- **ARIMA is a simple model.** It looks only at past prices, not news or events. In the backtest it often fails to beat the naive guess, and that is an honest result, not a bug.
- **VADER is a general-purpose sentiment scorer.** It is not trained on finance, so some headlines are misread, and the news search can include off-topic stories.
- **Correlation is not causation.** With about a month of headlines, a sentiment link is a hint at best. Headlines often react to price moves instead of causing them.

## What I learned

- Pulling and caching data from external sources, and respecting rate limits
- Time series basics: trend, moving averages, ARIMA and prediction intervals
- Why backtesting against a naive baseline matters
- Basic NLP with a lexicon-based sentiment scorer, and testing a relationship with correlation and p-values
- Building and deploying a live dashboard with Streamlit

## Author

**Shravani Bhatnagar**: BCA (Science) student at MIT World Peace University, Pune


## Login

Accounts are stored in MongoDB (database `trend_dashboard`). A local server on port 27017 is used by default. For MongoDB Atlas, create `.streamlit/secrets.toml` containing `MONGO_URI = "your connection string"`. Never commit that file.
