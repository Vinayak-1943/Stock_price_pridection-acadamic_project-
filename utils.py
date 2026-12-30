# utils.py - Stock data fetching and preprocessing utilities
import yfinance as yf
import numpy as np
import pandas as pd
import requests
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
    symbol = (ticker or "").strip().upper()
    if not symbol:
        return pd.DataFrame()
    try:
        df = yf.Ticker(symbol).history(period=period)

        if df is None or df.empty:
            return pd.DataFrame()

        df = df[["Open", "High", "Low", "Close", "Volume"]].dropna()
        return df

    except Exception as e:
        print("Error fetching stock:", e)
        return pd.DataFrame()


def fetch_current_price(ticker: str):
    """
    Reliably fetch the latest stock price with multiple fallbacks
    (works on weekends, holidays, and cloud IPs where period='1d' returns empty).
    Returns: (price: float | None, currency: str, error: str | None)
    """
    symbol = (ticker or "").strip().upper()
    if not symbol:
        return None, "", "Ticker symbol is empty."

    last_error = "No price data returned."
    currency = ""

    # 1) yfinance history (5d -> 1mo covers weekends/holidays)
    stock = yf.Ticker(symbol)
    for period in ("5d", "1mo"):
        try:
            hist = stock.history(period=period)
            if hist is not None and not hist.empty and "Close" in hist.columns:
                closes = hist["Close"].dropna()
                if not closes.empty:
                    try:
                        currency = getattr(stock.fast_info, "currency", "") or ""
                    except Exception:
                        currency = ""
                    return float(closes.iloc[-1]), currency, None
        except Exception as e:
            last_error = str(e)

    # 2) yfinance fast_info
    try:
        fi = stock.fast_info
        for attr in ("last_price", "regular_market_price", "previous_close"):
            val = getattr(fi, attr, None)
            if val is not None and float(val) > 0:
                currency = getattr(fi, "currency", "") or ""
                return float(val), currency, None
    except Exception as e:
        last_error = str(e)

    # 3) Direct Yahoo Finance chart endpoint (bypasses yfinance cookie/crumb issues on cloud hosts)
    for host in ("query1.finance.yahoo.com", "query2.finance.yahoo.com"):
        try:
            url = f"https://{host}/v8/finance/chart/{symbol}?range=5d&interval=1d"
            r = requests.get(
                url,
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"},
                timeout=10,
            )
            if r.status_code == 200:
                payload = r.json()
                results = (payload.get("chart") or {}).get("result") or []
                if results:
                    meta = results[0].get("meta") or {}
                    currency = meta.get("currency", "") or ""
                    price = meta.get("regularMarketPrice") or meta.get("chartPreviousClose")
                    if price is not None and float(price) > 0:
                        return float(price), currency, None
                    closes = (((results[0].get("indicators") or {}).get("quote") or [{}])[0]).get("close") or []
                    valid_closes = [c for c in closes if c is not None]
                    if valid_closes:
                        return float(valid_closes[-1]), currency, None
            else:
                last_error = f"Yahoo chart API HTTP {r.status_code}"
        except Exception as e:
            last_error = str(e)

    return None, "", last_error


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
