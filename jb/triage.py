"""Xabar muhimligini baholash: avval tez qoidalar, kerak bo'lsa LLM.

Darajalar:
  routine   — oddiy salomlashuv/qisqa gap; bot o'zi javob bera oladi
  important — Behruzning o'zi bilishi shart (pul, shoshilinch, majburiyat...)
  unsure    — noaniq; xavfsiz tomonga og'ib, Behruzga xabar beriladi
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass

ROUTINE, IMPORTANT, UNSURE = "routine", "important", "unsure"

_APOSTROPHES = str.maketrans({"ʻ": "'", "ʼ": "'", "’": "'", "‘": "'", "`": "'", "´": "'"})

URGENT_WORDS = [
    # o'zbekcha
    "shoshilinch", "zudlik", "tez kerak", "tezda", "darhol", "favqulodda", "avariya",
    "kasalxona", "baxtsiz", "politsiya", "sud ", "shartnoma", "kontrakt", "qarz",
    "to'lov", "tolov", "pul o'tkaz", "pul otkaz", "dedlayn", "deadline", "imtihon",
    "muhim",
    # ruscha
    "срочно", "важно", "больниц", "авари", "договор", "оплат", "долг",
    # inglizcha
    "urgent", "asap", "emergency", "important", "contract", "payment",
]

MONEY_RE = re.compile(
    r"\d[\d\s.,]*\s?(so'?m|sum|сум|ming|млн|mln|million|usd|dollar|\$|€)", re.IGNORECASE
)

GREETING_ONLY_RE = re.compile(
    r"^(assalomu\s+alaykum|assalom\s+alaykum|salom|hayrli\s+(tong|kun|kech)|"
    r"qalaysiz|qalaysan|yaxshimisiz|yaxshimisan|ishlar\s+qalay|nima\s+gap|"
    r"hi|hello|hey|привет|здравствуйте|салом|салам|"
    r"rahmat|raxmat|katta\s+rahmat|ok|okay|xo'?p|mayli|yaxshi|tushunarli)"
    r"[\s!.?,)😊🙂👍🤝]*(\s+(aka|opa|ustoz|domla|do'?stim|birodar))?[\s!.?,)😊🙂👍🤝]*$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Triage:
    level: str
    reason: str
    source: str  # rule | llm | default


def normalize(text: str) -> str:
    return text.translate(_APOSTROPHES).lower().strip()


def rule_triage(text: str, *, is_vip: bool = False, has_media: bool = False) -> Triage | None:
    """Aniq holatlarda javob qaytaradi, aks holda None (LLM hal qiladi)."""
    if is_vip:
        return Triage(IMPORTANT, "VIP ro'yxatidagi odam", "rule")
    if has_media and not text.strip():
        return Triage(UNSURE, "Matnsiz fayl/ovozli xabar — bot o'qiy olmaydi", "rule")

    norm = normalize(text)
    if not norm:
        return Triage(UNSURE, "Bo'sh xabar", "rule")

    for word in URGENT_WORDS:
        if word in norm:
            return Triage(IMPORTANT, f"Kalit so'z: «{word.strip()}»", "rule")
    if MONEY_RE.search(norm):
        return Triage(IMPORTANT, "Pul miqdori eslatilgan", "rule")
    if len(norm) > 600:
        return Triage(UNSURE, "Juda uzun xabar — o'zingiz o'qigan ma'qul", "rule")
    if len(norm) <= 40 and GREETING_ONLY_RE.match(norm):
        return Triage(ROUTINE, "Oddiy salomlashuv", "rule")
    return None


TRIAGE_SYSTEM = """Sen Behruz ismli odamning Telegram yordamchisisan. Senga kelgan xabarni baholash kerak.

Daraja tanla:
- "routine": oddiy salomlashuv, hol-ahvol, minnatdorchilik, qisqa muloqot — Behruzning o'zi aralashmasa ham bo'ladi.
- "important": Behruz O'ZI bilishi/qaror qilishi shart: pul, narx, kelishuv, uchrashuv vaqti, shoshilinch yoki hissiy og'ir holat, ish/dars bo'yicha aniq so'rov, shikoyat, rasmiy masala.
- "unsure": maqsad tushunarsiz yoki sen ishonchsan.

Shubhada "unsure" yoki "important" tanla — o'tkazib yuborishdan ko'ra ogohlantirgan yaxshi.
FAQAT JSON qaytar: {"level": "routine|important|unsure", "reason": "qisqa sabab o'zbekcha"}"""


def parse_triage_json(raw: str) -> Triage:
    match = re.search(r"\{.*\}", raw, re.DOTALL)
    if match:
        try:
            data = json.loads(match.group(0))
            level = data.get("level")
            if level in (ROUTINE, IMPORTANT, UNSURE):
                return Triage(level, str(data.get("reason", ""))[:200], "llm")
        except json.JSONDecodeError:
            pass
    return Triage(UNSURE, "Baholashni o'qib bo'lmadi", "default")


async def triage_message(llm, cfg, text: str, history: list[tuple[bool, str]],
                         *, is_vip: bool = False, has_media: bool = False) -> Triage:
    quick = rule_triage(text, is_vip=is_vip, has_media=has_media)
    if quick:
        return quick
    context = "\n".join(f"{'Behruz' if me else 'U'}: {t}" for me, t in history[-6:]) or "(yo'q)"
    prompt = f"Oldingi suhbat:\n{context}\n\nYangi xabar: {text}"
    try:
        raw = await llm.complete(
            system=TRIAGE_SYSTEM,
            user=prompt,
            max_tokens=120,
            model=cfg.triage_model,
        )
    except Exception as exc:  # tarmoq/limit — xavfsiz tomonga
        return Triage(UNSURE, f"Baholash xatosi: {exc.__class__.__name__}", "default")
    return parse_triage_json(raw)
