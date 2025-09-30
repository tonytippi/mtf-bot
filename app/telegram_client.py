import os
import requests

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

def send_message(text: str, parse_mode: str | None = "Markdown") -> None:
    if not BOT_TOKEN or not CHAT_ID:
        print("[WARN] Missing TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID")
        return
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = {"chat_id": CHAT_ID, "text": text, "parse_mode": parse_mode, "disable_web_page_preview": True}
    r = requests.post(url, json=payload, timeout=20)
    if not r.ok:
        print(f"[ERROR] Telegram send failed: {r.status_code} {r.text}")
