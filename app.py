"""Stock & Crypto Trend Dashboard: the screen the user sees."""
from datetime import datetime

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from auth import require_login
from calculator import investment_value
from data import POPULAR, get_currency, get_history, get_live_price, get_watchlist
from features import explain, show_ask, show_twins
from insights import market_status, rsi
from forecast import backtest, make_forecast
from news import clean_headlines, correlation, get_headlines, sentiment_vs_returns

st.set_page_config(page_title="Trend Dashboard", page_icon="📈", layout="wide")

require_login()
for key, default in (("period", "1y"), ("horizon", 30)):
    st.session_state[key] = st.session_state.get(key, default)  # survives page changes

PAGES = ["📊 Chart & Forecast", "📋 Watchlist", "📰 News sentiment", "💰 What if?", "🕰️ History twins", "💬 Ask"]
st.session_state.setdefault("page", PAGES[0])


def open_page(name):
    st.session_state["page"] = name


with st.sidebar:
    choice = st.selectbox("Asset", list(POPULAR) + ["Custom symbol..."])
    if choice == "Custom symbol...":
        symbol = st.text_input("Symbol (as written on Yahoo Finance)", "BTC-USD").strip().upper()
        label = symbol
    else:
        symbol = POPULAR[choice]
        label = choice.split(" (")[0]
    st.divider()
    for name in PAGES:
        # the selected page is drawn as a filled (primary) button
        st.button(name, on_click=open_page, args=(name,), width="stretch",
                  type="primary" if st.session_state["page"] == name else "tertiary")

    st.markdown("<style>[data-testid=\"stSidebarUserContent\"]{container-type:inline-size}.st-key-bottom{position:fixed;bottom:1rem;width:100cqw !important}</style>", unsafe_allow_html=True)
    with st.container(key="bottom"):
        with st.popover("⚙️ Settings", width="stretch"):
            st.caption(f"Signed in as **{st.session_state['user']}**")
            st.toggle("Moving averages", value=True, key="show_ma")
            st.toggle("Live price chart", value=True, key="show_live")
            if st.button("Log out", width="stretch"):
                st.session_state.clear()
                st.rerun()
page = st.session_state["page"]
period, horizon = st.session_state["period"], st.session_state["horizon"]

st.subheader("📈 Trend Dashboard")
st.caption(":orange[Practice project. **Not financial advice.** Forecasts can be wrong.]")


# ---------------- Live panel: re-runs by itself every 2 seconds ----------------
@st.fragment(run_every=2)
def live_panel(symbol: str, show_mini_chart: bool):
    live = get_live_price(symbol)
    if not live:
        st.info("Waiting for a live price from Yahoo Finance...")
        return

    # Remember the last 90 readings (about 3 minutes) so we can draw a mini live chart
    ticks = st.session_state.setdefault(f"ticks_{symbol}", [])
    ticks.append((datetime.now(), live["price"]))
    del ticks[:-90]

    change = live["price"] - live["prev_close"]
    with st.container(border=True):
        colour_name = "green" if change >= 0 else "red"
        st.markdown(f"{symbol} &nbsp; **{live['price']:,.2f}** &nbsp; "
                    f":{colour_name}[{change:+,.2f} ({change / live['prev_close'] * 100:+.2f}%)] &nbsp; "
                    f"Previous close {live['prev_close']:,.2f} &nbsp; Updated {datetime.now():%H:%M:%S}")

    is_open, status = market_status(symbol)
    st.caption(status)
    if not show_mini_chart:
        return
    if is_open is False:
        st.info("The market is closed, so the price is not changing. The live chart returns when it opens.")
        return
    mini = go.Figure(go.Scatter(x=[t for t, _ in ticks], y=[p for _, p in ticks], line=dict(color="#4ade80", width=2)))
    mini.update_layout(template="plotly_dark", height=160, margin=dict(l=0, r=0, t=10, b=0))
    st.plotly_chart(mini)


# ---------------- Tab 1: chart and forecast ----------------
def show_chart(df, symbol, horizon):
    df = df.copy()
    df["MA20"] = df["Close"].rolling(20).mean()  # short-term trend
    df["MA50"] = df["Close"].rolling(50).mean()  # longer-term trend

    freq = "D" if symbol.endswith("-USD") else "B"  # crypto trades daily, stocks on weekdays
    try:
        fc = make_forecast(df["Close"], horizon, freq)
    except Exception as e:
        fc = None
        st.warning(f"Could not build a forecast: {e}")

    fig = go.Figure()
    fig.add_trace(go.Candlestick(x=df.index, open=df["Open"], high=df["High"], low=df["Low"], close=df["Close"], name="Price"))
    if st.session_state.get("show_ma", True):
        fig.add_trace(go.Scatter(x=df.index, y=df["MA20"], name="20-day average", line=dict(width=1.5, color="#f2c94c")))
    if st.session_state.get("show_ma", True):
        fig.add_trace(go.Scatter(x=df.index, y=df["MA50"], name="50-day average", line=dict(width=1.5, color="#56ccf2")))
    if fc is not None:
        fig.add_trace(go.Scatter(x=fc.index, y=fc["upper"], line=dict(width=0), showlegend=False, hoverinfo="skip"))
        fig.add_trace(go.Scatter(x=fc.index, y=fc["lower"], fill="tonexty", fillcolor="rgba(187,134,252,0.25)",
                                 line=dict(width=0), name="95% forecast range"))
        fig.add_trace(go.Scatter(x=fc.index, y=fc["forecast"], name="Forecast", line=dict(color="#bb86fc", dash="dash", width=2)))
    fig.update_layout(template="plotly_dark", height=560, xaxis_rangeslider_visible=False,
                      margin=dict(l=0, r=0, t=30, b=0), legend=dict(orientation="h", y=1.05))
    st.plotly_chart(fig)
    left, right = st.columns(2)
    left.select_slider("History", options=["6mo", "1y", "2y", "5y"], key="period")
    right.slider("Forecast days", 7, 60, key="horizon")

    if df["MA50"].notna().any():
        latest = df.dropna(subset=["MA50"]).iloc[-1]
        state = "above" if latest["MA20"] > latest["MA50"] else "below"
        st.caption(f"Trend note (for learning only): the 20-day average is {state} the 50-day average.")

    value = rsi(df["Close"])
    zone = "above 70, often called overbought" if value > 70 else "below 30, often called oversold" if value < 30 else "between 30 and 70, a middle zone"
    st.metric("RSI (14 days)", f"{value:.0f}")
    explain("RSI", f"RSI compares recent gains with recent losses on a scale of 0 to 100. For {symbol} it is {value:.0f}, which is {zone}. It is not a buy or sell signal.")

    if fc is None:
        return
    st.subheader(f"Forecast for the next {horizon} days")
    last, end = df["Close"].iloc[-1], fc.iloc[-1]
    st.write(
        f"The model expects about **{end['forecast']:,.2f}** at the end of the period "
        f"(last close: {last:,.2f}). The 95% range is **{end['lower']:,.2f} to {end['upper']:,.2f}**. "
        "The range widens over time because the further ahead we look, the less certain we are."
    )

    explain("the forecast range", f"The shaded area on the chart is the model's 95% range. By day {horizon} it runs from {end['lower']:,.2f} to {end['upper']:,.2f}, a width of {(end['upper'] - end['lower']) / last * 100:.0f}% of the last close. A wider area means more uncertainty. The range comes from the model's assumptions, so real prices can fall outside it.")

    with st.expander("How good is this forecast? (honest backtest)"):
        result = backtest(df["Close"])
        if result is None:
            st.write("Not enough history for a backtest. Try a longer History setting.")
        else:
            a, b, c = st.columns(3)
            a.metric("ARIMA average error", f"{result['arima_mae']:,.2f}")
            b.metric("Naive guess error", f"{result['naive_mae']:,.2f}")
            c.metric("Real prices inside range", f"{result['coverage']:.0f}%")
            st.caption(
                "We hid the last 30 days, forecast them, and compared with reality. The 'naive guess' "
                "holds the last known price flat for all 30 days. If ARIMA does not beat it, that is a real finding: "
                "prices are very hard to predict."
            )

    with st.expander("See the forecast numbers"):
        st.dataframe(fc.round(2))


# ---------------- Tab 2: watchlist, refreshes every 30 seconds ----------------
def colour(value):
    return "color: #4ade80" if value > 0 else "color: #f87171" if value < 0 else ""


@st.fragment(run_every=30)
def watchlist_panel():
    table = get_watchlist()  # ONE request for every asset
    if table.empty:
        st.info("Waiting for prices from Yahoo Finance...")
        return
    styled = (
        table.style
        .format({"Price": "{:,.2f}", "Change": "{:+,.2f}", "Change %": "{:+.2f}%"})
        .map(colour, subset=["Change", "Change %"])
    )
    st.dataframe(styled, hide_index=True, height=(len(table) + 1) * 35 + 3)
    st.caption(
        f"Updated {datetime.now().strftime('%H:%M:%S')}. Refreshes every 30 seconds using one combined request. "
        "Prices are in each asset's own currency (.NS shares are in INR). Change is compared with the previous day's close."
    )


# ---------------- Tab 3: news sentiment ----------------
def show_news(df, symbol, label):
    query = f"{label} {'crypto' if symbol.endswith('-USD') else 'stock'}"
    headlines = get_headlines(query)
    if st.checkbox("Remove duplicate and off-topic headlines", value=True):
        total = len(headlines)
        headlines = clean_headlines(headlines, symbol)
        st.caption(f"Removed {total - len(headlines)} of {total} headlines.")
    if headlines.empty:
        st.info(f"No headlines found for '{query}' right now. Try another asset, or try again in a few minutes.")
        return

    average = headlines["Score"].mean()
    mood = "Positive 🟢" if average >= 0.05 else "Negative 🔴" if average <= -0.05 else "Neutral ⚪"
    a, b, c = st.columns(3)
    a.metric("Average sentiment (last 30 days)", f"{average:+.2f}")
    b.metric("Overall mood", mood)
    c.metric("Headlines scored", len(headlines))
    st.caption("Each headline is scored by VADER from -1 (very negative) to +1 (very positive).")

    daily = sentiment_vs_returns(headlines, df["Close"])
    if daily.empty:
        st.info("Not enough overlapping days to compare with prices.")
    else:
        left, right = st.columns(2)
        bars = go.Figure(go.Bar(x=daily.index, y=daily["Sentiment"],
                                marker_color=["#4ade80" if s >= 0 else "#f87171" for s in daily["Sentiment"]]))
        bars.update_layout(template="plotly_dark", height=320, title="Average sentiment per day", margin=dict(l=0, r=0, t=40, b=0))
        left.plotly_chart(bars)

        dots = go.Figure(go.Scatter(x=daily["Sentiment"], y=daily["Return %"], mode="markers", marker=dict(color="#bb86fc", size=9)))
        if len(daily) >= 3:
            slope, intercept = np.polyfit(daily["Sentiment"], daily["Return %"], 1)
            xs = np.array([daily["Sentiment"].min(), daily["Sentiment"].max()])
            dots.add_trace(go.Scatter(x=xs, y=slope * xs + intercept, mode="lines", line=dict(color="#f2c94c", dash="dash")))
        dots.update_layout(template="plotly_dark", height=320, showlegend=False, title="Sentiment vs same-day price change (%)",
                           xaxis_title="Sentiment", yaxis_title="Price change %", margin=dict(l=0, r=0, t=40, b=0))
        right.plotly_chart(dots)

        st.subheader("Does sentiment line up with price moves?")
        same, nxt = correlation(daily, "Return %"), correlation(daily, "Next-day return %")
        if same is None:
            st.write("There are too few days of news to measure this reliably. Try a busier asset like BTC-USD or AAPL.")
        else:
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Same-day link (r)", f"{same['r']:+.2f}")
            m2.metric("Chance it is luck (p)", f"{same['p']:.2f}")
            m3.metric("Next-day link (r)", f"{nxt['r']:+.2f}" if nxt else "n/a")
            m4.metric("Days compared", same["n"])
            if same["p"] < 0.05 and abs(same["r"]) >= 0.3:
                st.success("In this window, sentiment and same-day price change moved together noticeably. That does not mean news causes the move: prices may simply be driving the headlines.")
            else:
                st.info("No reliable link found in this window. That is common: headlines often react to price moves, or the sample is too small.")
        if same is not None:
            explain("p-value", f"Here p is {same['p']:.2f}, based on {same['n']} days. If sentiment and price had no real link, a pattern at least this strong would still appear about {same['p'] * 100:.0f}% of the time. Below 0.05 is the usual cut-off. It does not show that news moves the price.")
        st.caption("r goes from -1 to +1 (0 means no link). A p below 0.05 means the pattern is unlikely to be pure luck. With only a few weeks of data, treat every result as a hint, not proof.")

    st.subheader("Latest headlines")
    st.dataframe(
        headlines.head(15)[["Date", "Headline", "Score", "Link"]],
        hide_index=True,
        column_config={"Link": st.column_config.LinkColumn("Link", display_text="Open"),
                       "Date": st.column_config.DatetimeColumn("Date", format="DD MMM, HH:mm"),
                       "Score": st.column_config.NumberColumn("Score", format="%+.2f")},
    )


# ---------------- Tab 4: what if I had invested? ----------------
def show_calculator(symbol, label):
    df = get_history(symbol, "5y")  # independent of the History setting
    currency = get_currency(symbol)
    if df.empty or not currency:
        st.info("Could not load the data for this calculation. Try again shortly.")
        return

    first, last = df.index[0].date(), df.index[-1].date()
    a, b = st.columns(2, border=True)
    amount = a.number_input("Amount invested (₹)", min_value=100, value=10000, step=500)
    default = max(first, (df.index[-1] - pd.DateOffset(years=1)).date())
    buy_date = b.date_input("Invested on", value=default, min_value=first, max_value=last, key=f"buy_{symbol}")

    fx = None
    if currency != "INR":
        pence = currency == "GBp"  # London shares are quoted in pence
        rates = get_history(f"{'GBP' if pence else currency}INR=X", "10y")
        if rates.empty:
            st.info(f"No exchange rate found for {currency} right now.")
            return
        fx = rates["Close"] / 100 if pence else rates["Close"]

    value = investment_value(df["Close"], amount, buy_date, fx)
    if value.empty:
        st.info("No prices on or after that date.")
        return
    now = value.iloc[-1]
    c1, c2 = st.columns(2, border=True)
    c1.metric(f"Value of {label} today", f"₹{now:,.0f}", f"{(now / amount - 1) * 100:+.1f}%")
    c2.metric("Profit or loss", f"{'-' if now < amount else '+'}₹{abs(now - amount):,.0f}")
    fig = go.Figure(go.Scatter(x=value.index, y=value, line=dict(color="#4ade80")))
    fig.add_hline(y=amount, line_dash="dash", line_color="#f2c94c")
    fig.update_layout(template="plotly_dark", height=350, margin=dict(l=0, r=0, t=10, b=0))
    st.plotly_chart(fig)
    st.caption("Includes exchange-rate changes. Ignores fees and taxes. Past results say nothing about future returns.")


# ---------------- Put the page together ----------------
live_panel(symbol, page == PAGES[0] and st.session_state.get("show_live", True))
history = get_history(symbol, period)

if page == PAGES[0]:
    if history.empty:
        st.error(f"No data found for '{symbol}'. Check the symbol on finance.yahoo.com.")
    else:
        show_chart(history, symbol, horizon)
elif page == PAGES[1]:
    watchlist_panel()
elif page == PAGES[2]:
    if history.empty:
        st.info("Pick a valid symbol first.")
    else:
        show_news(history, symbol, label)
elif page == PAGES[3]:
    show_calculator(symbol, label)
elif page == PAGES[4]:
    show_twins(symbol)
else:
    show_ask(st.session_state["user"])
