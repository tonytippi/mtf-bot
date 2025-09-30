import numpy as np
import pandas as pd

def ema(series: pd.Series, period: int) -> pd.Series:
    return series.ewm(span=period, adjust=False).mean()

def sma(series: pd.Series, period: int) -> pd.Series:
    return series.rolling(period).mean()

def rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    gain = (delta.where(delta > 0, 0.0)).rolling(period).mean()
    loss = (-delta.where(delta < 0, 0.0)).rolling(period).mean()
    rs = gain / loss.replace(0, np.nan)
    out = 100 - (100 / (1 + rs))
    return out.fillna(50)

def true_range(high: pd.Series, low: pd.Series, close: pd.Series) -> pd.Series:
    prev_close = close.shift(1)
    tr = pd.concat([
        high - low,
        (high - prev_close).abs(),
        (low - prev_close).abs()
    ], axis=1).max(axis=1)
    return tr

def atr(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.Series:
    tr = true_range(high, low, close)
    return tr.rolling(period).mean()

def dmi_adx(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14):
    up_move = high.diff()
    down_move = low.diff() * -1
    plus_dm = ((up_move > down_move) & (up_move > 0)) * up_move
    minus_dm = ((down_move > up_move) & (down_move > 0)) * down_move
    tr = true_range(high, low, close)
    tr_n = tr.rolling(period).sum()
    plus_di = 100 * (plus_dm.rolling(period).sum() / tr_n.replace(0, np.nan))
    minus_di = 100 * (minus_dm.rolling(period).sum() / tr_n.replace(0, np.nan))
    dx = ( (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan) ) * 100
    adx = dx.rolling(period).mean()
    return plus_di.fillna(0), minus_di.fillna(0), adx.fillna(0)

def bollinger(close: pd.Series, period: int = 20, stds: float = 2.0):
    mid = sma(close, period)
    std = close.rolling(period).std()
    upper = mid + stds * std
    lower = mid - stds * std
    return lower, mid, upper

def donchian(high: pd.Series, low: pd.Series, period: int = 20):
    upper = high.rolling(period).max()
    lower = low.rolling(period).min()
    mid = (upper + lower) / 2
    return lower, mid, upper

def zscore(series: pd.Series, period: int = 20):
    mean = series.rolling(period).mean()
    std = series.rolling(period).std()
    z = (series - mean) / std.replace(0, np.nan)
    return z.fillna(0)
