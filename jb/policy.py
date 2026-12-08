"""Qaror mantig'i: kelgan xabar bilan nima qilinadi (sof funksiya — oson test qilinadi)."""
from __future__ import annotations

from .triage import IMPORTANT, ROUTINE

IGNORE = "ignore"            # hech narsa qilmaymiz
NOTIFY = "notify"            # faqat Behruzga xabar
NOTIFY_HOLD = "notify_hold"  # Behruzga xabar + suhbatdoshga qisqa "ko'rdim" javobi
NOTIFY_LIMIT = "notify_limit"  # suhbat uzayib ketdi — Behruzga uzatamiz
DRAFT = "draft"              # qoralama tayyorlab Behruzga ko'rsatamiz
REPLY = "reply"              # o'zi javob yuboradi


def decide_action(mode: str, level: str, *, owner_active: bool,
                  turns_exhausted: bool, holding_reply: bool) -> str:
    if mode == "off" or owner_active:
        return IGNORE
    if level != ROUTINE:
        return NOTIFY_HOLD if (level == IMPORTANT and holding_reply) else NOTIFY
    if turns_exhausted:
        return NOTIFY_LIMIT
    return DRAFT if mode == "draft" else REPLY
