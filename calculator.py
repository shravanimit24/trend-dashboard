"""'What if I had invested?' calculator."""
import pandas as pd


def investment_value(close: pd.Series, amount: float, buy_date, fx: pd.Series = None) -> pd.Series:
    """Daily value in INR of `amount` rupees invested on buy_date.

    fx is the price of 1 unit of the asset's currency in INR (None for INR assets).
    If the market was closed on buy_date, we buy on the next trading day.
    """
    prices = close.dropna()
    if fx is not None:
        rates = fx.dropna().reindex(prices.index, method="ffill")
        prices = (prices * rates).dropna()
    prices = prices[prices.index >= pd.Timestamp(buy_date)]
    if prices.empty:
        return prices
    return amount * prices / prices.iloc[0]
