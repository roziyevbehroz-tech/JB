"""Bir martalik kirish: telefon raqam + Telegram kodi (+ 2FA parol).

Session faylga (data/session.txt, faqat egasi o'qiy oladi) yoziladi.
U akkauntga TO'LIQ kirish beradi — hech kimga bermang, git'ga qo'shmang.

Ishga tushirish:  python -m jb.login
"""
from __future__ import annotations

import asyncio
import os

from telethon import TelegramClient
from telethon.sessions import StringSession

from .config import load_config


async def main() -> None:
    cfg = load_config()
    if not cfg.api_id or not cfg.api_hash:
        raise SystemExit("TELEGRAM_API_ID / TELEGRAM_API_HASH kerak (my.telegram.org/apps) → .env")
    client = TelegramClient(StringSession(), cfg.api_id, cfg.api_hash)
    await client.start()  # telefon, kod va parolni terminalda o'zi so'raydi
    cfg.session_path.parent.mkdir(parents=True, exist_ok=True)
    cfg.session_path.write_text(client.session.save())
    os.chmod(cfg.session_path, 0o600)
    me = await client.get_me()
    print(f"✅ Kirdingiz: {me.first_name}. Session: {cfg.session_path}")
    await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
