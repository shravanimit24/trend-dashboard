"""Data helpers: download prices from Yahoo Finance using the free yfinance library."""
import pandas as pd
import streamlit as st
import yfinance as yf

# The friendly name shown in the menu -> the symbol Yahoo Finance uses
POPULAR = {
    "Bitcoin (BTC-USD)": "BTC-USD",
    "Ethereum (ETH-USD)": "ETH-USD",
    "Solana (SOL-USD)": "SOL-USD",
    "XRP (XRP-USD)": "XRP-USD",
    "Apple (AAPL)": "AAPL",
    "Tesla (TSLA)": "TSLA",
    "Microsoft (MSFT)": "MSFT",
    "Google (GOOGL)": "GOOGL",
    "Amazon (AMZN)": "AMZN",
    "NVIDIA (NVDA)": "NVDA",
    "Reliance (RELIANCE.NS)": "RELIANCE.NS",
    "TCS (TCS.NS)": "TCS.NS",
    "Infosys (INFY.NS)": "INFY.NS",
    "HDFC Bank (HDFCBANK.NS)": "HDFCBANK.NS",
    "ICICI Bank (ICICIBANK.NS)": "ICICIBANK.NS",
    "SBI (SBIN.NS)": "SBIN.NS",
    "ITC (ITC.NS)": "ITC.NS",
    "Bharti Airtel (BHARTIARTL.NS)": "BHARTIARTL.NS",
}


# @st.cache_data remembers the result for 5 minutes, so we don't download
# the same history again and again (this keeps the app fast and polite to Yahoo).
@st.cache_data(ttl=300)
def get_history(symbol: str, period: str) -> pd.DataFrame:
    """One row per day: Open, High, Low, Close, Volume."""
    df = yf.Ticker(symbol).history(period=period, interval="1d")
    if df.empty:
        return df
    df.index = df.index.tz_localize(None)  # remove time zones so charts are simpler
    return df[["Open", "High", "Low", "Close", "Volume"]]


@st.cache_data(ttl=3600)
def get_currency(symbol: str):
    """The currency Yahoo quotes this symbol in, such as USD or INR, or None."""
    try:
        return yf.Ticker(symbol).fast_info["currency"]
    except Exception:
        return None


# A 1-second cache: the 2-second refresh always gets a fresh value,
# but two quick page runs can't fire two requests at once.
@st.cache_data(ttl=1)
def get_live_price(symbol: str):
    """The latest price and yesterday's close, or None if Yahoo doesn't answer."""
    try:
        info = yf.Ticker(symbol).fast_info
        return {"price": float(info["last_price"]), "prev_close": float(info["previous_close"])}
    except Exception:
        return None


# ONE request for ALL assets. Asking for 18 assets one by one every few seconds
# would get us blocked, so yf.download fetches them together in a single call.
@st.cache_data(ttl=25)
def get_watchlist() -> pd.DataFrame:
    """A table with one row per asset: price, change and change %."""
    symbols = list(POPULAR.values())
    try:
        closes = yf.download(symbols, period="7d", interval="1d", progress=False, auto_adjust=True)["Close"]
    except Exception:
        return pd.DataFrame()

    rows = []
    for name, symbol in POPULAR.items():
        if symbol not in closes:
            continue
        prices = closes[symbol].dropna()  # drop empty days (stocks have no weekend prices)
        if len(prices) < 2:
            continue
        price, previous = float(prices.iloc[-1]), float(prices.iloc[-2])
        rows.append({
            "Name": name.split(" (")[0],
            "Symbol": symbol,
            "Currency": "INR" if symbol.endswith(".NS") else "USD",
            "Price": price,
            "Change": price - previous,
            "Change %": (price / previous - 1) * 100,
        })
    return pd.DataFrame(rows)
