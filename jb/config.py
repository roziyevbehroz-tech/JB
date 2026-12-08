"""Sozlamalar. .env faylidan (yoki muhit o'zgaruvchilaridan) o'qiladi."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"


def _load_dotenv(path: Path) -> None:
    """Kichik .env o'quvchi (qo'shimcha kutubxona kerak emas)."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key.strip(), value)


def _csv(raw: str) -> list[str]:
    return [p.strip() for p in raw.split(",") if p.strip()]


@dataclass(frozen=True)
class Config:
    api_id: int
    api_hash: str
    session_path: Path
    db_path: Path

    anthropic_api_key: str
    model: str
    triage_model: str

    default_mode: str  # off | draft | auto
    history_limit: int
    max_auto_turns: int  # bitta suhbat oynasida nechta avto-javob
    window_min: int  # suhbat oynasi (daqiqa)
    takeover_min: int  # Behruz o'zi yozsa, bot necha daqiqa jim turadi

    disclosure: str  # marker | first | always | never
    marker: str  # marker rejimida har xabar oxiriga qo'yiladigan belgi
    disclosure_text: str
    holding_reply: bool  # muhim xabarga "ko'rdim, tez orada" deb javob berish
    holding_text: str

    vip: list[str]  # ID/username: bularga HECH QACHON avto-javob yo'q, faqat xabar beradi
    ignore: list[str]  # bularni butunlay e'tiborsiz qoldiradi

    reply_delay_min: float
    reply_delay_max: float

    api_token: str  # bo'sh bo'lsa ilova API'si yoqilmaydi
    api_host: str
    api_port: int


def load_config() -> Config:
    _load_dotenv(ROOT / ".env")
    env = os.environ.get
    return Config(
        api_id=int(env("TELEGRAM_API_ID") or 0),
        api_hash=env("TELEGRAM_API_HASH", ""),
        session_path=Path(env("JB_SESSION_PATH") or DATA / "session.txt"),
        db_path=Path(env("JB_DB_PATH") or DATA / "jb.sqlite"),
        anthropic_api_key=env("ANTHROPIC_API_KEY", ""),
        model=env("JB_MODEL", "claude-sonnet-5-5"),
        triage_model=env("JB_TRIAGE_MODEL", "claude-haiku-5-5"),
        default_mode=env("JB_MODE", "draft"),
        history_limit=int(env("JB_HISTORY_LIMIT") or 30),
        max_auto_turns=int(env("JB_MAX_AUTO_TURNS") or 4),
        window_min=int(env("JB_WINDOW_MIN") or 60),
        takeover_min=int(env("JB_TAKEOVER_MIN") or 30),
        disclosure=env("JB_DISCLOSURE", "marker"),
        marker=env("JB_MARKER", "."),
        disclosure_text=env("JB_DISCLOSURE_TEXT", "(Behruzning yordamchisi yozyapti 🤖)"),
        holding_reply=env("JB_HOLDING_REPLY", "0") == "1",
        holding_text=env("JB_HOLDING_TEXT", "Xabaringiz yetib keldi, Behruz tez orada o'zi javob beradi."),
        vip=_csv(env("JB_VIP", "")),
        ignore=_csv(env("JB_IGNORE", "")),
        reply_delay_min=float(env("JB_DELAY_MIN") or 3),
        reply_delay_max=float(env("JB_DELAY_MAX") or 9),
        api_token=env("JB_API_TOKEN", ""),
        api_host=env("JB_API_HOST", "127.0.0.1"),
        api_port=int(env("JB_API_PORT") or 8080),
    )


def matches(entries: list[str], *candidates: object) -> bool:
    """Ro'yxatdagi ID yoki @username shu odamga mos keladimi."""
    wanted = {str(c).lstrip("@").lower() for c in candidates if c}
    return any(e.lstrip("@").lower() in wanted for e in entries)
