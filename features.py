"""Screens for History twins, Ask your dashboard and the explain buttons."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import yfinance as yf
from pymongo.errors import PyMongoError

from auth import get_users
from data import POPULAR, get_history
from insights import answer, history_twins


def explain(title: str, text: str):
    with st.popover(f"❓ Explain {title}"):
        st.write(text)


def show_twins(symbol: str):
    st.subheader("🕰️ History twins")
    df = get_history(symbol, "5y")
    recent, twins = history_twins(df["Close"]) if not df.empty else (None, [])
    if not twins:
        st.info("Not enough history for this asset.")
        return
    fig = go.Figure(go.Scatter(y=recent, name="Last 30 days", line=dict(width=4, color="#4ade80")))
    for t in twins:
        fig.add_trace(go.Scatter(y=t["path"], name=f"{t['start']:%b %Y}", line=dict(dash="dot")))
    fig.add_vline(x=29, line_dash="dash")
    fig.update_layout(template="plotly_dark", height=420, xaxis_title="Trading days", yaxis_title="Change from start %")
    st.plotly_chart(fig)
    for t in twins:
        st.write(f"**{t['start']:%d %b %Y} to {t['end']:%d %b %Y}:** over the next 30 days it moved {t['after']:+.1f}%.")
    st.caption("For curiosity, not prediction. A similar shape does not mean the same thing will happen again.")


@st.cache_data(ttl=600)
def year_of_closes() -> pd.DataFrame:
    return yf.download(list(POPULAR.values()), period="13mo", progress=False, auto_adjust=True)["Close"]


def show_ask(username: str):
    st.subheader("💬 Ask your dashboard")
    try:
        user = get_users().find_one({"username": username}) or {}
        mine = st.multiselect("My stocks", list(POPULAR.values()), default=user.get("watchlist", []))
        if mine != user.get("watchlist", []):
            get_users().update_one({"username": username}, {"$set": {"watchlist": mine}})
    except PyMongoError:
        st.warning("Cannot reach MongoDB, so your list cannot be saved.")
        mine = []
    question = st.text_input("Question", placeholder="Which of my stocks fell most this week?")
    st.caption("Understands rose or fell, today, week, month or year, and my, stocks, Indian or crypto.")
    if question:
        closes = year_of_closes()
        if closes.empty:
            st.info("Could not load prices. Try again shortly.")
            return
        text, table = answer(question, closes, mine)
        st.markdown(text)
        if table is not None:
            st.dataframe(table, hide_index=True)
