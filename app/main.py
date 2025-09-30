import os, time, json, logging, yaml
from pathlib import Path
from typing import Dict, Any
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

from .data import fetch_klines
from .signal import (SignalConfig, bias_daily, setup_4h, trigger_1h,
                     compute_context_4h, compute_volz_1h,
                     atr_sl_tp_1h, trailing_levels_1h)
from .telegram_client import send_message

logging.basicConfig(level=getattr(logging, os.getenv("LOG_LEVEL", "INFO")))
logger = logging.getLogger("mtf-bot-pro")

STATE_FILE = Path("/app/state.json") if Path("/app").exists() else Path("./state.json")

def load_config() -> dict:
    cfg = {}
    if Path("config.yaml").exists():
        with open("config.yaml", "r", encoding="utf-8") as f:
            cfg = yaml.safe_load(f) or {}
    if os.getenv("SYMBOLS"):
        cfg["symbols"] = [s.strip().upper() for s in os.getenv("SYMBOLS").split(",") if s.strip()]
    cfg["poll_seconds"] = int(os.getenv("POLL_SECONDS", cfg.get("poll_seconds", 300)))

    cfg.setdefault("rsi", {})
    cfg["rsi"]["long_min"] = float(os.getenv("RSI_LONG_MIN", cfg["rsi"].get("long_min", 35)))
    cfg["rsi"]["long_max"] = float(os.getenv("RSI_LONG_MAX", cfg["rsi"].get("long_max", 45)))
    cfg["rsi"]["short_min"] = float(os.getenv("RSI_SHORT_MIN", cfg["rsi"].get("short_min", 55)))
    cfg["rsi"]["short_max"] = float(os.getenv("RSI_SHORT_MAX", cfg["rsi"].get("short_max", 65)))

    cfg.setdefault("adx", {})
    cfg["adx"]["trend_min"] = float(os.getenv("ADX_TREND_MIN", cfg["adx"].get("trend_min", 25)))
    cfg["adx"]["range_max"] = float(os.getenv("ADX_RANGE_MAX", cfg["adx"].get("range_max", 20)))

    cfg["near_pct"] = float(os.getenv("NEAR_PCT", cfg.get("near_pct", 0.002)))

    cfg.setdefault("volume", {})
    cfg["volume"]["z1h_min"] = float(os.getenv("VOL_Z_MIN_1H", cfg["volume"].get("z1h_min", 1.0)))
    cfg["volume"]["z4h_min"] = float(os.getenv("VOL_Z_MIN_4H", cfg["volume"].get("z4h_min", 0.0)))

    cfg.setdefault("atr", {})
    cfg["atr"]["period_1h"] = int(os.getenv("ATR_PERIOD_1H", cfg["atr"].get("period_1h", 14)))
    cfg["atr"]["sl_mult"]   = float(os.getenv("ATR_SL_MULT", cfg["atr"].get("sl_mult", 1.5)))
    cfg["atr"]["tp_mult"]   = float(os.getenv("ATR_TP_MULT", cfg["atr"].get("tp_mult", 3.0)))

    cfg.setdefault("chandelier", {})
    cfg["chandelier"]["n"]  = int(os.getenv("CHAN_N", cfg["chandelier"].get("n", 22)))
    cfg["chandelier"]["k"]  = float(os.getenv("CHAN_K", cfg["chandelier"].get("k", 3.0)))

    cfg["trail_mode"] = os.getenv("TRAIL_MODE", cfg.get("trail_mode", "both"))
    cfg.setdefault("symbols", ["BTCUSDT","ETHUSDT","APTUSDT"])
    return cfg

def load_state() -> Dict[str, Any]:
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text())
        except Exception:
            return {}
    return {}

def save_state(state: Dict[str, Any]):
    STATE_FILE.write_text(json.dumps(state))

def place_signal(symbol: str, side: str, df_1h, state, cfg_obj: SignalConfig):
    price, sl, tp, atr_v = atr_sl_tp_1h(df_1h, side, cfg_obj)
    tr_atr, tr_don = trailing_levels_1h(df_1h, side, cfg_obj)
    position = {
        "open": True, "side": side, "entry": price, "sl": sl, "tp": tp, "atr": atr_v,
        "trail": {"atr": tr_atr, "donchian": tr_don}, "trail_mode": cfg_obj.trail_mode,
        "last_ts": str(df_1h.index[-1].value)
    }
    state.setdefault("positions", {})[symbol] = position
    return position

def send_entry_message(symbol, side, price, rsi4h, adx4h, atr1h, sl, tp, tr_atr, tr_don):
    direction = "BUY \u2705" if side == "LONG" else "SELL \u274C"
    msg = (
        f"*{symbol}* — {direction}\n"
        f"Entry(1H): `{price:.4f}` | SL=`{sl:.4f}` | TP=`{tp:.4f}`\n"
        f"Trail ATR/Donchian: `{tr_atr:.4f}` / `{tr_don:.4f}`\n"
        f"4H: RSI14=`{rsi4h:.2f}`, ADX14=`{adx4h:.2f}`\n"
        f"#1D #4H #1H #ATR #Chandelier #Donchian"
    )
    send_message(msg)

def maybe_exit(symbol: str, df_1h, pos: Dict[str, Any]) -> str | None:
    close, high, low = df_1h['close'].iloc[-1], df_1h['high'].iloc[-1], df_1h['low'].iloc[-1]
    mode = pos.get("trail_mode", "both")
    t_atr, t_don = pos["trail"]["atr"], pos["trail"]["donchian"]
    eff = t_atr if mode=="atr" else t_don if mode=="donchian" else (max(t_atr,t_don) if pos["side"]=="LONG" else min(t_atr,t_don))
    if pos["side"] == "LONG":
        if low <= pos["sl"]:  return f"EXIT {symbol}: hit SL `{pos['sl']:.4f}` (entry `{pos['entry']:.4f}`)"
        if high >= pos["tp"]: return f"EXIT {symbol}: hit TP `{pos['tp']:.4f}` (entry `{pos['entry']:.4f}`)"
        if low <= eff:        return f"EXIT {symbol}: hit TRAIL `{eff:.4f}` (entry `{pos['entry']:.4f}`)"
    else:
        if high >= pos["sl"]: return f"EXIT {symbol}: hit SL `{pos['sl']:.4f}` (entry `{pos['entry']:.4f}`)"
        if low <= pos["tp"]:  return f"EXIT {symbol}: hit TP `{pos['tp']:.4f}` (entry `{pos['entry']:.4f}`)"
        if high >= eff:       return f"EXIT {symbol}: hit TRAIL `{eff:.4f}` (entry `{pos['entry']:.4f}`)"
    return None

def ratchet_trail(df_1h, pos: Dict[str, Any], cfg_obj: SignalConfig):
    from .signal import trailing_levels_1h
    tr_atr_new, tr_don_new = trailing_levels_1h(df_1h, pos["side"], cfg_obj)
    if pos["side"] == "LONG":
        pos["trail"]["atr"] = max(pos["trail"]["atr"], tr_atr_new)
        pos["trail"]["donchian"] = max(pos["trail"]["donchian"], tr_don_new)
    else:
        pos["trail"]["atr"] = min(pos["trail"]["atr"], tr_atr_new)
        pos["trail"]["donchian"] = min(pos["trail"]["donchian"], tr_don_new)

def check_symbol(symbol: str, cfg: SignalConfig, state: Dict[str, Any], cfg_dict: dict) -> None:
    df_1d = fetch_klines(symbol, "1d", 400)
    df_4h = fetch_klines(symbol, "4h", 500)
    df_1h = fetch_klines(symbol, "1h", 500)
    if len(df_1h)>=1: df_1h = df_1h.iloc[:-1]
    if len(df_4h)>=1: df_4h = df_4h.iloc[:-1]
    if len(df_1d)>=1: df_1d = df_1d.iloc[:-1]
    if len(df_1d)<210 or len(df_4h)<100 or len(df_1h)<50: return

    positions = state.setdefault("positions", {})
    pos = positions.get(symbol)
    if pos and pos.get("open"):
        exit_msg = maybe_exit(symbol, df_1h, pos)
        if exit_msg:
            send_message(exit_msg)
            pos["open"] = False
            positions[symbol] = pos
            return
        ratchet_trail(df_1h, pos, cfg)
        positions[symbol] = pos
        return

    bias = bias_daily(df_1d)
    if bias == "NEUTRAL": return
    if not setup_4h(df_4h, bias, cfg): return
    if not trigger_1h(df_1h, bias, cfg): return

    rsi4h, adx4h = compute_context_4h(df_4h)
    price, sl, tp, atr1h = atr_sl_tp_1h(df_1h, bias, cfg)
    tr_atr, tr_don = trailing_levels_1h(df_1h, bias, cfg)
    _ = place_signal(symbol, bias, df_1h, state, cfg)
    send_entry_message(symbol, bias, price, rsi4h, adx4h, atr1h, sl, tp, tr_atr, tr_don)

def main_loop():
    cfg_dict = load_config()
    cfg = SignalConfig(
        rsi_long_min=cfg_dict["rsi"]["long_min"],
        rsi_long_max=cfg_dict["rsi"]["long_max"],
        rsi_short_min=cfg_dict["rsi"]["short_min"],
        rsi_short_max=cfg_dict["rsi"]["short_max"],
        adx_trend_min=cfg_dict["adx"]["trend_min"],
        adx_range_max=cfg_dict["adx"]["range_max"],
        near_pct=cfg_dict["near_pct"],
        vol_z_min_1h=cfg_dict["volume"]["z1h_min"],
        vol_z_min_4h=cfg_dict["volume"]["z4h_min"],
        atr_period_1h=cfg_dict["atr"]["period_1h"],
        atr_sl_mult=cfg_dict["atr"]["sl_mult"],
        atr_tp_mult=cfg_dict["atr"]["tp_mult"],
        chan_n=cfg_dict["chandelier"]["n"],
        chan_k=cfg_dict["chandelier"]["k"],
        trail_mode=cfg_dict["trail_mode"]
    )
    symbols = cfg_dict["symbols"]
    poll_seconds = cfg_dict["poll_seconds"]

    logger.info("Starting PRO2 bot (ATR SL/TP + Trailing) symbols=%s poll=%s", symbols, poll_seconds)
    state = load_state()
    while True:
        try:
            for sym in symbols:
                try:
                    check_symbol(sym, cfg, state, cfg_dict)
                except Exception as e:
                    logger.exception("Error processing %s: %s", sym, e)
            save_state(state)
        except KeyboardInterrupt:
            break
        except Exception as e:
            logger.exception("Loop error: %s", e)
        time.sleep(poll_seconds)

if __name__ == "__main__":
    main_loop()
