"""Plain calculations: market hours, RSI, history twins and question answering."""
from datetime import datetime, time
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd


def market_status(symbol: str, now: datetime = None):
    """(is_open, label). is_open is None when we don't know the exchange. Holidays are not checked."""
    if symbol.endswith("-USD"):
        return True, "🟢 Crypto trades 24/7"
    if symbol.endswith(".NS"):
        zone, start, end, name = "Asia/Kolkata", time(9, 15), time(15, 30), "NSE"
    elif "." not in symbol and "=" not in symbol and "^" not in symbol:
        zone, start, end, name = "America/New_York", time(9, 30), time(16, 0), "US market"
    else:
        return None, "⚪ Market hours unknown"
    now = (now or datetime.now(ZoneInfo(zone))).astimezone(ZoneInfo(zone))
    is_open = now.weekday() < 5 and start <= now.time() < end
    return is_open, f"🟢 {name} open (holidays not checked)" if is_open else f"🔴 {name} closed"


def rsi(close: pd.Series, days: int = 14) -> float:
    change = close.dropna().diff()
    gain = change.clip(lower=0).ewm(alpha=1 / days, adjust=False).mean().iloc[-1]
    loss = (-change.clip(upper=0)).ewm(alpha=1 / days, adjust=False).mean().iloc[-1]
    return 100.0 if loss == 0 else float(100 - 100 / (1 + gain / loss))


def history_twins(close: pd.Series, window: int = 30, count: int = 3):
    """Past stretches shaped most like the latest `window` days, plus the `window` days that followed."""
    close = close.dropna()
    values = close.to_numpy()
    if len(values) < window * 4:
        return None, []
    recent = values[-window:] / values[-window] - 1
    scored = []
    # a match and its "what came next" must both end before the recent window starts
    for i in range(len(values) - 3 * window + 1):
        past = values[i:i + window] / values[i] - 1
        scored.append((float(np.sqrt(np.mean((past - recent) ** 2))), i))
    twins, used = [], []
    for _, i in sorted(scored):
        if all(abs(i - j) >= window for j in used):
            used.append(i)
            path = (values[i:i + 2 * window] / values[i] - 1) * 100
            after = (values[i + 2 * window - 1] / values[i + window - 1] - 1) * 100
            twins.append({"start": close.index[i], "end": close.index[i + window - 1], "path": path, "after": after})
        if len(twins) == count:
            break
    return recent * 100, twins


def answer(question: str, closes: pd.DataFrame, mine: list):
    """Keyword-based answers to 'which rose or fell most' questions. Returns (text, table)."""
    q = question.lower()
    down = any(w in q for w in ("fell", "fall", "drop", "lost", "worst", "down", "loser"))
    up = any(w in q for w in ("rose", "rise", "gain", "best", "up most", "grew", "winner"))
    if down == up:
        return "Try: Which of my stocks fell most this week?", None
    days, period = next(((d, p) for w, d, p in (("year", 365, "year"), ("month", 30, "month"), ("today", 1, "day"))
                         if w in q), (7, "week"))
    symbols = list(closes.columns)
    if " my " in f" {q} ":
        symbols = [s for s in symbols if s in mine]
    if "crypto" in q:
        symbols = [s for s in symbols if s.endswith("-USD")]
    elif "indian" in q:
        symbols = [s for s in symbols if s.endswith(".NS")]
    elif "stock" in q:
        symbols = [s for s in symbols if not s.endswith("-USD")]
    rows = []
    for s in symbols:
        prices = closes[s].dropna()
        if len(prices) < 2:
            continue
        before = prices[prices.index <= prices.index[-1] - pd.Timedelta(days=days)]
        if len(before):
            rows.append({"Symbol": s, "Change %": round((prices.iloc[-1] / before.iloc[-1] - 1) * 100, 2)})
    if not rows:
        return "Nothing to compare. If you said 'my', pick your stocks first.", None
    table = pd.DataFrame(rows).sort_values("Change %", ascending=down)
    top = table.iloc[0]
    if (down and top["Change %"] >= 0) or (up and top["Change %"] <= 0):
        return f"None of them {'fell' if down else 'rose'} over the past {period}.", table
    return f"**{top['Symbol']}** {'fell' if down else 'rose'} the most over the past {period}: {top['Change %']:+.2f}%.", table
