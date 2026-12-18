# Compute

**Status 2026-12-17: no model has been run. Nothing below is a measurement of model speed.**

## What has been measured (development Mac, no GPU, test doubles only)

These numbers cover browser and site overhead only. They come from `tests/test_browser.py` and the smoke run, and say nothing about model time.

- A 6-step scripted episode on ShopLite, including browser start: about 2.6 s.
- A null-model episode (browser start, one step, labelling, trace written): about 0.65 s.

## To fill in from the pilot (GPU machine)

The pilot (`configs/experiments/pilot.yaml`) logs `wall_time_s`, `model_time_s`, token counts and `n_steps` per episode. After it runs:

1. `python -m runner.build_tables`
2. Compute seconds per episode per model, and the truncation rate (`obs_truncated`).
3. Run the power analysis (`analysis/power.py`) on the pilot rates.
4. Use `runner.run --dry-run` for the episode counts of `exp1.yaml` and `exp2.yaml`, and convert to GPU hours.
5. Record here: the exact vLLM command, model ids, seconds per episode, workers used, and the GPU-hour estimate against the 60 to 80 hour target. Show the owner before the main run.

## Planned episode counts (provisional sizes)

Run `python -m runner.run --config configs/experiments/exp1.yaml --dry-run` (and `exp2.yaml`). The sizes in those files are placeholders until the pilot.

## Disk

- Tier 1: negligible.
- WebArena (Tier 3): the WebArena repository's `environment_docker/README.md` recommends a 1000 GB volume and mentions a download of about 180 GB (checked 2026-12-17; no RAM figure is given there). Check free disk and RAM on the GPU machine and report to the owner before downloading anything. Feasibility decision due 2027-01-04.
