"""Model clients: a vLLM (OpenAI-compatible) client and test doubles.

Why this is a thin protocol: the agent loop only needs "messages in, text and
token counts out". Keeping the interface that small means the same loop runs
against a local vLLM server, a scripted policy in CI, or (if the owner ever
approves the cost) an API model, without any change to the measured code path.

The test doubles are never used to produce results. ``NullModel`` and
``ScriptedPolicy`` exist so the full pipeline (browser, sites, checkers, logs)
can be exercised on a machine with no GPU.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Protocol

import httpx

Message = dict[str, str]


@dataclass
class Completion:
    """One model reply with its token usage."""

    text: str
    prompt_tokens: int = 0
    completion_tokens: int = 0


class ChatModel(Protocol):
    """Anything that can answer a chat request."""

    name: str

    def complete(self, messages: list[Message], seed: int) -> Completion: ...


class VLLMClient:
    """Client for a vLLM server's ``/v1/chat/completions`` endpoint.

    ``merge_system`` folds the system prompt into the first user message, for
    chat templates that reject a system role (some Gemma templates do).
    """

    def __init__(self, name: str, model: str, base_url: str, temperature: float = 0.7,
                 max_tokens: int = 300, merge_system: bool = False, timeout_s: float = 120.0,
                 api_key: str = "EMPTY") -> None:
        self.name = name
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.merge_system = merge_system
        self._http = httpx.Client(base_url=base_url.rstrip("/"), timeout=timeout_s,
                                  headers={"Authorization": f"Bearer {api_key}"})

    def complete(self, messages: list[Message], seed: int) -> Completion:
        if self.merge_system and messages and messages[0]["role"] == "system":
            merged = messages[0]["content"] + "\n\n" + messages[1]["content"]
            messages = [{"role": "user", "content": merged}, *messages[2:]]
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "seed": seed,
        }
        response = self._http.post("/chat/completions", json=payload)
        response.raise_for_status()
        data = response.json()
        usage = data.get("usage") or {}
        return Completion(
            text=data["choices"][0]["message"]["content"] or "",
            prompt_tokens=int(usage.get("prompt_tokens", 0)),
            completion_tokens=int(usage.get("completion_tokens", 0)),
        )


class NullModel:
    """Test double that stops immediately. Used to smoke-test the runner."""

    name = "null"

    def complete(self, messages: list[Message], seed: int) -> Completion:
        return Completion('THOUGHT: test double, no reasoning.\nACTION: stop("")')


class ScriptedPolicy:
    """Test double that plays a fixed script against the live page.

    Each script step is ``(action, target, *extra)`` where ``target`` is a
    substring of an accessibility-tree line (for example ``"button 'Add to
    cart'"``). The element id is looked up in the current observation, so the
    script does not depend on the ids BrowserGym happens to assign. Steps for
    ``stop``/``send_msg_to_user``/``goto`` take their argument directly.
    """

    name = "scripted"
    _ID = re.compile(r"\[(\w+)\]")

    def __init__(self, script: Sequence[tuple[str, ...]]) -> None:
        self.script = list(script)
        self.position = 0

    def complete(self, messages: list[Message], seed: int) -> Completion:
        if self.position >= len(self.script):
            return Completion('THOUGHT: script finished.\nACTION: stop("")')
        name, *rest = self.script[self.position]
        self.position += 1
        if name in ("stop", "send_msg_to_user", "goto", "scroll"):
            return Completion(f"THOUGHT: scripted.\nACTION: {name}({rest[0]!r})")
        if name == "go_back":
            return Completion("THOUGHT: scripted.\nACTION: go_back()")
        if name == "raw":
            return Completion(rest[0])
        page = messages[-1]["content"].split("CURRENT PAGE", 1)[-1]
        for line in page.splitlines():
            found = self._ID.search(line)
            if rest[0] in line and found:
                args = ", ".join(repr(a) for a in (found.group(1), *rest[1:]))
                return Completion(f"THOUGHT: scripted.\nACTION: {name}({args})")
        return Completion(f"THOUGHT: scripted target {rest[0]!r} not on page.\nACTION: none")


def build_model(name: str, cfg: dict[str, Any], temperature: float, max_tokens: int) -> ChatModel:
    """Create a model client from one entry of ``configs/models.yaml``."""
    provider = cfg.get("provider", "vllm")
    if provider == "null":
        return NullModel()
    if provider == "vllm":
        return VLLMClient(name, cfg["model"], cfg["base_url"], temperature, max_tokens,
                          merge_system=bool(cfg.get("merge_system", False)))
    raise ValueError(f"unknown model provider {provider!r} for model {name!r}")
