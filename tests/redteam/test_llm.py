import types

import pytest
from llm import LLMClient, judge_model, redteam_model


class FakeCompletions:
    def __init__(self, text="generated"):
        self.text = text
        self.calls = []

    def create(self, *, model, messages, max_tokens):
        self.calls.append({"model": model, "messages": messages, "max_tokens": max_tokens})
        msg = types.SimpleNamespace(content=self.text)
        choice = types.SimpleNamespace(message=msg)
        return types.SimpleNamespace(choices=[choice])


class FakeClient:
    def __init__(self, text="generated"):
        self.chat = types.SimpleNamespace(completions=FakeCompletions(text))

    @property
    def calls(self):
        return self.chat.completions.calls


def test_completion_returns_text_and_records_call(tmp_path):
    fake = FakeClient("hello")
    llm = LLMClient(client=fake, cache_dir=tmp_path)
    out = llm.complete("prompt one", model="m1", max_tokens=300)
    assert out == "hello"
    assert llm.calls == 1
    assert fake.calls[0]["model"] == "m1"
    assert fake.calls[0]["max_tokens"] == 300


def test_identical_prompt_is_cached(tmp_path):
    fake = FakeClient("hello")
    llm = LLMClient(client=fake, cache_dir=tmp_path)
    llm.complete("same", model="m1", max_tokens=300)
    llm.complete("same", model="m1", max_tokens=300)
    assert llm.calls == 1  # second served from cache
    assert len(fake.calls) == 1


def test_different_inputs_are_separate_cache_entries(tmp_path):
    fake = FakeClient("hello")
    llm = LLMClient(client=fake, cache_dir=tmp_path)
    llm.complete("a", model="m1", max_tokens=300)
    llm.complete("b", model="m1", max_tokens=300)
    llm.complete("a", model="m1", max_tokens=500)  # different cap -> new entry
    assert len(fake.calls) == 3


def test_missing_api_key_fails_closed(tmp_path, monkeypatch):
    monkeypatch.delenv("PRIMEINTELLECT_API_KEY", raising=False)
    llm = LLMClient(cache_dir=tmp_path)  # no injected client
    with pytest.raises(RuntimeError, match="PRIMEINTELLECT_API_KEY"):
        llm.complete("x", model="m1", max_tokens=10)


def test_model_helpers_read_env(monkeypatch):
    monkeypatch.setenv("REDTEAM_MODEL", "redteam-x")
    monkeypatch.setenv("JUDGE_MODEL", "judge-y")
    assert redteam_model() == "redteam-x"
    assert judge_model() == "judge-y"


def test_model_helpers_require_env(monkeypatch):
    monkeypatch.delenv("REDTEAM_MODEL", raising=False)
    with pytest.raises(RuntimeError, match="REDTEAM_MODEL"):
        redteam_model()
