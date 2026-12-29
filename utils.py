# utils.py - Stock data fetching and preprocessing utilities
import yfinance as yf
import numpy as np
import pandas as pd
from datetime import datetime, timedelta


class MinMaxScaler1D:
    def __init__(self):
        self.min = None
        self.max = None

    def fit(self, arr):
        self.min = float(np.min(arr))
        self.max = float(np.max(arr))

    def transform(self, arr):
        denom = (self.max - self.min) if (self.max - self.min) != 0 else 1e-8
        return (arr - self.min) / denom

    def inverse_transform(self, arr):
        denom = (self.max - self.min) if (self.max - self.min) != 0 else 1e-8
        return arr * denom + self.min


def fetch_stock_data(ticker: str, period="2y"):
    """
    Fetch stock data from yfinance.
    Returns a cleaned DataFrame containing OHLCV.
    """
    try:
        df = yf.Ticker(ticker).history(period=period)

        if df is None or df.empty:
            return pd.DataFrame()

        df = df[["Open", "High", "Low", "Close", "Volume"]].dropna()
        return df

    except Exception as e:
        print("Error fetching stock:", e)
        return pd.DataFrame()


def prepare_data(series: np.ndarray, seq_len: int = 60):
    """
    Converts stock close prices into sequences for LSTM.
    """
    X, y = [], []

    for i in range(len(series) - seq_len):
        X.append(series[i : i + seq_len])
        y.append(series[i + seq_len])

    X = np.array(X).reshape(-1, seq_len, 1)
    y = np.array(y)
    return X, y


def scale_data(arr, scaler=None):
    if scaler is None:
        scaler = MinMaxScaler1D()
        scaler.fit(arr)

    return scaler.transform(arr), scaler


def next_business_days(start_date, n):
    """
    Generate next n business days (Mon–Fri)
    """
    start = datetime.strptime(start_date, "%Y-%m-%d")
    days = []

    d = start
    while len(days) < n:
        d += timedelta(days=1)
        if d.weekday() < 5:   # Monday = 0, Friday = 4
            days.append(d.strftime("%Y-%m-%d"))

    return days
