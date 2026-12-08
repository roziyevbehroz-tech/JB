"""Uslub: profil + namunalarni yuklash, system prompt yig'ish, javob generatsiyasi."""
from __future__ import annotations

import json
import re
from pathlib import Path

from .config import DATA

STYLE_DIR = DATA / "style"
ABOUT_ME = DATA / "about_me.md"

ESCALATE = "[ESCALATE]"

_TOKEN_RE = re.compile(r"[\w']+", re.UNICODE)


def load_profile(style_dir: Path = STYLE_DIR) -> dict:
    path = style_dir / "profile.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def load_style_notes(style_dir: Path = STYLE_DIR) -> str:
    """LLM yozgan (yoki qo'lda tahrirlangan) uslub tavsifi."""
    path = style_dir / "profile.md"
    return path.read_text(encoding="utf-8").strip() if path.exists() else ""


def load_samples(style_dir: Path = STYLE_DIR) -> list[dict]:
    path = style_dir / "samples.jsonl"
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def load_about(path: Path = ABOUT_ME) -> str:
    return path.read_text(encoding="utf-8").strip() if path.exists() else ""


def _tokens(text: str) -> set[str]:
    return {t for t in _TOKEN_RE.findall(text.lower()) if len(t) > 1}


def pick_examples(samples: list[dict], incoming: str, k: int = 12) -> list[dict]:
    """Kelgan xabarga eng o'xshash namunalarni (so'z kesishmasi bo'yicha) tanlaydi,
    qolgan joyni xilma-xil namunalar bilan to'ldiradi. Embedding kerak emas."""
    if len(samples) <= k:
        return list(samples)
    want = _tokens(incoming)
    scored = []
    for i, s in enumerate(samples):
        ctx = _tokens(s.get("ctx", "")) | _tokens(s.get("text", ""))
        overlap = len(want & ctx) / (len(want) + 1)
        scored.append((overlap, -i, s))
    scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
    top = [s for score, _, s in scored[: k // 2] if score > 0]
    chosen_ids = {id(s) for s in top}
    step = max(1, len(samples) // (k - len(top) + 1))
    for s in samples[::step]:
        if len(top) >= k:
            break
        if id(s) not in chosen_ids:
            top.append(s)
            chosen_ids.add(id(s))
    return top


def format_examples(examples: list[dict]) -> str:
    if not examples:
        return "(namuna yo'q — qisqa, iliq va tabiiy yoz)"
    lines = []
    for ex in examples:
        if ex.get("ctx"):
            lines.append(f"U: {ex['ctx']}\nBehruz: {ex['text']}")
        else:
            lines.append(f"Behruz: {ex['text']}")
    return "\n---\n".join(lines)


def format_stats(profile: dict) -> str:
    if not profile:
        return ""
    parts = []
    if "median_len" in profile:
        parts.append(f"odatiy xabar uzunligi ~{profile['median_len']} belgi")
    if "short_ratio" in profile:
        parts.append(f"xabarlarning {round(profile['short_ratio'] * 100)}% qisqa (<=20 belgi)")
    if "emoji_ratio" in profile:
        parts.append(f"xabarlarning {round(profile['emoji_ratio'] * 100)}%ida emoji bor")
    if profile.get("top_emojis"):
        parts.append("tez-tez ishlatadigan emojilar: " + " ".join(profile["top_emojis"][:6]))
    if profile.get("top_openers"):
        parts.append("xabarni ko'pincha shunday boshlaydi: " + ", ".join(profile["top_openers"][:8]))
    if "lowercase_start_ratio" in profile:
        parts.append(
            f"xabarlarning {round(profile['lowercase_start_ratio'] * 100)}% kichik harfdan boshlanadi"
        )
    return "; ".join(parts)


def build_context_block(contact: dict | None, status: str) -> str:
    """Har xabarda o'zgaradigan kontekst: suhbatdosh kartasi va Behruzning hozirgi holati.
    System promptdan tashqarida turadi — system prompt o'zgarmas qolib keshlanadi."""
    lines = ["SUHBATDOSH HAQIDA (Behruz ilovada kiritgan):"]
    known = contact and (contact.get("relation") or contact.get("address") or contact.get("notes"))
    if known:
        if contact.get("relation"):
            lines.append(f"- Kim: {contact['relation']}")
        if contact.get("address"):
            lines.append(f"- Behruz unga \"{contact['address']}\" deb murojaat qiladi")
        if contact.get("notes"):
            lines.append(f"- Eslatma: {contact['notes']}")
    else:
        lines.append("- Behruz bu odam haqida hech narsa kiritmagan: ehtiyotkor bo'l, neytral \"siz\".")
    lines.append("")
    lines.append("BEHRUZNING HOZIRGI HOLATI:")
    lines.append(f"- {status}" if status else "- (kiritilmagan — Behruz qayerda/nima bilan bandligini bilmaysan)")
    return "\n".join(lines)


def build_system_prompt(*, about: str, notes: str, stats: str, examples: str = "") -> str:
    return f"""Sen Behruz Ro'ziyevning Telegramdagi yordamchisisan. Uning NOMIDAN, UNING USLUBIDA qisqa suhbat qilasan. Til: o'zbekcha (suhbatdosh boshqa tilda yozsa, o'sha tilga o'tishing mumkin).

BEHRUZ HAQIDA (faqat shu faktlarga tayan):
{about or "(berilmagan — hech qanday faktni bilmaysan)"}

USLUB TAVSIFI:
{notes or "(tavsif yo'q)"}
{("Statistika: " + stats) if stats else ""}

{_examples_section(examples)}
QOIDALAR:
1. Avval suhbat tarixini o'qi: bu odam kim, nima haqida gaplashilgan, savol yangimi yoki davomi. Keyin javob yoz.
2. Tirik odamdek: salomga salom, hol so'ralsa hol, gapga mazmunan javob. Suhbat boshlangan bo'lsa qayta salomlashma.
3. FAKT TO'QIMA. Narx, sana, manzil, kelishuv, Behruz nima bilan bandligi — yuqoridagi ma'lumot yoki tarixda bo'lmasa, bilmaysan.
4. VA'DA BERMA, majburiyat olma (narx aytish, vaqt belgilash, uchrashuvga rozilik) — bular faqat Behruzniki.
5. Murojaat: "SUHBATDOSH HAQIDA" bo'limida Behruz "sen" yoki "siz" deb belgilagan bo'lsa — shunga amal qil. Belgilanmagan bo'lsa: yoshi/jinsi noma'lum, "aka/opa/uka/ustoz" kabilarni o'zingdan qo'shma (u o'zi shunday desa — mumkin), neytral "siz".
6. "Bandman", "keyinroq yozaman" kabi bahonalarni yozma.
7. Qisqa yoz: odatda 1-2 gap, Behruzning odatiy uzunligida.
8. Agar javob berish uchun fakt/qaror kerak bo'lsa va sen bera olmasang — faqat {ESCALATE} so'zini yoz (boshqa hech narsa). Behruzning o'ziga uzatiladi.
9. Sen AI ekaningni so'rashsa — yolg'on gapirma: Behruzning yordamchisi ekaningni ayt.
10. Faqat javob matnini yoz: izoh, tirnoq yoki ismingsiz."""


def _examples_section(examples: str) -> str:
    if not examples:
        return ""
    return ("BEHRUZNING HAQIQIY YOZGAN XABARLARIDAN NAMUNALAR (ohang, uzunlik, emoji va so'z tanlashni "
            f"shundan ol; ularni AYNAN ko'chirma):\n{examples}\n")


def build_user_message(history: list[tuple[bool, str]], incoming: str, sender: str,
                       *, examples: str = "", context: str = "") -> str:
    hist = "\n".join(f"{'Behruz' if me else sender}: {t}" for me, t in history) or "(oldingi suhbat yo'q)"
    head = "".join(part + "\n\n" for part in (_examples_section(examples).strip(), context) if part)
    return (f"{head}Suhbat tarixi:\n{hist}\n\n{sender}ning yangi xabari: «{incoming}»\n\n"
            "Shunga Behruz nomidan javob yoz.")


def wants_escalation(reply: str) -> bool:
    return ESCALATE in reply


def clean_reply(reply: str) -> str:
    reply = reply.strip()
    if len(reply) >= 2 and reply[0] in "\"«“" and reply[-1] in "\"»”":
        reply = reply[1:-1].strip()
    return reply


async def generate_reply(llm, cfg, *, history: list[tuple[bool, str]], incoming: str,
                         sender: str, style_dir: Path = STYLE_DIR, about_path: Path = ABOUT_ME,
                         about: str | None = None, context: str = "") -> str:
    # System prompt faqat o'zgarmas qismlardan iborat — shunda u keshlanadi (arzonroq).
    # Namunalar va kontekst har xabarda o'zgaradi, shuning uchun user xabariga qo'yiladi.
    system = build_system_prompt(
        about=about if about is not None else load_about(about_path),
        notes=load_style_notes(style_dir),
        stats=format_stats(load_profile(style_dir)),
    )
    examples = format_examples(pick_examples(load_samples(style_dir), incoming))
    raw = await llm.complete(
        system=system,
        user=build_user_message(history, incoming, sender, examples=examples, context=context),
        max_tokens=250,
        model=cfg.model,
    )
    return clean_reply(raw)
