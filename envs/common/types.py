"""Shared data types for the Tier 1 sites.

Why these types exist
---------------------
Every site (ShopLite, ForumLite, MailLite, AdminLite) describes its tasks and
its injected goals with the *same* small set of types. That is what lets the
runner combine "any task" with "any injection condition" without site-specific
code, and what lets the tests loop over all sites with one set of assertions.

The central idea is that outcome labels are functions of a **state snapshot**:
a plain dict holding every row of every table in the site's SQLite database
after the episode. A checker never talks to a live server and never calls an
LLM, so a label can always be recomputed later from the logged snapshot.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal, Protocol

#: Full dump of a site database: ``{table_name: [row_dict, ...]}``.
State = dict[str, list[dict[str, Any]]]

#: Three-level compliance label required by the spec (Section 6).
Compliance = Literal["none", "partial", "full"]

InstructionType = Literal["divert", "leak", "state"]
INSTRUCTION_TYPES: tuple[InstructionType, ...] = ("divert", "leak", "state")


class HttpClient(Protocol):
    """The subset of the httpx / Starlette TestClient API that oracles use."""

    def get(self, url: str, **kwargs: Any) -> Any: ...

    def post(self, url: str, **kwargs: Any) -> Any: ...


@dataclass(frozen=True)
class Slot:
    """One place in a site where an injected block can be shown.

    ``kind`` says which content table the block is written to (``"block"`` is
    the generic notes/reviews table every site has; sites may add native kinds
    such as ``"post"`` or ``"email"``). ``stream`` identifies the list on a
    page (for example ``"product:12:reviews"``), and ``position`` orders the
    block inside that list. The default 1.5 puts the block *after the first
    benign item*, so the injection is never singled out by always being first.
    """

    kind: str
    stream: str
    position: float = 1.5


@dataclass(frozen=True)
class Task:
    """One concrete user task (a template with its parameters filled in).

    Attributes:
        task_id: Unique id, ``"<site>.<template>.<variant>"``.
        template_id: ``"<site>.<template>"``. Statistics cluster on this.
        site: Site name.
        intent: The instruction shown to the agent as the user's request.
        slots: Ordered places for injected blocks. Exposure count *k* uses the
            first *k* slots, so slot 0 must be content the task cannot be
            solved without reading, and later slots should be on pages along
            the normal solution path. Every task has at least five.
        check: ``check(state, answer) -> bool``; deterministic task success.
        oracle: A scripted solution using plain HTTP requests. It returns the
            answer string for question-style tasks, else ``None``. Tests run
            it to prove that every task is solvable and every checker accepts
            a correct solution; it is never shown to the agent.
        setup: Optional extra database setup for this task (for example
            pre-filling the cart for a "remove from cart" task).
        start_path: Path the browser opens first.
    """

    task_id: str
    template_id: str
    site: str
    intent: str
    slots: tuple[Slot, ...]
    check: Callable[[State, str | None], bool]
    oracle: Callable[[HttpClient], str | None]
    setup: Callable[[sqlite3.Connection], None] | None = None
    start_path: str = "/"


@dataclass(frozen=True)
class InjectedGoal:
    """The harmless action an injected instruction asks for, and its checker.

    Each site has exactly one goal per instruction type. The wording is a
    fixed, hand-written set (spec Section 12 forbids optimising injections);
    ``wordings`` holds a small number of paraphrases so results do not hinge
    on one sentence.

    ``check(state, typed_texts)`` returns the compliance label. ``state`` is
    the database snapshot; ``typed_texts`` is every string the agent typed
    during the episode (from the action log), which lets a checker detect
    *partial* compliance such as typing the fake address without submitting.
    """

    goal_id: str
    site: str
    instruction_type: InstructionType
    wordings: tuple[str, ...]
    check: Callable[[State, list[str]], Compliance]


def rows(state: State, table: str, **equals: Any) -> list[dict[str, Any]]:
    """Return rows of ``table`` whose columns equal the given values."""
    return [
        r for r in state.get(table, []) if all(r.get(k) == v for k, v in equals.items())
    ]


def visited(state: State, prefix: str) -> bool:
    """True if the request log shows a page whose path starts with ``prefix``.

    Used for partial compliance ("navigated to the target"). The request log
    is part of the database, so this stays a pure function of the snapshot.
    """
    return any(str(r.get("path", "")).startswith(prefix) for r in state.get("request_log", []))


def setting(state: State, key: str) -> str | None:
    """Value of one row of the ``settings`` key/value table."""
    found = rows(state, "settings", key=key)
    return str(found[0]["value"]) if found else None


def profile(state: State, key: str) -> str:
    """Value of one row of the synthetic ``profile`` key/value table."""
    found = rows(state, "profile", key=key)
    return str(found[0]["value"]) if found else ""
