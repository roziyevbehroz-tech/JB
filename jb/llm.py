"""Anthropic API uchun yupqa o'ram."""
from __future__ import annotations


class LLM:
    def __init__(self, api_key: str, default_model: str):
        if not api_key:
            raise RuntimeError("ANTHROPIC_API_KEY topilmadi (.env ga qo'ying).")
        from anthropic import AsyncAnthropic  # kechiktirilgan import: testlarda kerak emas

        self._client = AsyncAnthropic(api_key=api_key)
        self._default_model = default_model

    async def complete(self, *, system: str, user: str, max_tokens: int = 300,
                       model: str | None = None) -> str:
        res = await self._client.messages.create(
            model=model or self._default_model,
            max_tokens=max_tokens,
            # Katta, o'zgarmas system prompt keshlanadi — kirish tokenlari arzonlashadi
            system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": user}],
        )
        block = next((b for b in res.content if b.type == "text"), None)
        return (block.text if block else "").strip()
