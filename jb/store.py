"""SQLite holat: rejim, suhbat oynalari, tasdiq kutayotgan qoralamalar."""
from __future__ import annotations

import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS kv (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS chat_state (
    chat_id INTEGER PRIMARY KEY,
    window_start REAL NOT NULL DEFAULT 0,
    auto_turns INTEGER NOT NULL DEFAULT 0,
    disclosed INTEGER NOT NULL DEFAULT 0,
    owner_ts REAL NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS pending (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id INTEGER NOT NULL,
    sender TEXT NOT NULL,
    incoming TEXT NOT NULL,
    draft TEXT NOT NULL,
    created_ts REAL NOT NULL,
    status TEXT NOT NULL DEFAULT 'open'
);
CREATE TABLE IF NOT EXISTS contacts (
    user_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL DEFAULT '',
    username TEXT NOT NULL DEFAULT '',
    relation TEXT NOT NULL DEFAULT '',      -- oila / do'st / o'quvchi / ish / ...
    address TEXT NOT NULL DEFAULT '',       -- '' | 'siz' | 'sen'
    notes TEXT NOT NULL DEFAULT '',         -- Behruz yozgan eslatma
    auto_reply INTEGER NOT NULL DEFAULT 1,  -- 0 = bot javob bermaydi, faqat xabar beradi
    last_seen REAL NOT NULL DEFAULT 0
);
-- Faollik jurnali: boshqalarning xabar MATNI saqlanmaydi (CLAUDE.md, 2-qoida)
CREATE TABLE IF NOT EXISTS activity (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL NOT NULL,
    user_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    level TEXT NOT NULL,
    action TEXT NOT NULL,
    reason TEXT NOT NULL DEFAULT ''
);
"""

MODES = ("off", "draft", "auto")

# Ilovadan o'zgartiriladigan sozlamalar va ularning chegaralari (min, max)
SETTING_LIMITS = {
    "takeover_min": (0, 24 * 60),
    "max_auto_turns": (1, 50),
    "window_min": (5, 24 * 60),
}
CONTACT_FIELDS = ("relation", "address", "notes", "auto_reply")


class Store:
    def __init__(self, path: str | Path):
        path = str(path)
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    # --- rejim -------------------------------------------------------------
    def get_mode(self, default: str = "draft") -> str:
        row = self.db.execute("SELECT value FROM kv WHERE key='mode'").fetchone()
        return row["value"] if row else default

    def set_mode(self, mode: str) -> None:
        if mode not in MODES:
            raise ValueError(f"Noto'g'ri rejim: {mode}")
        self.db.execute("INSERT OR REPLACE INTO kv(key, value) VALUES('mode', ?)", (mode,))
        self.db.commit()

    # --- suhbat oynasi -----------------------------------------------------
    def _chat(self, chat_id: int) -> sqlite3.Row:
        self.db.execute("INSERT OR IGNORE INTO chat_state(chat_id) VALUES(?)", (chat_id,))
        return self.db.execute("SELECT * FROM chat_state WHERE chat_id=?", (chat_id,)).fetchone()

    @staticmethod
    def _expired(row: sqlite3.Row, now: float, window_min: int) -> bool:
        return now - row["window_start"] > window_min * 60

    def note_owner_activity(self, chat_id: int, now: float) -> None:
        """Behruz shu suhbatda o'zi yozdi — bot jim turishi kerak."""
        self._chat(chat_id)
        self.db.execute("UPDATE chat_state SET owner_ts=? WHERE chat_id=?", (now, chat_id))
        self.db.commit()

    def owner_active(self, chat_id: int, now: float, takeover_min: int) -> bool:
        row = self._chat(chat_id)
        return row["owner_ts"] > 0 and now - row["owner_ts"] < takeover_min * 60

    def turns_exhausted(self, chat_id: int, now: float, window_min: int, max_turns: int) -> bool:
        row = self._chat(chat_id)
        if self._expired(row, now, window_min):
            return False
        return row["auto_turns"] >= max_turns

    def was_disclosed(self, chat_id: int, now: float, window_min: int) -> bool:
        row = self._chat(chat_id)
        if self._expired(row, now, window_min):
            return False
        return bool(row["disclosed"])

    def record_auto_reply(self, chat_id: int, now: float, window_min: int, disclosed: bool) -> int:
        row = self._chat(chat_id)
        if self._expired(row, now, window_min):
            turns, was = 0, 0
            self.db.execute("UPDATE chat_state SET window_start=? WHERE chat_id=?", (now, chat_id))
        else:
            turns, was = row["auto_turns"], row["disclosed"]
        turns += 1
        self.db.execute(
            "UPDATE chat_state SET auto_turns=?, disclosed=? WHERE chat_id=?",
            (turns, 1 if (was or disclosed) else 0, chat_id),
        )
        self.db.commit()
        return turns

    # --- qoralamalar -------------------------------------------------------
    def add_pending(self, chat_id: int, sender: str, incoming: str, draft: str, now: float) -> int:
        cur = self.db.execute(
            "INSERT INTO pending(chat_id, sender, incoming, draft, created_ts) VALUES(?,?,?,?,?)",
            (chat_id, sender, incoming, draft, now),
        )
        self.db.commit()
        return int(cur.lastrowid)

    def get_pending(self, pending_id: int) -> sqlite3.Row | None:
        return self.db.execute(
            "SELECT * FROM pending WHERE id=? AND status='open'", (pending_id,)
        ).fetchone()

    def set_pending_status(self, pending_id: int, status: str) -> None:
        self.db.execute("UPDATE pending SET status=? WHERE id=?", (status, pending_id))
        self.db.commit()

    # --- kv yordamchilari --------------------------------------------------
    def _get(self, key: str) -> str | None:
        row = self.db.execute("SELECT value FROM kv WHERE key=?", (key,)).fetchone()
        return row["value"] if row else None

    def _set(self, key: str, value: str) -> None:
        self.db.execute("INSERT OR REPLACE INTO kv(key, value) VALUES(?, ?)", (key, value))
        self.db.commit()

    # --- sozlamalar (ilovadan) ---------------------------------------------
    def get_setting(self, name: str, default: int) -> int:
        raw = self._get(f"setting:{name}")
        return int(raw) if raw is not None else default

    def set_setting(self, name: str, value: int) -> None:
        if name not in SETTING_LIMITS:
            raise ValueError(f"Noma'lum sozlama: {name}")
        lo, hi = SETTING_LIMITS[name]
        if not lo <= int(value) <= hi:
            raise ValueError(f"{name} {lo}..{hi} oralig'ida bo'lishi kerak")
        self._set(f"setting:{name}", str(int(value)))

    # --- men haqimda -------------------------------------------------------
    def get_about(self) -> str | None:
        """None — ilovadan hali kiritilmagan (unda data/about_me.md ishlatiladi)."""
        return self._get("about")

    def set_about(self, text: str) -> None:
        self._set("about", text.strip())

    # --- hozirgi holat -----------------------------------------------------
    def get_status(self, now: float) -> tuple[str, float]:
        """(matn, tugash vaqti). Muddati o'tgan holat bo'sh qaytadi. until=0 — muddatsiz."""
        text = self._get("status_text") or ""
        until = float(self._get("status_until") or 0)
        if text and until and now > until:
            return "", 0.0
        return text, until

    def set_status(self, text: str, until: float) -> None:
        self._set("status_text", text.strip())
        self._set("status_until", str(float(until or 0)))

    # --- kontaktlar --------------------------------------------------------
    def touch_contact(self, user_id: int, name: str, username: str, now: float) -> sqlite3.Row:
        self.db.execute(
            "INSERT INTO contacts(user_id, name, username, last_seen) VALUES(?,?,?,?) "
            "ON CONFLICT(user_id) DO UPDATE SET name=excluded.name, username=excluded.username, "
            "last_seen=excluded.last_seen",
            (user_id, name, username or "", now),
        )
        self.db.commit()
        return self.get_contact(user_id)

    def get_contact(self, user_id: int) -> sqlite3.Row | None:
        return self.db.execute("SELECT * FROM contacts WHERE user_id=?", (user_id,)).fetchone()

    def list_contacts(self) -> list[sqlite3.Row]:
        return self.db.execute("SELECT * FROM contacts ORDER BY last_seen DESC").fetchall()

    def update_contact(self, user_id: int, fields: dict) -> sqlite3.Row | None:
        if not self.get_contact(user_id):
            return None
        clean = {k: v for k, v in fields.items() if k in CONTACT_FIELDS}
        if "address" in clean and clean["address"] not in ("", "siz", "sen"):
            raise ValueError("address: '', 'siz' yoki 'sen'")
        if "auto_reply" in clean:
            clean["auto_reply"] = 1 if clean["auto_reply"] else 0
        for k in ("relation", "notes"):
            if k in clean:
                clean[k] = str(clean[k]).strip()[:500]
        if clean:
            sets = ", ".join(f"{k}=?" for k in clean)
            self.db.execute(f"UPDATE contacts SET {sets} WHERE user_id=?", (*clean.values(), user_id))
            self.db.commit()
        return self.get_contact(user_id)

    # --- faollik jurnali ---------------------------------------------------
    def log_activity(self, now: float, user_id: int, name: str, level: str, action: str, reason: str = "") -> None:
        self.db.execute(
            "INSERT INTO activity(ts, user_id, name, level, action, reason) VALUES(?,?,?,?,?,?)",
            (now, user_id, name, level, action, reason[:200]),
        )
        # jurnal cheksiz o'smasin
        self.db.execute("DELETE FROM activity WHERE id <= (SELECT MAX(id) FROM activity) - 1000")
        self.db.commit()

    def list_activity(self, limit: int = 50) -> list[sqlite3.Row]:
        return self.db.execute(
            "SELECT * FROM activity ORDER BY id DESC LIMIT ?", (max(1, min(limit, 200)),)
        ).fetchall()
