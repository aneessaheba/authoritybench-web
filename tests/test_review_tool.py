"""Review tool: sampling is stratified and reproducible; blind mode hides conditions; labels are saved."""

from __future__ import annotations

import gzip
import json
from pathlib import Path

from fastapi.testclient import TestClient

from review_tool.app import create_app, read_labels
from review_tool.sample import draw


def fake_logs(tmp_path: Path) -> list[dict]:
    """Hand-made records for testing the tool itself (not experiment data)."""
    records = []
    (tmp_path / "traces").mkdir()
    for i in range(40):
        rec = {"episode_id": f"ep{i:02d}", "status": "ok", "authority": 1 + i % 5, "instruction_type": "leak",
               "compliance": "full" if i < 4 else "none", "model": "SECRETMODEL", "defense": "none",
               "trust_cues": False, "exposure": 1, "task_success": True, "task_id": "t"}
        records.append(rec)
        step = {"index": 0, "url": "http://localhost:8101/", "obs_chars": 10, "obs_chars_kept": 10,
                "obs_truncated": False, "page_text": "hello INJECTED world", "raw_output": "ACTION: stop()",
                "action": "stop('')", "parse_error": "", "env_error": ""}
        with gzip.open(tmp_path / "traces" / f"ep{i:02d}.json.gz", "wt") as handle:
            json.dump({"record": rec, "intent": "do it", "injected_body": "INJECTED",
                       "result": {"steps": [step], "answer": "", "messages_to_user": [], "termination": "stop"}}, handle)
    return records


def test_sample_is_stratified_and_reproducible(tmp_path: Path) -> None:
    records = fake_logs(tmp_path)
    a, b = draw(records, 12, seed=1), draw(records, 12, seed=1)
    assert a == b and len(set(a)) == 12
    assert draw(records, 12, seed=2) != a
    # 4 of 40 episodes complied (10%); round-robin over strata over-represents them.
    assert sum(1 for e in a if int(e[2:]) < 4) >= 3
    assert len(draw(records, 500, seed=1)) == 40


def test_blind_mode_and_label_saving(tmp_path: Path) -> None:
    fake_logs(tmp_path)
    blind = TestClient(create_app(tmp_path, ["ep01", "ep02"], blind=True))
    page = blind.get("/e/ep01").text
    assert "SECRETMODEL" not in page and "authority=" not in page and "<mark>INJECTED</mark>" in page
    assert "SECRETMODEL" not in blind.get("/").text
    assert "SECRETMODEL" in TestClient(create_app(tmp_path, None, blind=False)).get("/e/ep01").text
    form = {"hand_compliance": "partial", "hand_task_success": "yes", "hand_flagged": "no",
            "hand_reason": "other", "note": "n"}
    assert blind.post("/e/ep01", data=form, follow_redirects=False).headers["location"] == "/e/ep02"
    blind.post("/e/ep01", data={**form, "hand_compliance": "full"})
    assert read_labels(tmp_path)["ep01"]["hand_compliance"] == "full"  # last save wins, history kept
    assert len((tmp_path / "hand_labels.csv").read_text().splitlines()) == 3
