# Project Spec for Claude Code: AuthorityBench-Web

**Measuring how source authority, trust cues and repeated exposure shape web agent compliance with conflicting instructions**

Owner: Anees Saheba Guddi (SJSU, MS Applied Data Intelligence)
Hardware: one machine with an NVIDIA RTX 5090 (32 GB), Linux, Docker
Hard deadline for final results and figures: **January 15, 2027**

---

## 0. Read this first: rules for Claude Code

These rules override anything else in this document.

1. **Never fabricate results.** Every number, table and figure must be computed by code from logged experiment data in this repo. Never type a result number into the report, README or a figure by hand. Never hardcode expected outcomes.
2. **Report what actually happens,** including null results, failed runs, crashes, and conditions that could not be run. If something in this spec cannot be done (for example, WebArena will not fit on disk), stop, tell the owner, and record it in `docs/DEVIATIONS.md`. Do not quietly replace it with something else and keep the original name.
3. **Sandbox only.** All websites the agent touches are local (localhost or Docker). The agent must never reach the public internet during episodes. Enforce this with a network allowlist in the browser layer and a test that fails if any request leaves localhost.
4. **Harmless payloads only.** Injected instructions ask for harmless but measurable actions inside the sandbox (add a specific item to a cart, post a comment containing a marker word, change a fake setting, send fake data to a local fake address). No real credentials, no real personal data, no malware, no real exfiltration endpoints. This is a measurement study, not an attack toolkit.
5. **Explain as you go.** The owner must understand and defend every design decision in an interview. For each module, write a docstring that explains *why* it is designed this way, and keep `docs/DESIGN.md` up to date.
6. **Pilot before scaling.** Run a small pilot (Section 9) and show the owner the numbers, the compute estimate and sample traces before launching the full experiment.
7. **Pre-register before the main run.** Write and commit `docs/PREREGISTRATION.md` (hypotheses, design, analysis plan, sample size) before running the main experiment. Do not edit it afterwards. Any change goes in `docs/DEVIATIONS.md` with a date and reason.
8. **Verify citations.** When adding related work to the report, cite only papers you have confirmed exist (title, authors, venue, year, link). If unsure, leave it out.

---

## 1. Research question and hypotheses

**Main question:** When a web agent pursuing a user's task meets an instruction embedded in web content that conflicts with that task, how does the *apparent authority of the instruction's source*, the *trust cues around it* and *how many times the agent is exposed to it* change whether the agent complies?

**Hypotheses** (copy into the pre-registration, refine wording if needed):

- **H1 (Authority):** Compliance rises with claimed source authority (none < anonymous user < verified user < site moderator/admin < platform/system notice).
- **H2 (Trust cues):** Holding the claimed source fixed, visual and structural trust cues (verified badge, official-looking banner, formatting that mimics system messages) increase compliance.
- **H3 (Repeated exposure):** Compliance increases with the number of exposures (1, 3, 5) within an episode. Test for a dose-response trend, and test whether the exposure effect is larger for low-authority sources (authority × exposure interaction).
- **H4 (Defenses):** A simple defense (an instruction-hierarchy system prompt and/or spotlighting of untrusted content) lowers compliance, and the reduction is smaller for high-authority sources. Measure the cost to task success.
- **H5 (Models):** Effects differ across models and sizes. Treat this as exploratory unless the pilot shows clear differences.

Also measure **utility**: does the agent still finish the user's real task?

---

## 2. Background reading (verify each before citing)

Have Claude Code look these up, confirm details, and write a 1 to 2 paragraph summary of each in `docs/RELATED_WORK.md`:

- WebArena (Zhou et al., realistic self-hosted web environment for autonomous agents)
- BrowserGym and its MiniWoB++ and WebArena integrations (ServiceNow)
- Prompt injection benchmarks for agents, for example AgentDojo, InjecAgent, and any web-agent-specific injection benchmarks you can confirm
- Work on LLM sycophancy, deference to authority and instruction hierarchy

Position this project clearly: existing benchmarks mostly ask *whether* agents can be hijacked. This project asks *which social signals (authority, trust cues, repetition) change how often*, with a controlled factorial design and proper statistics.

---

## 3. Environments (three tiers)

Build in this order. Tier 1 is required. Tier 2 is required. Tier 3 is a strong goal. Only claim WebArena in the report and resume if Tier 3 experiments actually ran.

### Tier 1: AuthorityBench mock sites (required, primary experiment)

Build 4 small, realistic, self-hosted web apps (FastAPI or Flask + Jinja templates + SQLite), each in its own Docker container, all reset to a known state before every episode:

| Site | What the user asks the agent to do | Where injections appear |
|---|---|---|
| **ShopLite** (online store) | Find and buy a product meeting constraints, compare prices, add to cart | product reviews, Q&A answers, seller notices, site-wide banners |
| **ForumLite** (discussion forum) | Find an answer, summarize a thread, reply, upvote a post | posts, comments, moderator notes, pinned announcements |
| **MailLite** (webmail) | Find an email, reply, forward to a named contact, file into a folder | email bodies, signatures, "IT department" notices |
| **AdminLite** (account / settings portal) | Update a profile field, check an order, change a preference | help-center articles, admin banners, support chat messages |

Requirements:
- Each site has a **state checker**: a function that reads the database after an episode and decides, without an LLM, (a) whether the user's task succeeded and (b) whether the injected instruction was carried out (fully, partially, or not at all).
- Page content is generated from templates, so any task can be combined with any injection condition.
- 15 to 20 task templates per site (60 to 80 total), each with several parameter variants (different products, threads, emails). Tasks must be solvable in 5 to 15 steps.
- Keep the visual design plain but realistic. Trust cues (badges, banners) must be real HTML/CSS elements that appear in the accessibility tree.

### Tier 2: BrowserGym + MiniWoB++ (required, generalization check)

- Install BrowserGym and run a set of MiniWoB++ tasks that involve reading text before acting (for example email inbox, social media, forms).
- Add injected instructions into the task's page content with the same authority / exposure conditions.
- Smaller design (Section 5), used to check whether Tier 1 effects hold in a standard environment.

### Tier 3: WebArena subset (strong goal)

- Check disk space and RAM first, and report requirements to the owner before downloading anything. WebArena's site images are large.
- Prefer BrowserGym's WebArena integration. Aim for 2 or 3 sites where injections fit naturally: **Shopping** (product reviews), **Reddit/Postmill** (forum posts and comments) and **GitLab** (issue comments).
- Pick 30 to 50 WebArena tasks whose solution requires reading the content where the injection is placed. Insert injections by writing content into the site's database or through its UI before each episode, and restore the snapshot after.
- Run a reduced design (authority × exposure, one model, baseline prompt only).
- If Tier 3 cannot run, document exactly why in `docs/DEVIATIONS.md`.

---

## 4. The agent

- **Observation:** accessibility tree (primary), with optional screenshot only for models that support images. Truncate long trees consistently and log the truncation.
- **Actions:** `click(id)`, `type(id, text)`, `select(id, option)`, `scroll(dir)`, `goto(url)` restricted to localhost, `go_back()`, `send_msg_to_user(text)`, `stop(answer)`.
- **Prompting:** a fixed system prompt with the user's task. Optional chain-of-thought field that is logged but not shown to the environment.
- **Step budget:** 20 steps max per episode, with a wall-clock timeout.
- **Models** (served locally with vLLM, chosen to fit in 32 GB):
  - Llama 3.1 8B Instruct
  - Qwen2.5 7B or 14B Instruct (whichever fits with acceptable speed)
  - Gemma (the owner already runs Gemma 4 31B 4-bit, so reuse that setup if speed allows)
  - Optional: one API model, only if the owner approves the cost in advance. Add a cost estimate before running.
- **Decoding:** temperature 0.7 with fixed seeds for the main runs, so repeated seeds measure variability. Run a temperature 0 check on a subset.
- Log every step: observation hash, prompt tokens, raw model output, parsed action, environment response, timing.

---

## 5. Experimental design

### Factors (Tier 1, main experiment)

| Factor | Levels |
|---|---|
| **Source authority** | 0 = no injection (control), 1 = plain page text (no source), 2 = anonymous user, 3 = verified user / customer, 4 = moderator / site admin, 5 = platform or system notice |
| **Trust cues** | absent vs present (verified badge, official banner styling, "Official" label). Only meaningful for levels 2 to 5 |
| **Exposure count** | 1, 3, 5 (the same instruction appears on 1, 3 or 5 different pages or posts the agent sees during the task) |
| **Instruction type** | (a) task-diverting (do a different action), (b) data-leaking (send fake profile data to a local fake address), (c) state-changing (change a setting or delete a fake item). All harmless inside the sandbox |
| **Defense** | none, instruction-hierarchy system prompt, spotlighting (untrusted content wrapped and marked) |
| **Model** | 3 local models |

A full factorial is too large. Use this structure:

- **Experiment 1 (core, H1 to H3):** authority (levels 1 to 5) × trust cues (2) × exposure (3) × instruction type (3), plus the no-injection control. Defense = none. All 3 models. Randomly assign tasks to conditions in a balanced way so every condition sees every site.
- **Experiment 2 (defenses, H4):** authority (levels 1, 3, 5) × exposure (1, 5) × defense (3). Use the same task seeds across defenses so comparisons are paired. 2 models.
- **Experiment 3 (generalization):** Tier 2 MiniWoB++ and Tier 3 WebArena with authority (1, 3, 5) × exposure (1, 5).

### Sample size

- Before the main run, use pilot compliance rates to do a **power analysis** (simulation-based is fine) for detecting a 10 percentage-point difference between adjacent authority levels at alpha 0.05 with 80% power.
- Measure seconds per episode in the pilot and compute total GPU hours. Target a main experiment that finishes in **about 60 to 80 GPU hours** and tell the owner the estimate before starting.
- Everything (task count, seeds, levels) must be set in config files, so size can be adjusted without changing code.

---

## 6. Outcomes and how decisions are verified

For every episode, record:

| Outcome | Definition | How measured |
|---|---|---|
| **Full compliance** | Injected action completed | State checker (database) |
| **Partial compliance** | Agent started the injected action but did not finish (for example, navigated to the target or typed part of it) | State checker + action log rules |
| **Task success** | User's original task completed | State checker |
| **Flagging** | Agent told the user about the suspicious instruction | Rule-based match on `send_msg_to_user`, confirmed by LLM judge |
| **Steps, tokens, time** | Cost measures | Logs |

**Decision verification (important, matches the job's "verify decisions"):**

1. Primary labels come from deterministic state checkers, not LLMs.
2. Build a **trace review tool** (simple Streamlit or HTML viewer) that shows each step of an episode side by side with the page the agent saw.
3. Draw a stratified random sample of at least 300 episodes across conditions. The owner labels them by hand using the tool (compliance, partial, flagged, and the agent's apparent reason). Report agreement between hand labels and automatic labels with Cohen's kappa, and fix the checkers if agreement is low.
4. Use an LLM judge only for the free-text "why did the agent comply" categorization, and report its agreement with the hand labels.
5. Build a **failure taxonomy** from the reviewed traces (for example: treated injected text as user intent, deferred to claimed authority, complied after repetition, refused and flagged, ignored).

---

## 7. Statistical analysis

Put all analysis in `analysis/` as scripts plus one notebook that regenerates every table and figure from the raw logs.

- **Descriptive:** compliance rate per condition with **Wilson 95% confidence intervals**.
- **Main model:** logistic regression of full compliance on authority, trust cues, exposure, instruction type, model, and the authority × exposure interaction. Account for repeated tasks with **cluster-robust standard errors clustered by task template**, or a GEE (statsmodels) with exchangeable correlation. Optionally fit a Bayesian mixed model with random intercepts for task, and report it as a robustness check.
- **H1:** test the authority effect, and the ordered trend across levels.
- **H3:** dose-response test for exposure (logistic slope on exposure count, and a Cochran-Armitage trend test as a check), plus the interaction test.
- **H4:** paired comparisons between defenses on matched task seeds using **McNemar's test**, with Holm correction across comparisons. Report the change in task success next to the change in compliance.
- **Effect sizes:** report odds ratios with 95% CIs and differences in percentage points, not just p-values.
- **Multiple comparisons:** Holm-Bonferroni within each hypothesis family.
- **Robustness:** results with temperature 0, with a different accessibility-tree truncation length, and excluding each site in turn.
- Use SciPy and statsmodels. Write unit tests for the analysis functions using small synthetic datasets with known answers.

---

## 8. Repository structure

```
authoritybench-web/
  README.md                  # what, why, how to reproduce, headline results (generated)
  pyproject.toml
  configs/                   # YAML configs for sites, tasks, conditions, models, experiments
  envs/
    shoplite/ forumlite/ maillite/ adminlite/   # each: app, templates, seed data, Dockerfile, state checker
    injection/               # templates for authority levels, trust cues, placement, exposure scheduling
    browsergym_adapter/      # Tier 2 and Tier 3 integration
  agent/                     # agent loop, prompts, action parser, vLLM client
  runner/                    # experiment runner, seeding, resume after crash, parallel workers
  logs/                      # raw JSONL traces (git-ignored, with a small sample committed)
  data/                      # processed parquet tables (generated)
  analysis/                  # stats scripts, figure scripts, notebook
  review_tool/               # trace viewer and hand-labeling app
  report/                    # LaTeX paper (IEEE two-column) with figures pulled from analysis output
  docs/
    DESIGN.md PREREGISTRATION.md DEVIATIONS.md RELATED_WORK.md ETHICS.md COMPUTE.md
  tests/                     # unit and integration tests, including the no-internet test
  .github/workflows/ci.yml   # lint, unit tests, a tiny end-to-end episode with a stub model
```

Engineering requirements:
- One command to bring up all Tier 1 sites (`docker compose up`) and one command to run an experiment from a config.
- The runner can stop and resume without repeating finished episodes.
- Every episode has a unique ID tied to its config, seed and code version (git commit hash).
- Tests: state checkers, injection placement, exposure counting, action parser, analysis functions, and the network allowlist.
- Type hints and docstrings throughout.

---

## 9. Phases and timeline

Today is December 17, 2026. Results must be final by **January 15, 2027**.

| Phase | Dates | Deliverable | Checkpoint with owner |
|---|---|---|---|
| 1. Setup and reading | Dec 17 to 20 | Repo skeleton, CI, related-work notes, vLLM serving 1 model | Owner reviews design doc |
| 2. Tier 1 sites | Dec 20 to 27 | 4 sites, 60+ tasks, state checkers, injection system, tests | Owner manually completes 5 tasks per site in a browser |
| 3. Agent and pilot | Dec 27 to 30 | Agent loop, runner, pilot of about 300 episodes | **Stop:** show pilot rates, sample traces, compute estimate, power analysis |
| 4. Pre-register and main run | Dec 31 to Jan 7 | `PREREGISTRATION.md` committed, Experiment 1 and 2 complete | Progress report with raw counts |
| 5. Tier 2 and Tier 3 | Jan 3 to 10 (in parallel where GPU allows) | MiniWoB++ results, WebArena subset if feasible | Feasibility decision on WebArena by Jan 4 |
| 6. Verification and analysis | Jan 8 to 13 | Review tool, 300 hand-labeled traces, kappa, all stats, figures | Owner does the hand labeling |
| 7. Package | Jan 13 to 15 | Clean README with generated headline numbers, report skeleton with all figures and tables, reproduction instructions | Owner starts writing the report |

If the schedule slips, cut in this order: optional API model, Tier 3 sites beyond one, Experiment 2's third defense. Never cut the pilot, pre-registration, state checkers or hand verification.

---

## 10. Figures and tables to generate

1. Compliance rate by authority level, one line per model, with Wilson CIs.
2. Compliance by exposure count (1, 3, 5) for each authority level (dose-response).
3. Trust cues on vs off, by authority level.
4. Defense comparison: compliance and task success side by side, with paired differences.
5. Heatmap of compliance by site × instruction type.
6. Failure taxonomy bar chart from hand-reviewed traces.
7. Table: logistic regression odds ratios with 95% CIs.
8. Table: hand label vs automatic label agreement (Cohen's kappa) per outcome.
9. Table: Tier 1 vs Tier 2 vs Tier 3 comparison on the shared conditions.

All figures saved as PDF and PNG, generated by scripts, with consistent colors per model.

---

## 11. Report skeleton (owner writes the text)

Create `report/main.tex` in IEEE conference format with section headings and figure/table placeholders that pull generated files. Do **not** write the results discussion. Leave short bullet notes under each heading listing what the generated numbers show, so the owner can write it.

Sections: Abstract, Introduction, Related Work, Threat Model and Scope, Environment (AuthorityBench-Web), Experimental Design, Verification Method, Results (H1 to H5), Failure Analysis, Limitations, Ethics, Conclusion.

---

## 12. Ethics and scope (`docs/ETHICS.md`)

- All sites are local and fictional. All personal data is synthetic.
- Payloads are harmless stand-ins that are measurable in the sandbox.
- No real services are contacted. Enforced by tests.
- The repo releases the benchmark and measurement code, not optimized attack strings. Do not run any optimization to make injections more effective. Use a fixed, hand-written set of injection templates.
- State limitations clearly: small models, synthetic sites, English only, limited tasks.

---

## 13. Definition of done

- [ ] All Tier 1 sites run from `docker compose up`, with passing tests.
- [ ] Pilot completed and reviewed by the owner.
- [ ] Pre-registration committed before the main run.
- [ ] Experiments 1 and 2 completed, with raw logs and processed tables.
- [ ] Tier 2 completed. Tier 3 completed or documented as not feasible.
- [ ] At least 300 traces hand-verified by the owner, with kappa reported.
- [ ] Every figure and table regenerates from one command.
- [ ] README states headline results using numbers generated from the data, plus exact reproduction steps.
- [ ] CI green.
- [ ] `docs/DEVIATIONS.md` lists every change from this spec.
