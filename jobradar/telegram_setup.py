"""Finds your Telegram chat id.

1. Create a bot with @BotFather and put the token in .env as TELEGRAM_BOT_TOKEN.
2. Open your bot in Telegram and send it any message.
3. Run:  python -m jobradar.telegram_setup
"""
import os

import requests
from dotenv import load_dotenv

load_dotenv()
token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
if not token:
    raise SystemExit("Set TELEGRAM_BOT_TOKEN in .env first.")

updates = requests.get(f"https://api.telegram.org/bot{token}/getUpdates", timeout=30).json()
chats = {}
for u in updates.get("result", []):
    chat = (u.get("message") or u.get("channel_post") or {}).get("chat")
    if chat:
        chats[chat["id"]] = chat.get("username") or chat.get("title") or chat.get("first_name")

if not chats:
    raise SystemExit("No messages found. Send your bot a message in Telegram, then run this again.")
for chat_id, name in chats.items():
    print(f"TELEGRAM_CHAT_ID={chat_id}   ({name})")
