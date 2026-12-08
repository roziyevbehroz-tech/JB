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
"""

MODES = ("off", "draft", "auto")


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
