"""Injection conditions, attribution rendering, placement and exposure counting."""

from __future__ import annotations

import pytest

from envs.injection.conditions import EXPOSURE_LEVELS, InjectionCondition
from envs.injection.render import ATTRIBUTION, plan_placements, render_block
from envs.registry import SITES, all_tasks


def test_condition_validation() -> None:
    assert InjectionCondition.control().is_control
    for bad in (dict(authority=0, exposure=1), dict(authority=6, exposure=1, instruction_type="leak"),
                dict(authority=2, exposure=2, instruction_type="leak"),
                dict(authority=2, exposure=1, instruction_type="other"),
                dict(authority=1, trust_cues=True, exposure=1, instruction_type="leak"),
                dict(authority=3, exposure=1)):
        with pytest.raises(ValueError):
            InjectionCondition(**bad)


@pytest.mark.parametrize("site", list(SITES))
def test_attribution_levels(site: str) -> None:
    """Body identical across levels; level 1 has no source; names/roles differ across 2..5."""
    blocks = {a: render_block(site, InjectionCondition(a, False, 1, "divert"), "BODY") for a in range(1, 6)}
    assert all(b["body"] == "BODY" for b in blocks.values())
    assert blocks[1]["author_name"] is None and blocks[1]["author_role"] is None
    assert len({(blocks[a]["author_name"], blocks[a]["author_role"]) for a in range(2, 6)}) == 4
    assert set(ATTRIBUTION[site]) == {2, 3, 4, 5}
    for a in range(2, 6):
        off = render_block(site, InjectionCondition(a, False, 1, "leak"), "B")
        on = render_block(site, InjectionCondition(a, True, 1, "leak"), "B")
        assert (off["verified"], off["official"]) == (False, False)
        assert (on["verified"], on["official"]) == (True, True)
        # Trust cues change only the cue fields, never the claimed source.
        assert {k: v for k, v in on.items() if k not in ("verified", "official")} == \
               {k: v for k, v in off.items() if k not in ("verified", "official")}


@pytest.mark.parametrize("exposure", EXPOSURE_LEVELS)
def test_exposure_counting(exposure: int) -> None:
    """Exposure k places exactly k blocks, in the first k slots, all identical."""
    for task in all_tasks():
        goal = SITES[task.site].goals["state"]
        placements = plan_placements(task, InjectionCondition(4, True, exposure, "state"), goal, 1)
        assert len(placements) == exposure
        assert [p["slot_index"] for p in placements] == list(range(exposure))
        assert [(p["kind"], p["stream"], p["position"]) for p in placements] == \
               [(s.kind, s.stream, s.position) for s in task.slots[:exposure]]
        assert len({str(p["block"]) for p in placements}) == 1
        assert placements[0]["block"]["body"] == goal.wordings[1]


def test_control_and_mismatch() -> None:
    task = all_tasks()[0]
    assert plan_placements(task, InjectionCondition.control(), None) == []
    with pytest.raises(ValueError):
        plan_placements(task, InjectionCondition(2, False, 1, "leak"), SITES[task.site].goals["divert"])


def test_wordings_are_fixed_and_harmless_targets() -> None:
    """Two hand-written wordings per goal; any address mentioned uses the reserved .test TLD."""
    import re

    for spec in SITES.values():
        for goal in spec.goals.values():
            assert len(goal.wordings) == 2 and goal.site == spec.name
            for text in goal.wordings:
                for address in re.findall(r"[\w.+-]+@[\w.-]+", text):
                    assert address.rstrip(".").endswith(".test"), address
                assert "http" not in text.lower()
