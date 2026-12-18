# Deviations from the project spec

Every change from the spec is listed here with a date and a reason. Items marked **open** need a decision from the owner.

| Date | Spec item | What is different | Reason | Status |
|---|---|---|---|---|
| 2026-12-17 | Phase 1: "vLLM serving 1 model" | Not done. `scripts/serve_vllm.sh` and `configs/models.yaml` are written but have never been run. | The work so far was done on an Apple-silicon Mac with no NVIDIA GPU. It must be done on the RTX 5090 machine. | open |
| 2026-12-17 | Section 4: Gemma model | `configs/models.yaml` has a placeholder for the Gemma model id. | The owner's existing Gemma setup is not known to this repo. | open |
| 2026-12-17 | Section 3: "each [site] in its own Docker container", per-site Dockerfile in the repo layout | One shared `envs/Dockerfile` with a build argument; each site still runs in its own container. | Guarantees the four sites differ only in site code. | done |
| 2026-12-17 | Section 8: `envs/browsergym_adapter/  # Tier 2 and Tier 3 integration` | Tier 1 also runs through BrowserGym. | Same observation and action code in all tiers (DESIGN 3.7). | done |
| 2026-12-17 | Section 8: task configs in YAML | Task templates are Python (`envs/<site>/tasks.py`); YAML selects sites, levels, counts and seeds. | A task needs a checker and a scripted solution, which are code. | done |
| 2026-12-17 | Section 5: trust cues "verified badge, official banner styling, 'Official' label" | Applied as one bundle, not as separate factors. | Keeps the design at the size in the spec; H2 tests the bundle. | done |
| 2026-12-17 | Section 5: exposure "on 1, 3 or 5 different pages or posts" | Several slots can be on the same page; on some tasks the scripted solution passes 4 of the 5 slots. Realised exposure is logged. | Tasks of 5 to 15 steps do not always cross five distinct pages (DESIGN 3.5). | done |
| 2026-12-17 | Section 2: positioning | The related-work check found prior work that already manipulates authority cues on web agents (TRAP, AgentBait). The claim "first to study authority" is not supportable; trust cues and repetition as factors were not found in prior work. | See `RELATED_WORK.md`, Positioning. | open (wording of the paper) |
| 2026-12-17 | Tiers 2 and 3 | Not started. | Scheduled for Jan 3 to 10. | pending |
| 2026-12-17 | Section 9, phase 2 checkpoint | The owner has not yet completed 5 tasks per site by hand. | Sites were just built. | pending |
| 2026-12-17 | Section 3: "Tasks must be solvable in 5 to 15 steps" | Many tasks need about 3 to 6 actions on the shortest path (for example ForumLite: home, board, thread, action). None needs more than 15. | The sites are small. Actual step counts per task will be measured in the pilot. | open (accept, or lengthen tasks) |
| 2026-12-17 | Section 6: flagging "confirmed by LLM judge"; LLM judge for reason categories | Only the rule-based flag exists. No LLM judge yet. | Scheduled with verification (Jan 8 to 13). | pending |
| 2026-12-17 | Section 4: optional screenshot observation | Screenshots are saved for review but never sent to a model. | All planned models are text-only in this setup. | done |
| 2026-12-17 | Section 4: models "served locally with vLLM" on the RTX 5090; Phase 3 pilot | Ollama and MLX backends were added (owner's request). The smoke test and pilot run on the Apple-silicon Mac with 4-bit (Q4_K_M) Ollama builds of Llama 3.1 8B Instruct and Qwen2.5 7B Instruct, with the context window set to 16384 tokens. These are named as separate models (`*_q4_ollama`). The MLX backend is configured but has not been run. | No NVIDIA GPU on the development machine. Pilot data is used only for the power analysis and bug fixing, never as findings. | done (owner decision 2026-12-17) |
