"""Forecasting helpers: an ARIMA forecast with a range, plus an honest backtest."""
import numpy as np
import pandas as pd
from statsmodels.tsa.arima.model import ARIMA

# ARIMA(p, d, q): p = how many past days it looks at, d = how many times it
# removes the trend (differencing), q = how many past errors it learns from.
ORDER = (1, 1, 1)


def _fit_forecast(values, steps):
    """Train ARIMA on past prices and predict `steps` days, with a 95% range."""
    fitted = ARIMA(values, order=ORDER).fit()
    result = fitted.get_forecast(steps=steps)
    return np.asarray(result.predicted_mean), np.asarray(result.conf_int(alpha=0.05))


def make_forecast(close: pd.Series, days: int, freq: str) -> pd.DataFrame:
    """freq is 'D' for crypto (trades every day) or 'B' for stocks (weekdays only)."""
    close = close.dropna()
    if len(close) < 60:
        raise ValueError("Need at least 60 days of price history to forecast.")
    mean, ci = _fit_forecast(close.to_numpy(), days)
    dates = pd.date_range(close.index[-1] + pd.Timedelta(days=1), periods=days, freq=freq)
    return pd.DataFrame({"forecast": mean, "lower": ci[:, 0], "upper": ci[:, 1]}, index=dates)


def backtest(close: pd.Series, test_days: int = 30):
    """Hide the last 30 days, forecast them, then compare with what really happened."""
    close = close.dropna()
    if len(close) < 60 + test_days:
        return None
    train, test = close.iloc[:-test_days], close.iloc[-test_days:]
    mean, ci = _fit_forecast(train.to_numpy(), test_days)
    actual = test.to_numpy()
    return {
        "arima_mae": float(np.mean(np.abs(mean - actual))),               # average miss of ARIMA
        "naive_mae": float(np.mean(np.abs(train.iloc[-1] - actual))),     # "tomorrow = today" guess
        "coverage": float(np.mean((actual >= ci[:, 0]) & (actual <= ci[:, 1])) * 100),
    }
