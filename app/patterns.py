import pandas as pd

def is_bullish_engulfing(df: pd.DataFrame, idx: int) -> bool:
    if idx < 1: return False
    o1, c1 = df['open'].iloc[idx-1], df['close'].iloc[idx-1]
    o2, c2 = df['open'].iloc[idx], df['close'].iloc[idx]
    prev_body_low, prev_body_high = sorted([o1, c1])
    curr_body_low, curr_body_high = sorted([o2, c2])
    return (c1 < o1) and (c2 > o2) and (curr_body_low <= prev_body_low) and (curr_body_high >= prev_body_high)

def is_bearish_engulfing(df: pd.DataFrame, idx: int) -> bool:
    if idx < 1: return False
    o1, c1 = df['open'].iloc[idx-1], df['close'].iloc[idx-1]
    o2, c2 = df['open'].iloc[idx], df['close'].iloc[idx]
    prev_body_low, prev_body_high = sorted([o1, c1])
    curr_body_low, curr_body_high = sorted([o2, c2])
    return (c1 > o1) and (c2 < o2) and (curr_body_low <= prev_body_low) and (curr_body_high >= prev_body_high)
