"""News sentiment: headlines from a free RSS feed, scored with VADER."""
import re
from difflib import SequenceMatcher
from urllib.parse import quote_plus

import feedparser
import numpy as np
import pandas as pd
import streamlit as st
from scipy.stats import pearsonr
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

# VADER is a ready-made scorer that rates text from -1 (very negative) to +1 (very positive).
analyzer = SentimentIntensityAnalyzer()
# It was built for everyday language, so we teach it some money words.
analyzer.lexicon.update({
    "surge": 2.5, "surges": 2.5, "soar": 2.6, "soars": 2.6, "rally": 2.2, "jump": 1.8, "jumps": 1.8,
    "gain": 1.8, "gains": 1.8, "bullish": 2.6, "record": 1.5, "beats": 1.6, "upgrade": 2.0,
    "plunge": -2.6, "plunges": -2.6, "slump": -2.2, "tumble": -2.3, "tumbles": -2.3, "crash": -2.8,
    "drop": -1.6, "drops": -1.6, "falls": -1.4, "bearish": -2.6, "downgrade": -2.0, "lawsuit": -2.0,
    "fraud": -3.0, "misses": -1.5, "selloff": -2.2, "cuts": -1.2,
})


@st.cache_data(ttl=600)  # news is re-downloaded at most every 10 minutes
def get_headlines(query: str) -> pd.DataFrame:
    """Headlines from the last 30 days (Google News RSS, free) with a sentiment score each."""
    url = f"https://news.google.com/rss/search?q={quote_plus(query + ' when:30d')}&hl=en-IN&gl=IN&ceid=IN:en"
    try:
        entries = feedparser.parse(url).entries
    except Exception:
        return pd.DataFrame()

    rows = []
    for e in entries:
        published = pd.to_datetime(e.get("published"), errors="coerce", utc=True)
        if pd.isna(published):
            continue
        headline, _, source = e.title.rpartition(" - ")  # Google writes "Headline - Publisher"
        headline = headline or e.title
        rows.append({
            "Date": published.tz_localize(None),
            "Headline": headline,
            "Source": source,
            "Score": analyzer.polarity_scores(headline)["compound"],
            "Link": e.get("link", ""),
        })
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows).sort_values("Date", ascending=False).reset_index(drop=True)


# Words a headline may use for each asset. A custom symbol falls back to its ticker.
ALIASES = {
    "BTC-USD": ["bitcoin", "btc"], "ETH-USD": ["ethereum", "ether", "eth"],
    "SOL-USD": ["solana", "sol"], "XRP-USD": ["xrp", "ripple"],
    "AAPL": ["apple", "aapl", "iphone"], "TSLA": ["tesla", "tsla"],
    "MSFT": ["microsoft", "msft"], "GOOGL": ["google", "alphabet", "googl"],
    "AMZN": ["amazon", "amzn"], "NVDA": ["nvidia", "nvda"],
    "RELIANCE.NS": ["reliance", "ril"], "TCS.NS": ["tcs", "tata consultancy"],
    "INFY.NS": ["infosys", "infy"], "HDFCBANK.NS": ["hdfc bank"],
    "ICICIBANK.NS": ["icici bank"], "SBIN.NS": ["sbi", "state bank of india"],
    "ITC.NS": ["itc"], "BHARTIARTL.NS": ["airtel"],
}


def clean_headlines(headlines: pd.DataFrame, symbol: str, similarity: float = 0.85) -> pd.DataFrame:
    """Drop off-topic headlines, then repeats of the same story (the earliest is kept)."""
    if headlines.empty:
        return headlines
    words = ALIASES.get(symbol, [symbol.split("-")[0].split(".")[0].lower()])
    pattern = r"\b(?:" + "|".join(map(re.escape, words)) + r")\b"
    relevant = headlines[headlines["Headline"].str.contains(pattern, case=False, regex=True)]

    kept, seen = [], []
    for index, row in relevant.sort_values("Date").iterrows():
        text = " ".join(re.sub(r"[^a-z0-9 ]", " ", row["Headline"].lower()).split())
        numbers = re.findall(r"\d+", text)  # different figures mean a different story
        if any(numbers == n and SequenceMatcher(None, text, t).ratio() >= similarity for t, n in seen):
            continue
        seen.append((text, numbers))
        kept.append(index)
    return relevant.loc[kept].sort_values("Date", ascending=False).reset_index(drop=True)


def sentiment_vs_returns(headlines: pd.DataFrame, close: pd.Series) -> pd.DataFrame:
    """For each trading day: average sentiment, that day's price change, and the next day's."""
    if headlines.empty or len(close) < 5:
        return pd.DataFrame()
    days = close.index.values.astype("datetime64[ns]")
    dates = headlines["Date"].dt.normalize().values.astype("datetime64[ns]")
    pos = np.searchsorted(days, dates)  # a weekend headline counts towards Monday
    keep = pos < len(days)
    h = headlines[keep].copy()
    h["Day"] = close.index[pos[keep]]

    daily = h.groupby("Day")["Score"].mean().rename("Sentiment").to_frame()
    daily["Headlines"] = h.groupby("Day").size()
    change = close.pct_change() * 100
    daily["Return %"] = change.reindex(daily.index)
    daily["Next-day return %"] = change.shift(-1).reindex(daily.index)
    return daily.dropna(subset=["Return %"])


def correlation(daily: pd.DataFrame, column: str):
    """How strongly sentiment moves together with price change. r: -1 to +1. p: chance it is luck."""
    d = daily.dropna(subset=[column])
    if len(d) < 8 or d["Sentiment"].std() == 0 or d[column].std() == 0:
        return None
    r, p = pearsonr(d["Sentiment"], d[column])
    return {"r": float(r), "p": float(p), "n": len(d)}
