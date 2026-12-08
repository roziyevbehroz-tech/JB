import json
import time
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from jb import policy
from jb.config import matches
from jb.learn.build_profile import compute_stats, scrub, select_samples
from jb.learn.export_history import build_records, chat_hash
from jb.store import Store
from jb.style import (ESCALATE, build_system_prompt, clean_reply, format_examples,
                      pick_examples, wants_escalation)
from jb.triage import IMPORTANT, ROUTINE, UNSURE, parse_triage_json, rule_triage


# --- triage -----------------------------------------------------------------
@pytest.mark.parametrize("text", ["Salom", "assalomu alaykum!", "Rahmat", "привет", "Hi", "qalaysiz?"])
def test_greetings_are_routine(text):
    assert rule_triage(text).level == ROUTINE


@pytest.mark.parametrize("text", [
    "Shoshilinch gap bor",
    "срочно позвони",
    "Narxi 500 000 so'm bo'ladimi?",
    "ertaga imtihon bor",
    "send 200$ please",
])
def test_important_rules(text):
    assert rule_triage(text).level == IMPORTANT


def test_vip_always_important():
    assert rule_triage("salom", is_vip=True).level == IMPORTANT


def test_media_only_is_unsure():
    assert rule_triage("", has_media=True).level == UNSURE


def test_long_message_unsure():
    assert rule_triage("a " * 400).level == UNSURE


def test_ambiguous_goes_to_llm():
    assert rule_triage("Ertaga darsga kelasizmi, kitobni olib kelasizmi?") is None


def test_apostrophe_variants_match():
    assert rule_triage("To‘lov qachon?").level == IMPORTANT  # ‘ -> '


def test_parse_triage_json():
    t = parse_triage_json('izoh {"level": "important", "reason": "pul"} tamom')
    assert (t.level, t.source) == (IMPORTANT, "llm")
    assert parse_triage_json("yaroqsiz").level == UNSURE


# --- policy -----------------------------------------------------------------
def act(mode="auto", level=ROUTINE, **kw):
    base = dict(owner_active=False, turns_exhausted=False, holding_reply=False)
    base.update(kw)
    return policy.decide_action(mode, level, **base)


def test_policy_matrix():
    assert act("off") == policy.IGNORE
    assert act(owner_active=True) == policy.IGNORE
    assert act(level=IMPORTANT) == policy.NOTIFY
    assert act(level=IMPORTANT, holding_reply=True) == policy.NOTIFY_HOLD
    assert act(level=UNSURE, holding_reply=True) == policy.NOTIFY
    assert act(turns_exhausted=True) == policy.NOTIFY_LIMIT
    assert act("draft") == policy.DRAFT
    assert act("auto") == policy.REPLY


def fin(text, mode="marker", already=False):
    return policy.finalize_text(text, disclosure=mode, marker=".", disclosure_text="(AI)",
                                already_disclosed=already)


def test_marker_adds_exactly_one_dot():
    assert fin("Salom") == ("Salom.", False)
    assert fin("Salom.") == ("Salom.", False)
    assert fin("Xo'p...  ") == ("Xo'p.", False)
    assert fin("Qalaysiz?") == ("Qalaysiz?", False)
    assert fin("Zo'r!") == ("Zo'r!", False)
    assert fin("Eshitaman )") == ("Eshitaman ).", False)


def test_other_disclosure_modes():
    assert fin("Salom", "first") == ("Salom (AI)", True)
    assert fin("Salom", "first", already=True) == ("Salom", False)
    assert fin("Salom", "always", already=True) == ("Salom (AI)", True)
    assert fin("Salom", "never") == ("Salom", False)


# --- store ------------------------------------------------------------------
def test_store_mode_and_turns():
    s = Store(":memory:")
    assert s.get_mode("draft") == "draft"
    s.set_mode("auto")
    assert s.get_mode() == "auto"
    with pytest.raises(ValueError):
        s.set_mode("boshqa")

    now = 1_000_000.0
    assert not s.turns_exhausted(1, now, 60, 2)
    s.record_auto_reply(1, now, 60, disclosed=True)
    assert s.was_disclosed(1, now + 10, 60)
    s.record_auto_reply(1, now + 20, 60, disclosed=False)
    assert s.turns_exhausted(1, now + 30, 60, 2)
    # oyna tugagach hammasi qayta boshlanadi
    assert not s.turns_exhausted(1, now + 61 * 60, 60, 2)
    assert not s.was_disclosed(1, now + 61 * 60, 60)


def test_owner_takeover():
    s = Store(":memory:")
    now = time.time()
    assert not s.owner_active(5, now, 30)
    s.note_owner_activity(5, now)
    assert s.owner_active(5, now + 60, 30)
    assert not s.owner_active(5, now + 31 * 60, 30)


def test_pending_lifecycle():
    s = Store(":memory:")
    pid = s.add_pending(1, "Ali", "salom", "salom, yaxshimisiz", 1.0)
    assert s.get_pending(pid)["draft"] == "salom, yaxshimisiz"
    s.set_pending_status(pid, "sent")
    assert s.get_pending(pid) is None


# --- style ------------------------------------------------------------------
def test_pick_examples_prefers_overlap():
    samples = [{"text": f"gap {i}", "ctx": ""} for i in range(30)]
    samples.append({"text": "darsni ertaga qilamiz", "ctx": "dars qachon?"})
    picked = pick_examples(samples, "dars qachon bo'ladi", k=8)
    assert any(s["text"] == "darsni ertaga qilamiz" for s in picked)
    assert len(picked) <= 8


def test_prompt_contains_rules_and_samples():
    ex = format_examples([{"text": "mayli", "ctx": "ertaga kelasizmi?"}])
    prompt = build_system_prompt(about="O'qituvchi", notes="qisqa yozadi", stats="", examples=ex)
    assert "mayli" in prompt and ESCALATE in prompt and "O'qituvchi" in prompt


def test_escalation_and_clean():
    assert wants_escalation("[ESCALATE]")
    assert clean_reply("«Salom!»") == "Salom!"
    assert clean_reply("  ok ") == "ok"


def test_matches_ids_and_usernames():
    assert matches(["@Ali", "123"], 123)
    assert matches(["@Ali"], 5, "ali")
    assert not matches(["@Ali"], 5, "vali")


# --- learn ------------------------------------------------------------------
def test_scrub():
    out = scrub("yoz +998 90 123 45 67 yoki a@b.com https://x.uz/p 12345678")
    assert "998" not in out and "a@b.com" not in out and "x.uz" not in out and "12345678" not in out


def _m(sender, text, sec, fwd=None):
    return SimpleNamespace(
        sender_id=sender, message=text, fwd_from=fwd,
        date=datetime.fromtimestamp(sec, tz=timezone.utc),
    )


def test_build_records_pairs_context_and_skips_noise():
    msgs = [
        _m(2, "dars qachon?", 100),
        _m(1, "ertaga 5 da", 130),
        _m(1, ".away on", 140),
        _m(1, "forward", 150, fwd=object()),
        _m(2, "rahmat", 5000),
        _m(1, "arzimaydi", 5003),
    ]
    recs = build_records(msgs, my_id=1, chat="abc")
    assert [r["text"] for r in recs] == ["ertaga 5 da", "arzimaydi"]
    assert recs[0]["ctx"] == "dars qachon?"
    assert chat_hash(1, "s") == chat_hash(1, "s") != chat_hash(2, "s")


def test_stats_and_samples():
    msgs = [{"chat": f"c{i % 5}", "ts": i, "text": t, "ctx": "savol" if i % 2 else ""}
            for i, t in enumerate(["salom 😊", "mayli", "xo'p bo'ladi aka", "Rahmat!", "ertaga gaplashamiz, hozir band emasman"] * 20)]
    st = compute_stats(msgs)
    assert st["count"] == 100 and 0 < st["emoji_ratio"] < 1
    samples = select_samples(msgs, n=20)
    assert 0 < len(samples) <= 20
    assert len({s["text"].lower() for s in samples}) == len(samples)  # takror yo'q


def test_is_owner_written_ignores_service_and_empty():
    from types import SimpleNamespace as NS
    from jb.policy import is_owner_written
    assert is_owner_written(NS(action=None, message="salom", media=None))
    assert is_owner_written(NS(action=None, message="", media=object()))
    assert not is_owner_written(NS(action=object(), message="", media=None))
    assert not is_owner_written(NS(action=None, message="   ", media=None))