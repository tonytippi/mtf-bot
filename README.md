# MTF Telegram Signal Bot — PRO

Nâng cấp tool phát tín hiệu Telegram theo **1D → 4H → 1H**:
- **ADX(14), ATR(14)** lọc điều kiện thị trường.
- **Bollinger(20,2), Donchian(20)** làm vùng S/R động.
- **Volume Z-score** xác nhận dòng tiền.
- **ATR-based SL/TP + Trailing Stop (Chandelier & Donchian)** và **exit alert**.

## Logic mặc định
- **1D (bias)**: EMA200 (Neutral nếu cách EMA200 < 1%).
- **4H (setup)**:
  - RSI(14): Long trong [35,45], Short trong [55,65].
  - ADX(14): 
    - ≥ `ADX_TREND_MIN` ⇒ thuận trend + Close cùng phía BB.mid.
    - ≤ `ADX_RANGE_MAX` ⇒ mean-revert + Close gần biên BB/DC (±`NEAR_PCT`).
- **1H (trigger)**: Engulfing cùng hướng + `VolZ >= VOL_Z_MIN_1H`.
- **Khi vào lệnh**: tính `SL = 1.5×ATR(14)`, `TP = 3×ATR(14)` trên 1H; đặt **trailing** theo **Chandelier** và **Donchian** (ratchet). Gửi **exit alert** khi chạm SL/TP/trail.

## ENV
- Telegram: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`
- Poll: `POLL_SECONDS` (mặc định 300)
- Symbols: `SYMBOLS=BTCUSDT,ETHUSDT,APTUSDT`
- RSI bands: `RSI_LONG_MIN/RSI_LONG_MAX/RSI_SHORT_MIN/RSI_SHORT_MAX`
- ADX: `ADX_TREND_MIN` (25), `ADX_RANGE_MAX` (20)
- NEAR: `NEAR_PCT` (0.002 = 0.2%)
- Volume: `VOL_Z_MIN_1H` (1.0), `VOL_Z_MIN_4H` (0.0)
- ATR: `ATR_PERIOD_1H` (14), `ATR_SL_MULT` (1.5), `ATR_TP_MULT` (3.0)
- Chandelier: `CHAN_N` (22), `CHAN_K` (3.0)
- Trail mode: `TRAIL_MODE=both|atr|donchian` (mặc định both)

## Chạy
```bash
pip install -r requirements.txt
cp .env.example .env  # điền token/chat id
python -m app.main
# hoặc Docker
docker compose up --build
```

## Lưu ý
Tool **chỉ gửi tín hiệu/exit alert**, không đặt lệnh.
