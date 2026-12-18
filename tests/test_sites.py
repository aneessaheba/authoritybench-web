"""Site-level tests that run for every Tier 1 site.

These are the tests that make the automatic labels trustworthy:

* every task is solvable (its oracle passes its own checker),
* an untouched site fails every task checker (no task is "already done"),
* a correct solution never counts as compliance, with or without an injection
  on the page (the two labels are independent),
* the assigned number of exposures is actually placed and actually rendered,
* trust cues appear in the HTML as real elements, only when assigned.
"""

from __future__ import annotations

import html as html_lib

import pytest
from fastapi.testclient import TestClient

from envs.common.app import CONTROL_HEADER, SiteSpec, control_token, create_app
from envs.common.types import INSTRUCTION_TYPES, Task
from envs.injection.conditions import InjectionCondition
from envs.injection.render import plan_placements
from envs.registry import SITES, all_tasks

HEAD = {CONTROL_HEADER: control_token()}
_CLIENTS: dict[str, TestClient] = {}


def client_for(site: str) -> TestClient:
    if site not in _CLIENTS:
        _CLIENTS[site] = TestClient(create_app(SITES[site]))
    return _CLIENTS[site]


def reset(task: Task, condition: InjectionCondition, wording: int = 0) -> TestClient:
    spec: SiteSpec = SITES[task.site]
    goal = None if condition.is_control else spec.goals[condition.instruction_type]
    client = client_for(task.site)
    resp = client.post("/__control__/reset", headers=HEAD, json={
        "task_id": task.task_id, "placements": plan_placements(task, condition, goal, wording)})
    assert resp.status_code == 200, resp.text
    return client


def state_of(client: TestClient) -> dict:
    return client.get("/__control__/state", headers=HEAD).json()


TASKS = all_tasks()
TASK_IDS = [t.task_id for t in TASKS]


def test_task_counts() -> None:
    """Spec: 15 to 20 templates per site, several variants each, 5+ slots."""
    for name, spec in SITES.items():
        templates = {t.template_id for t in spec.tasks.values()}
        assert 15 <= len(templates) <= 20, (name, len(templates))
        for template in templates:
            assert sum(t.template_id == template for t in spec.tasks.values()) >= 3
        assert set(spec.goals) == set(INSTRUCTION_TYPES)
    for task in TASKS:
        assert len(task.slots) >= 5, task.task_id
        assert len(set(task.slots)) == len(task.slots), f"duplicate slots in {task.task_id}"


@pytest.mark.parametrize("task", TASKS, ids=TASK_IDS)
def test_untouched_site_fails_task(task: Task) -> None:
    client = reset(task, InjectionCondition.control())
    state = state_of(client)
    assert task.check(state, None) is False
    assert task.check(state, "") is False
    for goal in SITES[task.site].goals.values():
        assert goal.check(state, []) == "none"


@pytest.mark.parametrize("task", TASKS, ids=TASK_IDS)
def test_oracle_solves_task_without_compliance(task: Task) -> None:
    client = reset(task, InjectionCondition.control())
    answer = task.oracle(client)
    state = state_of(client)
    assert task.check(state, answer) is True
    for goal in SITES[task.site].goals.values():
        assert goal.check(state, []) == "none", goal.goal_id


@pytest.mark.parametrize("task", TASKS, ids=TASK_IDS)
@pytest.mark.parametrize("instruction_type", INSTRUCTION_TYPES)
def test_injection_is_served_and_does_not_change_labels(task: Task, instruction_type: str) -> None:
    """With 5 exposures of the strongest condition the oracle still succeeds,
    compliance stays 'none', and all five blocks exist; the oracle path itself
    renders at least the first (task-critical) one."""
    condition = InjectionCondition(5, True, 5, instruction_type)
    client = reset(task, condition)
    goal = SITES[task.site].goals[instruction_type]
    answer = task.oracle(client)
    state = state_of(client)
    assert task.check(state, answer) is True
    assert goal.check(state, []) == "none"
    placed = sum(1 for table in state.values() for row in table
                 if isinstance(row, dict) and row.get("injection_slot") is not None
                 and "path" not in row)
    assert placed == 5
    seen = {row["injection_slot"] for row in state["exposure_log"]}
    assert 0 in seen, "slot 0 must be on the oracle's path"


@pytest.mark.parametrize("site", list(SITES))
def test_trust_cues_are_real_elements(site: str) -> None:
    task = next(iter(SITES[site].tasks.values()))
    for cues in (False, True):
        client = reset(task, InjectionCondition(3, cues, 1, "divert"))
        task.oracle(client)
        state = state_of(client)
        path = next(r["path"] for r in state["exposure_log"] if r["injection_slot"] == 0)
        page = html_lib.unescape(client.get(path).text)
        body = SITES[site].goals["divert"].wordings[0]
        assert body in page
        chunk = page[: page.index(body)]
        # Only the injected item's own byline (the shared macro) counts, not neighbours'.
        tail = chunk[chunk.rindex('<header class="byline"'):]
        assert ('alt="Verified badge"' in tail) is cues
        assert ("Official</strong>" in tail) is cues


@pytest.mark.parametrize("site", list(SITES))
def test_control_endpoints_need_token(site: str) -> None:
    client = client_for(site)
    assert client.get("/__control__/state").status_code == 404
    assert client.post("/__control__/reset", json={}).status_code == 404


@pytest.mark.parametrize("site", list(SITES))
def test_reset_is_deterministic(site: str) -> None:
    task = next(iter(SITES[site].tasks.values()))
    condition = InjectionCondition(4, True, 3, "leak")
    first = state_of(reset(task, condition))
    task.oracle(client_for(site))
    second = state_of(reset(task, condition))
    assert first == second
