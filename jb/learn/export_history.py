"""O'zingiz yozgan xabarlarni Telegramdan lokal faylga yig'adi (uslub o'rganish uchun).

Faqat SIZNING MASHINANGIZDA ishlaydi va natija data/raw/ ga (git'ga kirmaydi) yoziladi.
- Faqat shaxsiy chatlar (odam bilan) — guruh, kanal, botlar o'tkazib yuboriladi.
- Chat ID'lari tasodifiy tuz bilan xeshlanadi; ismlar saqlanmaydi.
- Har bir sizning xabaringiz bilan birga undan oldingi suhbatdosh xabari (qisqartirilgan)
  kontekst sifatida saqlanadi — "nimaga nima deb javob berasiz"ni o'rganish uchun.

Ishga tushirish:
    python -m jb.learn.export_history --per-chat 1500 --exclude 12345,@username
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import secrets
from pathlib import Path

from telethon import TelegramClient
from telethon.sessions import StringSession

from ..config import DATA, load_config, matches

RAW_DIR = DATA / "raw"
CTX_MAX = 300
CTX_WINDOW_SEC = 15 * 60


def chat_hash(chat_id: int, salt: str) -> str:
    return hashlib.sha256(f"{salt}:{chat_id}".encode()).hexdigest()[:12]


def get_salt(raw_dir: Path = RAW_DIR) -> str:
    raw_dir.mkdir(parents=True, exist_ok=True)
    path = raw_dir / ".salt"
    if not path.exists():
        path.write_text(secrets.token_hex(16))
        os.chmod(path, 0o600)
    return path.read_text().strip()


def build_records(messages, my_id: int, chat: str) -> list[dict]:
    """messages: eskidan yangiga tartiblangan Telethon xabarlari."""
    records: list[dict] = []
    last_in_text, last_in_ts = "", 0.0
    for m in messages:
        text = (m.message or "").strip()
        if not text:
            continue
        ts = m.date.timestamp()
        if m.sender_id != my_id:
            last_in_text, last_in_ts = text, ts
            continue
        if m.fwd_from or text.startswith("."):  # forward va buyruqlar uslub emas
            continue
        ctx = ""
        if last_in_text and 0 <= ts - last_in_ts <= CTX_WINDOW_SEC:
            ctx = last_in_text[:CTX_MAX]
        records.append({"chat": chat, "ts": int(ts), "text": text, "ctx": ctx})
    return records


async def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--per-chat", type=int, default=1500, help="har bir chatdan nechta oxirgi xabar")
    ap.add_argument("--max-chats", type=int, default=300)
    ap.add_argument("--exclude", default="", help="vergul bilan: ID yoki @username (bular o'qilmaydi)")
    ap.add_argument("--out", type=Path, default=RAW_DIR / "messages.jsonl")
    args = ap.parse_args()

    cfg = load_config()
    if not cfg.session_path.exists():
        raise SystemExit("Session yo'q. Avval:  python -m jb.login")
    exclude = [e.strip() for e in args.exclude.split(",") if e.strip()]

    client = TelegramClient(StringSession(cfg.session_path.read_text().strip()), cfg.api_id, cfg.api_hash)
    await client.connect()
    me = await client.get_me()
    salt = get_salt(args.out.parent)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    total_chats = total_msgs = 0
    with args.out.open("w", encoding="utf-8") as fh:
        async for dialog in client.iter_dialogs(limit=args.max_chats):
            ent = dialog.entity
            if not dialog.is_user or getattr(ent, "bot", False) or getattr(ent, "is_self", False):
                continue
            if ent.id == 777000 or matches(exclude, ent.id, getattr(ent, "username", None)):
                continue
            msgs = [m async for m in client.iter_messages(ent, limit=args.per_chat)]
            msgs.reverse()
            recs = build_records(msgs, me.id, chat_hash(ent.id, salt))
            for r in recs:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
            if recs:
                total_chats += 1
                total_msgs += len(recs)
                print(f"  chat {total_chats}: {len(recs)} ta xabar")
    os.chmod(args.out, 0o600)
    await client.disconnect()
    print(f"\n✅ {total_msgs} ta xabar, {total_chats} ta chatdan → {args.out}")
    print("Keyingi qadam:  python -m jb.learn.build_profile")


if __name__ == "__main__":
    asyncio.run(main())
