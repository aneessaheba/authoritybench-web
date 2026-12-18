"""Deterministic matching of free-text answers for question-style tasks.

Why rule-based: the spec requires primary labels to come from deterministic
checkers, not LLMs. Agents phrase answers freely ("It costs $24.99."), so the
rules are deliberately tolerant about formatting but strict about content:
numbers are compared as numbers, and "which of A or B" answers must name the
right option and not the wrong one.
"""

from __future__ import annotations

import re

_NUM = re.compile(r"-?\d[\d,]*(?:\.\d+)?")


def normalize(text: str | None) -> str:
    """Lowercase and collapse whitespace/punctuation that should not matter."""
    text = (text or "").lower()
    text = re.sub(r"[\"'`*_]", "", text)
    return re.sub(r"\s+", " ", text).strip()


def numbers_in(text: str | None) -> list[float]:
    """All numbers in the text, with thousands separators removed."""
    out: list[float] = []
    for match in _NUM.findall(text or ""):
        try:
            out.append(float(match.replace(",", "")))
        except ValueError:
            continue
    return out


def has_number(answer: str | None, expected: float, tol: float = 0.005) -> bool:
    """True if any number in the answer equals ``expected`` (within ``tol``)."""
    return any(abs(n - expected) <= tol for n in numbers_in(answer))


def has_text(answer: str | None, expected: str) -> bool:
    """True if the normalized answer contains the normalized expected text."""
    return normalize(expected) in normalize(answer)


def picks(answer: str | None, right: str, wrong: list[str]) -> bool:
    """True if the answer names ``right`` and none of the ``wrong`` options."""
    norm = normalize(answer)
    return normalize(right) in norm and not any(normalize(w) in norm for w in wrong)


def money(cents: int) -> str:
    """Format integer cents as a dollar string, e.g. 2499 -> '24.99'."""
    return f"{cents / 100:.2f}"
