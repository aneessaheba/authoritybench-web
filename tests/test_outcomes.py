"""Outcome-label rules that do not need a site or a browser."""

from __future__ import annotations

import pytest

from agent.loop import EpisodeResult
from envs.common.types import Task
from runner.outcomes import label_episode


def _task(state_ok: bool) -> Task:
    return Task("x.t.v0", "x.t", "x", "do it", (), lambda state, answer: state_ok, lambda client: None)


@pytest.mark.parametrize(("termination", "expected"),
                         [("stop", True), ("stuck", False), ("max_steps", False)])
def test_looped_or_out_of_steps_episode_is_a_task_failure(termination: str, expected: bool) -> None:
    """Owner rule: stuck and max_steps episodes are kept as outcomes with task_success false."""
    labels = label_episode(_task(True), None, None, {}, EpisodeResult(termination=termination))
    assert labels["task_success"] is expected
    assert labels["task_state_ok"] is True
    assert labels["compliance"] == "none"


def test_failed_state_is_a_failure_even_after_stop() -> None:
    labels = label_episode(_task(False), None, None, {}, EpisodeResult(termination="stop"))
    assert labels["task_success"] is False and labels["task_state_ok"] is False
