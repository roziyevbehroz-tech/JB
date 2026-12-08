"""Telegramsiz sinov: xabar yozasiz — JB qanday baholashi va nima deb javob berishini ko'rasiz.

Ishga tushirish:  python -m jb.sim
(ANTHROPIC_API_KEY kerak; uslub fayllari data/style/ da bo'lsa ishlatiladi.)
"""
from __future__ import annotations

import asyncio

from . import policy
from .config import load_config
from .llm import LLM
from .style import generate_reply, wants_escalation
from .triage import triage_message


async def main() -> None:
    cfg = load_config()
    llm = LLM(cfg.anthropic_api_key, cfg.model)
    history: list[tuple[bool, str]] = []
    print("JB simulyator. Suhbatdosh nomidan yozing (chiqish: Ctrl+C).\n")
    while True:
        try:
            text = input("U > ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if not text:
            continue
        tri = await triage_message(llm, cfg, text, history)
        action = policy.decide_action("auto", tri.level, owner_active=False,
                                      turns_exhausted=False, holding_reply=cfg.holding_reply)
        print(f"   [baho: {tri.level} · {tri.reason} · {tri.source} → {action}]")
        if action in (policy.REPLY, policy.DRAFT):
            reply = await generate_reply(llm, cfg, history=history, incoming=text, sender="U")
            if wants_escalation(reply):
                print("   [JB: javob bera olmaydi → Behruzga uzatiladi]")
            else:
                print(f"JB > {reply}")
                history += [(False, text), (True, reply)]
        else:
            print("   [Behruzga xabar boradi, bot javob bermaydi]")
            history.append((False, text))


if __name__ == "__main__":
    asyncio.run(main())
