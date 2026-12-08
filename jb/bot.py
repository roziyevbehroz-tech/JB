"""Telegram bilan ishlaydigan asosiy sikl (Telethon, shaxsiy akkaunt).

Ishga tushirish:  python -m jb.bot
Boshqaruv — o'zingizning "Saved Messages" chatingizda:
  .mode off|draft|auto   .status   .send <id> [yangi matn]   .skip <id>
"""
from __future__ import annotations

import asyncio
import random
import time

from telethon import TelegramClient, events
from telethon.sessions import StringSession

from . import policy
from .config import Config, load_config, matches
from .llm import LLM
from .store import MODES, Store
from .api import start_api
from .style import build_context_block, generate_reply, wants_escalation
from .triage import triage_message


async def _history(client: TelegramClient, chat_id: int, limit: int, my_id: int) -> list[tuple[bool, str]]:
    msgs = await client.get_messages(chat_id, limit=limit)
    return [(m.sender_id == my_id, m.message) for m in reversed(msgs) if m.message]


class JB:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.store = Store(cfg.db_path)
        self.llm = LLM(cfg.anthropic_api_key, cfg.model)
        self.client: TelegramClient | None = None
        self.me = None
        self._bot_sent: set[tuple[int, int]] = set()  # o'zimiz yuborgan xabarlar (owner yozgani bilan aralashmasin)

    # --- yordamchilar ------------------------------------------------------
    def _s(self, name: str) -> int:
        """Sozlama: ilovadan o'zgartirilgan bo'lsa o'sha, aks holda .env dagi qiymat."""
        return self.store.get_setting(name, getattr(self.cfg, name))

    async def _send(self, chat, text: str):
        msg = await self.client.send_message(chat, text)
        self._bot_sent.add((msg.chat_id, msg.id))
        return msg

    async def notify_owner(self, text: str) -> None:
        await self._send("me", text)

    async def _typing_pause(self, chat_id: int, text: str) -> None:
        delay = random.uniform(self.cfg.reply_delay_min, self.cfg.reply_delay_max)
        delay += min(len(text) * 0.04, 6)
        async with self.client.action(chat_id, "typing"):
            await asyncio.sleep(delay)

    async def _deliver(self, chat_id: int, text: str) -> None:
        now = time.time()
        final, disclosed = policy.finalize_text(
            text,
            disclosure=self.cfg.disclosure,
            marker=self.cfg.marker,
            disclosure_text=self.cfg.disclosure_text,
            already_disclosed=self.store.was_disclosed(chat_id, now, self._s("window_min")),
        )
        try:  # odamdek: avval o'qiydi (✓✓), keyin yozadi
            await self.client.send_read_acknowledge(chat_id)
        except Exception as exc:
            print(f"O'qildi belgisi qo'yilmadi: {exc!r}")
        await self._typing_pause(chat_id, final)
        await self._send(chat_id, final)
        self.store.record_auto_reply(chat_id, now, self._s("window_min"), disclosed)

    # --- Saved Messages buyruqlari ----------------------------------------
    async def handle_command(self, text: str) -> None:
        parts = text.strip().split(maxsplit=2)
        cmd = parts[0].lower()
        if cmd == ".mode" and len(parts) >= 2 and parts[1] in MODES:
            self.store.set_mode(parts[1])
            await self.notify_owner(f"✅ Rejim: {parts[1]}")
        elif cmd == ".status":
            await self.notify_owner(
                f"ℹ️ Rejim: {self.store.get_mode(self.cfg.default_mode)}\n"
                f"Bir suhbatda maks. avto-javob: {self._s('max_auto_turns')} / {self._s('window_min')} daq."
            )
        elif cmd in (".send", ".skip") and len(parts) >= 2 and parts[1].isdigit():
            row = self.store.get_pending(int(parts[1]))
            if not row:
                await self.notify_owner("❌ Bunday ochiq qoralama topilmadi.")
                return
            if cmd == ".skip":
                self.store.set_pending_status(row["id"], "skipped")
                await self.notify_owner(f"⏭ #{row['id']} o'tkazib yuborildi.")
                return
            final = parts[2] if len(parts) == 3 else row["draft"]
            await self._deliver(row["chat_id"], final)
            self.store.set_pending_status(row["id"], "sent")
            await self.notify_owner(f"📤 #{row['id']} yuborildi ({row['sender']}ga).")
        else:
            await self.notify_owner("Buyruqlar: .mode off|draft|auto · .status · .send <id> [matn] · .skip <id>")

    # --- kelgan xabar ------------------------------------------------------
    async def on_message(self, event) -> None:
        msg = event.message
        if not event.is_private:
            return

        if msg.out:
            key = (msg.chat_id, msg.id)
            if key in self._bot_sent:
                self._bot_sent.discard(key)
                return
            if msg.chat_id == self.me.id:
                if (msg.message or "").startswith("."):
                    await self.handle_command(msg.message)
                return
            if not policy.is_owner_written(msg):
                print(f"[chiquvchi xizmat xabari, e'tiborsiz] chat {msg.chat_id}: {type(getattr(msg, 'action', None)).__name__}")
                return
            self.store.note_owner_activity(msg.chat_id, time.time())  # Behruz o'zi yozdi — bot jim
            print(f"[egasi o'zi yozdi] chat {msg.chat_id} — bot {self._s('takeover_min')} daq. jim")
            return

        sender = await event.get_sender()
        if sender is None or getattr(sender, "bot", False) or sender.id == 777000:
            return
        if matches(self.cfg.ignore, sender.id, getattr(sender, "username", None)):
            return

        chat_id = msg.chat_id
        name = sender.first_name or sender.username or "Noma'lum"
        text = msg.message or ""
        now = time.time()
        mode = self.store.get_mode(self.cfg.default_mode)
        if mode == "off":
            return
        contact = self.store.touch_contact(sender.id, name, getattr(sender, "username", None) or "", now)

        history = await _history(self.client, chat_id, self.cfg.history_limit, self.me.id)
        if history and history[-1] == (False, text):
            history = history[:-1]

        is_vip = matches(self.cfg.vip, sender.id, getattr(sender, "username", None))
        if not contact["auto_reply"]:  # ilovada "bot javob bermasin" deb belgilangan
            is_vip = True
        tri = await triage_message(self.llm, self.cfg, text, history, is_vip=is_vip, has_media=bool(msg.media))

        action = policy.decide_action(
            mode,
            tri.level,
            owner_active=self.store.owner_active(chat_id, now, self._s("takeover_min")),
            turns_exhausted=self.store.turns_exhausted(chat_id, now, self._s("window_min"), self._s("max_auto_turns")),
            holding_reply=self.cfg.holding_reply,
        )
        print(f"[{name}] {tri.level} ({tri.reason}) -> {action}")
        self.store.log_activity(now, sender.id, name, tri.level, action, tri.reason)

        link = f"tg://user?id={sender.id}"
        preview = text[:300] + ("…" if len(text) > 300 else "") or "(matnsiz xabar)"

        if action == policy.IGNORE:
            return
        if action in (policy.NOTIFY, policy.NOTIFY_HOLD):
            await self.notify_owner(f"🔔 {name} yozdi — {tri.reason}\n«{preview}»\n{link}")
            if action == policy.NOTIFY_HOLD:
                await self._deliver(chat_id, self.cfg.holding_text)
            return
        if action == policy.NOTIFY_LIMIT:
            await self.notify_owner(f"💬 {name} bilan suhbat uzayib ketdi, o'zingiz davom ettiring.\n«{preview}»\n{link}")
            return

        # routine → javob tayyorlaymiz
        status, _ = self.store.get_status(now)
        reply = await generate_reply(
            self.llm, self.cfg, history=history, incoming=text, sender=name,
            about=self.store.get_about(), context=build_context_block(dict(contact), status),
        )
        if not reply or wants_escalation(reply):
            await self.notify_owner(f"🔔 {name}: bot javob bera olmadi (fakt/qaror kerak)\n«{preview}»\n{link}")
            return

        if action == policy.DRAFT:
            pid = self.store.add_pending(chat_id, name, text, reply, now)
            await self.notify_owner(
                f"📝 Qoralama #{pid} — {name}\n«{preview}»\n→ {reply}\n\n"
                f".send {pid}  yoki  .send {pid} <o'z matningiz>  yoki  .skip {pid}"
            )
            return
        await self._deliver(chat_id, reply)

    # --- yurgizish ---------------------------------------------------------
    async def run(self) -> None:
        cfg = self.cfg
        if not cfg.session_path.exists():
            raise SystemExit("Session yo'q. Avval:  python -m jb.login")
        session = StringSession(cfg.session_path.read_text().strip())
        self.client = TelegramClient(session, cfg.api_id, cfg.api_hash, connection_retries=5)
        await self.client.connect()
        self.me = await self.client.get_me()
        print(f"Ulandi: {self.me.first_name} · rejim: {self.store.get_mode(cfg.default_mode)}")
        self.client.add_event_handler(self._safe(self.on_message), events.NewMessage())
        await start_api(self.store, cfg)
        await self.client.run_until_disconnected()

    def _safe(self, fn):
        async def wrapper(event):
            try:
                await fn(event)
            except Exception as exc:  # bot hech qachon yiqilmasin
                print(f"Xatolik: {exc!r}")
        return wrapper


def main() -> None:
    asyncio.run(JB(load_config()).run())


if __name__ == "__main__":
    main()
