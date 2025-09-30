from dataclasses import dataclass
import pandas as pd
from .indicators import ema, rsi, atr, dmi_adx, bollinger, donchian, zscore
from .patterns import is_bullish_engulfing, is_bearish_engulfing

@dataclass
class SignalConfig:
    rsi_long_min: float = 35
    rsi_long_max: float = 45
    rsi_short_min: float = 55
    rsi_short_max: float = 65
    adx_trend_min: float = 25
    adx_range_max: float = 20
    near_pct: float = 0.002
    vol_z_min_1h: float = 1.0
    vol_z_min_4h: float = 0.0
    atr_period_1h: int = 14
    atr_sl_mult: float = 1.5
    atr_tp_mult: float = 3.0
    chan_n: int = 22
    chan_k: float = 3.0
    trail_mode: str = "both"  # both|atr|donchian

def bias_daily(df_1d: pd.DataFrame) -> str:
    e = ema(df_1d['close'], 200)
    last_close = df_1d['close'].iloc[-1]
    last_ema = e.iloc[-1]
    if abs(last_close - last_ema) / last_ema < 0.01:
        return "NEUTRAL"
    return "LONG" if last_close > last_ema else "SHORT"

def setup_4h(df_4h: pd.DataFrame, bias: str, cfg: SignalConfig) -> bool:
    r = rsi(df_4h['close'], 14).iloc[-1]
    low_bb, mid_bb, up_bb = bollinger(df_4h['close'], 20, 2.0)
    low_dc, mid_dc, up_dc = donchian(df_4h['high'], df_4h['low'], 20)
    _, _, adx = dmi_adx(df_4h['high'], df_4h['low'], df_4h['close'], 14)

    c = df_4h['close'].iloc[-1]
    bb_mid, bb_low, bb_up = mid_bb.iloc[-1], low_bb.iloc[-1], up_bb.iloc[-1]
    dc_low, dc_up = low_dc.iloc[-1], up_dc.iloc[-1]
    adx_v = adx.iloc[-1]
    vol_z = zscore(df_4h['volume'], 20).iloc[-1]

    if bias == "LONG" and not (cfg.rsi_long_min <= r <= cfg.rsi_long_max):
        return False
    if bias == "SHORT" and not (cfg.rsi_short_min <= r <= cfg.rsi_short_max):
        return False

    e = cfg.near_pct * c
    if adx_v >= cfg.adx_trend_min:
        if bias == "LONG" and not (c >= bb_mid): return False
        if bias == "SHORT" and not (c <= bb_mid): return False
    elif adx_v <= cfg.adx_range_max:
        if bias == "LONG" and not (c <= min(bb_low + e, dc_low + e)): return False
        if bias == "SHORT" and not (c >= max(bb_up - e, dc_up - e)): return False
    else:
        if abs(c - bb_mid) > 0.5 * (bb_up - bb_mid): return False

    if cfg.vol_z_min_4h > 0.0 and vol_z < cfg.vol_z_min_4h:
        return False
    return True

def trigger_1h(df_1h: pd.DataFrame, bias: str, cfg: SignalConfig) -> bool:
    idx = len(df_1h) - 1
    if idx < 1: return False
    ok = is_bullish_engulfing(df_1h, idx) if bias == "LONG" else is_bearish_engulfing(df_1h, idx)
    if not ok: return False
    vol_z = zscore(df_1h['volume'], 20).iloc[-1]
    return vol_z >= cfg.vol_z_min_1h

def compute_context_4h(df_4h: pd.DataFrame):
    r = rsi(df_4h['close'], 14).iloc[-1]
    _, _, adx = dmi_adx(df_4h['high'], df_4h['low'], df_4h['close'], 14)
    return float(r), float(adx.iloc[-1])

def compute_volz_1h(df_1h: pd.DataFrame) -> float:
    return float(zscore(df_1h['volume'], 20).iloc[-1])

def atr_sl_tp_1h(df_1h: pd.DataFrame, side: str, cfg: SignalConfig):
    a = atr(df_1h['high'], df_1h['low'], df_1h['close'], cfg.atr_period_1h).iloc[-1]
    price = df_1h['close'].iloc[-1]
    if side == "LONG":
        sl = price - cfg.atr_sl_mult * a
        tp = price + cfg.atr_tp_mult * a
    else:
        sl = price + cfg.atr_sl_mult * a
        tp = price - cfg.atr_tp_mult * a
    return float(price), float(sl), float(tp), float(a)

def trailing_levels_1h(df_1h: pd.DataFrame, side: str, cfg: SignalConfig):
    a = atr(df_1h['high'], df_1h['low'], df_1h['close'], cfg.atr_period_1h)
    if side == "LONG":
        hhv = df_1h['high'].rolling(cfg.chan_n).max().iloc[-1]
        trail_atr = hhv - cfg.chan_k * a.iloc[-1]
    else:
        llv = df_1h['low'].rolling(cfg.chan_n).min().iloc[-1]
        trail_atr = llv + cfg.chan_k * a.iloc[-1]
    low_dc, mid_dc, up_dc = donchian(df_1h['high'], df_1h['low'], cfg.chan_n)
    trail_don = float(low_dc.iloc[-1]) if side == "LONG" else float(up_dc.iloc[-1])
    return float(trail_atr), float(trail_don)
