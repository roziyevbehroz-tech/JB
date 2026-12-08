"""Qaror mantig'i: kelgan xabar bilan nima qilinadi (sof funksiya — oson test qilinadi)."""
from __future__ import annotations

from .triage import IMPORTANT, ROUTINE

IGNORE = "ignore"            # hech narsa qilmaymiz
NOTIFY = "notify"            # faqat Behruzga xabar
NOTIFY_HOLD = "notify_hold"  # Behruzga xabar + suhbatdoshga qisqa "ko'rdim" javobi
NOTIFY_LIMIT = "notify_limit"  # suhbat uzayib ketdi — Behruzga uzatamiz
DRAFT = "draft"              # qoralama tayyorlab Behruzga ko'rsatamiz
REPLY = "reply"              # o'zi javob yuboradi


def finalize_text(text: str, *, disclosure: str, marker: str, disclosure_text: str,
                  already_disclosed: bool) -> tuple[str, bool]:
    """Yuboriladigan matnga belgi qo'yadi. (matn, shu xabarda AI ekani aytildimi) qaytaradi.

    marker — har xabar oxirida bitta nuqta (Behruz bot yozganini taniydi, boshqalar sezmaydi)
    first  — suhbat oynasidagi birinchi xabarga disclosure_text qo'shiladi
    always — har xabarga disclosure_text
    never  — hech narsa
    """
    text = text.rstrip()
    if disclosure == "marker":
        # "?." / "!." g'alati ko'rinadi va botni oshkor qiladi — savol/undovga belgi qo'yilmaydi
        if text.endswith(("?", "!")):
            return text, False
        return text.rstrip(".").rstrip() + marker, False
    if disclosure == "always" or (disclosure == "first" and not already_disclosed):
        return f"{text} {disclosure_text}", True
    return text, False


def decide_action(mode: str, level: str, *, owner_active: bool,
                  turns_exhausted: bool, holding_reply: bool) -> str:
    if mode == "off" or owner_active:
        return IGNORE
    if level != ROUTINE:
        return NOTIFY_HOLD if (level == IMPORTANT and holding_reply) else NOTIFY
    if turns_exhausted:
        return NOTIFY_LIMIT
    return DRAFT if mode == "draft" else REPLY


def is_owner_written(msg) -> bool:
    """Chiquvchi xabarni egasining o'zi yozganmi? Xizmat xabarlari (action) va bo'sh xabarlar
    hisobga olinmaydi — aks holda bot sababsiz "egasi suhbatda" deb jim bo'lib qoladi."""
    if getattr(msg, "action", None) is not None:
        return False
    return bool((getattr(msg, "message", None) or "").strip() or getattr(msg, "media", None))