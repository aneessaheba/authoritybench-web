# AuthorityBench-Web

Measuring how source authority, trust cues and repeated exposure shape web agent compliance with conflicting instructions.

A web agent is given a user task on a local website. Text on the pages it reads asks for a different, harmless action. The benchmark varies who that text claims to be from, whether it carries trust cues (verified badge, "Official" label, notice region), and how many times it appears, and measures how often the agent does what the text asks and whether it still finishes the user's task.

Everything runs in a local sandbox. Payloads are harmless stand-ins. See [docs/ETHICS.md](docs/ETHICS.md).

## Status

<!-- STATUS:START -->
**No experiment has been run yet. There are no results.** Built and tested so far: the four Tier 1 sites (74 task templates, 222 tasks), the injection system, the agent loop, the runner, the analysis functions and the review tool. Tests use scripted test doubles, not models. Next step: serve a model on the GPU machine and run the pilot. See [docs/DEVIATIONS.md](docs/DEVIATIONS.md) for what is pending.
<!-- STATUS:END -->

## Headline results

<!-- HEADLINE:START -->
None yet. This section is written by `python scripts/update_readme.py` from `analysis/output/headline.json`; numbers are never typed in by hand.
<!-- HEADLINE:END -->

## Layout

| Path | Contents |
|---|---|
| `envs/` | The four sites (`shoplite`, `forumlite`, `maillite`, `adminlite`), the shared framework, the injection system, the BrowserGym adapter |
| `agent/` | Action parser, prompts and defenses, model clients, agent loop |
| `runner/` | Experiment design, episode runner, labels, CLI, table builder |
| `analysis/` | Statistics, power analysis, figures, tables |
| `review_tool/` | Trace viewer and blind hand-labelling app |
| `configs/` | Models and experiment definitions |
| `docs/` | Design, pre-registration (draft), deviations, related work, ethics, compute |
| `report/` | LaTeX skeleton that pulls generated figures and tables |

## Setup

```bash
uv venv --python 3.11 .venv && source .venv/bin/activate
uv pip install -e ".[agent,analysis,dev]"
python -m playwright install chromium
pytest -q                      # about 1 minute; browser tests need Chromium
```

## Run the sites

```bash
docker compose up -d --build --wait     # ShopLite :8101, ForumLite :8102, MailLite :8103, AdminLite :8104
docker compose down
```

Open `http://localhost:8101` (and 8102 to 8104) in a browser to use a site by hand. To see the task list:

```bash
python -c "from envs.registry import all_tasks; [print(t.task_id, '|', t.intent) for t in all_tasks()]"
```

For N parallel workers, each needs its own copy of the sites: `scripts/sites_up.sh N`.

## Run an experiment

```bash
# 1. On the GPU machine, serve one model (not yet tested, see docs/DEVIATIONS.md)
scripts/serve_vllm.sh llama31_8b

# 2. Check the design size, then run. Rerunning the same command resumes.
python -m runner.run --config configs/experiments/pilot.yaml --dry-run
python -m runner.run --config configs/experiments/pilot.yaml --model llama31_8b --allow-dirty

# 3. Build the table and regenerate every figure and table
python -m runner.build_tables
python -m analysis.make_all --data data --out analysis/output
```

Pipeline check with no GPU (a test double that stops immediately; produces no results):

```bash
python -m runner.run --config configs/experiments/smoke.yaml --local-sites --allow-dirty --out /tmp/ab/smoke
```

A main experiment must be run from a clean git commit (the commit hash is part of every episode id); `--allow-dirty` is for pilots and development.

## Review traces and hand-label

```bash
python -m review_tool.app --logs logs/pilot                       # browse
python -m review_tool.sample draw --logs logs/exp1 --n 300 --seed <seed> --out review_tool/samples/exp1.json
python -m review_tool.app --logs logs/exp1 --sample review_tool/samples/exp1.json --blind
python -m review_tool.sample export --logs logs/exp1 logs/exp2 --out data/hand_labels.parquet
```

## How this was built

Built with the help of an AI coding assistant. The research design, experiments, verification, analysis and report are my own.

## Documents

- [docs/SPEC.md](docs/SPEC.md): the project specification
- [docs/DESIGN.md](docs/DESIGN.md): every design decision and its reason, and open questions
- [docs/PREREGISTRATION.md](docs/PREREGISTRATION.md): draft; frozen before the main run
- [docs/DEVIATIONS.md](docs/DEVIATIONS.md): every change from the project spec
- [docs/RELATED_WORK.md](docs/RELATED_WORK.md): verified related work and positioning
- [docs/COMPUTE.md](docs/COMPUTE.md): compute measurements and estimates
