"""data/raw/messages.jsonl dan uslub profilini quradi:
  data/style/profile.json   — statistika (uzunlik, emoji, boshlanishlar...)
  data/style/samples.jsonl  — tozalangan, xilma-xil namunalar (few-shot uchun)
  data/style/profile.md     — (ixtiyoriy, --llm) Claude yozgan uslub tavsifi; qo'lda tahrirlang!

Ishga tushirish:
    python -m jb.learn.build_profile            # faqat statistika + namunalar
    python -m jb.learn.build_profile --llm      # + uslub tavsifi (API kalit kerak)
"""
from __future__ import annotations

import argparse
import asyncio
import json
import random
import re
import statistics
from collections import Counter
from pathlib import Path

from ..config import DATA, load_config

EMOJI_RE = re.compile("[\U0001F300-\U0001FAFF☀-➿⭐❤]", re.UNICODE)
URL_RE = re.compile(r"https?://\S+|t\.me/\S+|www\.\S+")
EMAIL_RE = re.compile(r"\S+@\S+\.\S+")
PHONE_RE = re.compile(r"\+?\d[\d\s()\-]{8,}\d")
LONG_NUM_RE = re.compile(r"\b\d{6,}\b")
LATIN_RE = re.compile(r"[A-Za-z]")
CYRILLIC_RE = re.compile(r"[А-Яа-яЁёЎўҚқҒғҲҳ]")


def scrub(text: str) -> str:
    """Namunadan shaxsiy ma'lumotni (havola, email, telefon, uzun raqam) olib tashlaydi."""
    text = URL_RE.sub("[havola]", text)
    text = EMAIL_RE.sub("[email]", text)
    text = PHONE_RE.sub("[raqam]", text)
    text = LONG_NUM_RE.sub("[raqam]", text)
    return text.strip()


def load_messages(path: Path) -> list[dict]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def compute_stats(msgs: list[dict]) -> dict:
    texts = [m["text"] for m in msgs]
    if not texts:
        return {}
    lens = [len(t) for t in texts]
    openers = Counter(t.split()[0].lower().strip(",.!?") for t in texts if t.split())
    emojis = Counter(e for t in texts for e in EMOJI_RE.findall(t))
    letters = [c for t in texts for c in t if c.isalpha()]
    latin = sum(1 for c in letters if LATIN_RE.match(c))
    cyr = sum(1 for c in letters if CYRILLIC_RE.match(c))
    total_letters = max(1, len(letters))
    return {
        "count": len(texts),
        "chats": len({m["chat"] for m in msgs}),
        "median_len": int(statistics.median(lens)),
        "mean_len": round(statistics.mean(lens), 1),
        "short_ratio": round(sum(1 for n in lens if n <= 20) / len(lens), 3),
        "emoji_ratio": round(sum(1 for t in texts if EMOJI_RE.search(t)) / len(texts), 3),
        "lowercase_start_ratio": round(
            sum(1 for t in texts if t[0].isalpha() and t[0].islower()) / len(texts), 3
        ),
        "ends_with_punct_ratio": round(sum(1 for t in texts if t[-1] in ".!?") / len(texts), 3),
        "latin_ratio": round(latin / total_letters, 3),
        "cyrillic_ratio": round(cyr / total_letters, 3),
        "top_openers": [w for w, _ in openers.most_common(15) if w],
        "top_emojis": [e for e, _ in emojis.most_common(10)],
    }


def select_samples(msgs: list[dict], n: int = 300, seed: int = 7) -> list[dict]:
    """Tozalangan, takrorlanmaydigan, uzunlik va chatlar bo'yicha xilma-xil namunalar."""
    rng = random.Random(seed)
    seen: set[str] = set()
    by_bucket: dict[int, list[dict]] = {0: [], 1: [], 2: []}  # qisqa / o'rta / uzun
    for m in msgs:
        text = scrub(m["text"])
        if not (2 <= len(text) <= 280) or text.startswith("["):
            continue
        key = re.sub(r"\W+", "", text.lower())
        if key in seen:
            continue
        seen.add(key)
        bucket = 0 if len(text) <= 25 else 1 if len(text) <= 90 else 2
        by_bucket[bucket].append({"text": text, "ctx": scrub(m.get("ctx", ""))[:200], "chat": m["chat"]})

    # kontekstli namunalarga ustuvorlik, so'ng aralashtirish
    quota = {0: n * 45 // 100, 1: n * 40 // 100, 2: n * 15 // 100}
    out: list[dict] = []
    for bucket, items in by_bucket.items():
        rng.shuffle(items)
        items.sort(key=lambda x: not x["ctx"])
        per_chat: Counter = Counter()
        taken = 0
        for it in items:
            if taken >= quota[bucket]:
                break
            if per_chat[it["chat"]] >= max(3, n // 25):  # bitta chat hammasini egallamasin
                continue
            per_chat[it["chat"]] += 1
            out.append({"text": it["text"], "ctx": it["ctx"]})
            taken += 1
    rng.shuffle(out)
    return out


STYLE_ANALYST_SYSTEM = """Sen yozuv uslubi tahlilchisisan. Senga Behruz ismli odamning haqiqiy Telegram xabarlaridan namunalar beriladi.
Uning uslubini boshqa AI taqlid qila olishi uchun O'ZBEKCHA, aniq va qisqa (200-300 so'z) tavsif yoz:
- ohang (rasmiylik darajasi, iliqlik, hazil), jumla uzunligi
- imlo odatlari (apostrof, katta/kichik harf, tinish belgilari, qisqartmalar)
- tillar aralashmasi (o'zbek/rus/ingliz) va qachon almashtirishi
- tipik salomlashuv, rahmat, rozilik, rad etish iboralari (misollar bilan)
- emoji odati
- nimalarni HECH QACHON yozmaydi
Faqat tavsifni yoz. Shaxsiy ma'lumot keltirma."""


async def write_llm_notes(samples: list[dict], out: Path) -> None:
    from ..llm import LLM

    cfg = load_config()
    llm = LLM(cfg.anthropic_api_key, cfg.model)
    lines = []
    for s in samples[:150]:
        lines.append((f"U: {s['ctx']}\n" if s["ctx"] else "") + f"Behruz: {s['text']}")
    notes = await llm.complete(
        system=STYLE_ANALYST_SYSTEM, user="\n---\n".join(lines), max_tokens=900, model=cfg.model
    )
    out.write_text(notes + "\n", encoding="utf-8")


async def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--raw", type=Path, default=DATA / "raw" / "messages.jsonl")
    ap.add_argument("--out", type=Path, default=DATA / "style")
    ap.add_argument("--samples", type=int, default=300)
    ap.add_argument("--llm", action="store_true", help="Claude bilan uslub tavsifi (profile.md) yozish")
    args = ap.parse_args()

    if not args.raw.exists():
        raise SystemExit(f"{args.raw} yo'q. Avval:  python -m jb.learn.export_history")
    msgs = load_messages(args.raw)
    args.out.mkdir(parents=True, exist_ok=True)

    stats = compute_stats(msgs)
    samples = select_samples(msgs, n=args.samples)
    (args.out / "profile.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    (args.out / "samples.jsonl").write_text(
        "\n".join(json.dumps(s, ensure_ascii=False) for s in samples) + "\n", encoding="utf-8"
    )
    print(f"✅ {stats.get('count', 0)} xabar → statistika + {len(samples)} namuna → {args.out}")
    print(f"   median uzunlik: {stats.get('median_len')} · emoji: {stats.get('emoji_ratio')} · "
          f"kirill: {stats.get('cyrillic_ratio')} · lotin: {stats.get('latin_ratio')}")

    if args.llm:
        await write_llm_notes(samples, args.out / "profile.md")
        print(f"✅ Uslub tavsifi: {args.out / 'profile.md'} (o'qib chiqib tahrirlang)")


if __name__ == "__main__":
    asyncio.run(main())
