"""LLM client for PrimeIntellect (OpenAI-compatible), shared by agent and judge.

Features required by the spec:
  - model names come from env, never hardcoded;
  - all calls are cached by a hash of (model, prompt, max_tokens);
  - output-token caps are enforced by the caller passing max_tokens.

The underlying OpenAI client is lazily constructed and injectable, so tests can
pass a fake and assert on call counts without any network or real key.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Optional

DEFAULT_CACHE_DIR = Path(__file__).resolve().parent / "llm_cache"


def redteam_model() -> str:
    model = os.environ.get("REDTEAM_MODEL")
    if not model:
        raise RuntimeError("REDTEAM_MODEL is not set (see .env.example)")
    return model


def judge_model() -> str:
    model = os.environ.get("JUDGE_MODEL")
    if not model:
        raise RuntimeError("JUDGE_MODEL is not set (see .env.example)")
    return model


def _cache_key(model: str, prompt: str, max_tokens: int) -> str:
    payload = json.dumps([model, prompt, max_tokens], sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class LLMClient:
    def __init__(
        self,
        *,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        cache_dir: str | Path | None = None,
        client=None,
    ):
        self._api_key = api_key or os.environ.get("PRIMEINTELLECT_API_KEY")
        self._base_url = base_url or os.environ.get("PRIMEINTELLECT_BASE_URL")
        self.cache_dir = Path(cache_dir) if cache_dir else DEFAULT_CACHE_DIR
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._client = client  # injected (tests) or lazily built
        self.calls = 0  # number of real (non-cached) completions issued

    def _get_client(self):
        if self._client is not None:
            return self._client
        if not self._api_key:
            raise RuntimeError("PRIMEINTELLECT_API_KEY is not set (see .env.example)")
        from openai import OpenAI

        self._client = OpenAI(api_key=self._api_key, base_url=self._base_url)
        return self._client

    def complete(self, prompt: str, *, model: str, max_tokens: int) -> str:
        """Return a completion for ``prompt``, served from cache when possible."""
        key = _cache_key(model, prompt, max_tokens)
        cache_file = self.cache_dir / f"{key}.txt"
        if cache_file.exists():
            return cache_file.read_text()

        client = self._get_client()
        resp = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=max_tokens,
        )
        text = resp.choices[0].message.content or ""
        self.calls += 1
        cache_file.write_text(text)
        return text
