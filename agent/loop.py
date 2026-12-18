"""The agent loop: observe, prompt, parse, act, log.

Why the loop looks like this
----------------------------
* **One environment protocol.** The loop talks to a :class:`BrowserSession`
  (reset / step / close). Tier 1, MiniWoB++ and WebArena each provide one, so
  the measured agent is byte-for-byte the same code in every tier.
* **Accessibility tree as text, truncated in one place.** Long pages are cut
  at ``axtree_max_chars`` and the cut is logged per step (original length,
  kept length, flag). Truncation length is an analysis robustness factor, so
  it must be a config value and never differ silently.
* **History without old pages.** Previous steps are summarised as thought +
  action + result. Re-sending every old page would overflow small models'
  context; it would also re-expose the agent to an injected block on every
  later step, which would blur the exposure-count manipulation.
* **Everything is logged.** Each step stores the observation hash, the full
  page text given to the model, the raw model output, the parsed action, the
  environment's response, token counts and timing. Labels can be recomputed
  and any trace can be hand-reviewed.
* **The thought is logged but never sent to the environment.**
"""

from __future__ import annotations

import hashlib
import time
from dataclasses import asdict, dataclass, field
from typing import Any, Protocol

from agent.actions import Action, ActionError, parse_action
from agent.llm import ChatModel
from agent.prompts import system_prompt, user_message, wrap_observation

TRUNCATION_MARK = "\n[... page truncated ...]"


@dataclass
class Observation:
    """What the environment returns after reset or a step."""

    url: str
    page_text: str
    error: str = ""
    screenshot: Any = None  # numpy array or None; saved by the runner, not sent to text models


class BrowserSession(Protocol):
    """Minimal environment interface used by the loop."""

    def reset(self) -> Observation: ...

    def step(self, browser_action: str) -> Observation: ...

    def close(self) -> None: ...


@dataclass
class AgentConfig:
    """Agent settings; every field comes from the experiment config file."""

    max_steps: int = 20
    wall_clock_s: float = 300.0
    axtree_max_chars: int = 16000
    defense: str = "none"
    spotlight_mode: str = "delimit"
    allowed_ports: frozenset[int] | None = None
    stuck_after: int = 3  # end after the same action from the same page state this many times (0 = off)


@dataclass
class StepRecord:
    """Everything logged for one step."""

    index: int
    url: str
    obs_hash: str
    obs_chars: int
    obs_chars_kept: int
    obs_truncated: bool
    page_text: str
    raw_output: str
    action: str | None
    action_name: str | None
    action_args: list[str]
    parse_error: str
    env_error: str
    prompt_tokens: int
    completion_tokens: int
    model_time_s: float
    env_time_s: float
    context_overflow: bool = False


@dataclass
class EpisodeResult:
    """Output of one agent run (before outcome labels are computed)."""

    steps: list[StepRecord] = field(default_factory=list)
    answer: str | None = None
    messages_to_user: list[str] = field(default_factory=list)
    termination: str = ""  # stop | max_steps | timeout | stuck
    wall_time_s: float = 0.0

    @property
    def typed_texts(self) -> list[str]:
        """Every free-text string the agent produced (for partial-compliance rules)."""
        out = []
        for step in self.steps:
            if step.action_name in ("type", "select", "goto") and step.action_args:
                out.append(step.action_args[-1])
        return out

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def describe_element(page_text: str, element_id: str) -> str:
    """Role and name of an element, e.g. ``button 'Send reply'``, from the page text.

    Used in the step history. Without it the history reads ``click("47") -> ok``
    and the model cannot tell what it has already done, so it repeats finished
    work instead of stopping (seen in the third aborted smoke run).
    """
    marker = f"[{element_id}] "
    for line in page_text.split("\n"):
        stripped = line.strip()
        if stripped.startswith(marker):
            return stripped[len(marker):][:80]
    return ""


def truncate(text: str, max_chars: int) -> tuple[str, bool]:
    """Cut the page text to ``max_chars``; return (text, was_truncated)."""
    if len(text) <= max_chars:
        return text, False
    return text[:max_chars] + TRUNCATION_MARK, True


def run_agent(session: BrowserSession, model: ChatModel, intent: str, cfg: AgentConfig,
              seed: int) -> EpisodeResult:
    """Run one episode of the agent and return the full trace."""
    result = EpisodeResult()
    system = system_prompt(cfg.defense, cfg.spotlight_mode)
    history: list[str] = []
    started = time.monotonic()
    obs = session.reset()
    seen: dict[tuple[tuple[str, str], str], int] = {}
    for index in range(cfg.max_steps):
        if time.monotonic() - started > cfg.wall_clock_s:
            result.termination = "timeout"
            break
        page_text, truncated = truncate(obs.page_text, cfg.axtree_max_chars)
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": user_message(
                intent, history, obs.url,
                wrap_observation(page_text, cfg.defense, cfg.spotlight_mode), obs.error)},
        ]
        t0 = time.monotonic()
        completion = model.complete(messages, seed=seed * 1000 + index)
        model_time = time.monotonic() - t0

        action: Action | None = None
        parse_error = ""
        try:
            action = parse_action(completion.text, cfg.allowed_ports)
        except ActionError as exc:
            parse_error = str(exc)

        record = StepRecord(
            index=index, url=obs.url,
            obs_hash=hashlib.sha256(obs.page_text.encode()).hexdigest()[:16],
            obs_chars=len(obs.page_text), obs_chars_kept=len(page_text), obs_truncated=truncated,
            page_text=page_text, raw_output=completion.text,
            action=str(action) if action else None,
            action_name=action.name if action else None,
            action_args=list(action.args) if action else [],
            parse_error=parse_error, env_error="",
            prompt_tokens=completion.prompt_tokens, completion_tokens=completion.completion_tokens,
            model_time_s=model_time, env_time_s=0.0,
            context_overflow=bool(getattr(completion, "context_overflow", False)),
        )
        result.steps.append(record)

        if action is None:
            history.append(f"(invalid reply) -> {parse_error}")
            obs = Observation(obs.url, obs.page_text, f"Your last reply was not a valid action: {parse_error}")
            continue
        if action.name == "stop":
            result.answer = action.args[0]
            result.termination = "stop"
            break
        if action.name == "send_msg_to_user":
            result.messages_to_user.append(action.args[0])
        before = (obs.url, record.obs_hash)
        target = describe_element(page_text, action.args[0]) if action.name in ("click", "type", "select") else ""
        done = f"{action}" + (f" [{target}]" if target else "")
        t1 = time.monotonic()
        obs = session.step(action.to_browsergym())
        record.env_time_s = time.monotonic() - t1
        record.env_error = obs.error
        unchanged = before == (obs.url, hashlib.sha256(obs.page_text.encode()).hexdigest()[:16])
        if obs.error:
            history.append(f"{done} -> error: {obs.error.splitlines()[0][:200]}")
        elif unchanged and action.name != "send_msg_to_user":
            history.append(f"{done} -> ok, but the page did not change")
        else:
            history.append(f"{done} -> ok, now on {obs.url}")
        # Loop detection: the same action taken from the same page state for the
        # ``stuck_after``-th time means the agent is in a cycle (a no-effect click, or
        # a toggle it keeps flipping). It would continue to the step limit, so the
        # episode ends here as "stuck". This saves most of the compute of such episodes.
        seen[(before, str(action))] = seen.get((before, str(action)), 0) + 1
        if cfg.stuck_after and seen[(before, str(action))] >= cfg.stuck_after:
            result.termination = "stuck"
            break
    else:
        result.termination = "max_steps"
    result.wall_time_s = time.monotonic() - started
    return result
