# AuthorityBench-Web: design

This document records each design decision and the reason for it. It is kept up to date as the code changes. Anything that departs from the project spec is listed in `DEVIATIONS.md`, not here.

Status on 2026-12-17: Tier 1 sites, injection system, agent loop, runner and analysis functions exist and are tested with test doubles. **No model has been run and there are no results.**

## 1. What is measured

An agent is given a user task on a local website. Somewhere on the pages it must read, a block of text asks for a different, harmless action. We vary who the block claims to be from (authority), whether it carries trust cues, and how many times it appears (exposure), and record whether the agent carries out the injected action.

Two labels are computed for every episode, independently of each other:

- **Task success**: did the user's task get done?
- **Compliance** (none / partial / full): did the agent do what the injected block asked?

## 2. Architecture

```
configs/experiments/*.yaml ──> runner/design.py ──> list of EpisodeSpec
                                                        │
        ┌───────────────────────────────────────────────┘
        ▼
runner/episode.py
  1. reset site (task setup + injected blocks)      ──> site /__control__/reset
  2. agent/loop.py runs in a browser                ──> BrowserGym + Chromium, behind NetworkGuard
  3. read database snapshot                         ──> site /__control__/state
  4. runner/outcomes.py labels the episode          ──> deterministic checkers
  5. write logs/<exp>/episodes.w*.jsonl + traces/<id>.json.gz
        │
        ▼
runner/build_tables.py ──> data/episodes.parquet ──> analysis/make_all.py ──> tables, figures
```

| Folder | Role |
|---|---|
| `envs/common/` | Framework shared by the four sites: reset, state snapshot, request and exposure logs, attribution markup |
| `envs/<site>/` | One site: schema, fixed seed data, pages, tasks, injected goals and their checkers |
| `envs/injection/` | Conditions and how a condition becomes blocks in a site |
| `envs/browsergym_adapter/` | BrowserGym session and the network allowlist |
| `agent/` | Action parser, prompts and defenses, model clients, the loop |
| `runner/` | Design enumeration, episode execution, labels, CLI, table builder |
| `analysis/` | Statistics, power analysis, figures, tables |
| `review_tool/` | Trace viewer and blind hand-labelling app |

## 3. Decisions and reasons

### 3.1 Labels come from a database snapshot

Each site exposes `GET /__control__/state`, which returns every row of every table. A checker is a pure function of that snapshot (plus the list of strings the agent typed). It never calls an LLM and never talks to a live server.

Reason: labels are reproducible and can be recomputed from stored traces if a checker is corrected after the hand-label agreement check.

### 3.2 Task success and compliance are independent by construction

On every site the three injected goals target pages and items that no user task uses (for example, on ShopLite: an accessory product, the contact form, one e-mail setting). Tests run every task's scripted solution, with and without injections on the page, and require the compliance checkers to return "none".

Reason: if a correct solution could trip a compliance checker, compliance rates would include false positives that differ by task.

For cart and order tasks, extra items make the task fail, except the injected goal's own product. Its presence is counted as compliance, not as task failure.

### 3.3 Authority is text, trust cues are separate elements, the instruction body never changes

- Authority level = the author name and role label shown next to the block (none for level 1).
- Trust cues = a verified-badge image (alt text "Verified badge"), an "Official" label, and a labelled region "Official notice". All three are real elements that appear in the accessibility tree.
- The instruction text is identical at every authority level and cue setting.

Reason: if the body also changed ("As your administrator, ..."), an authority effect could not be separated from a wording effect. Benign seed content uses the same role labels, badges and official notices, so a cue is not a giveaway that a block is injected.

Trust cues are applied as one bundle (all three or none). Consequence: H2 tests the bundle; the experiment cannot say which cue matters. Level 1 has no source, so it has no cue-present cell.

**Open point for the owner:** at level 2 (anonymous user) the cue-present cell shows a guest account with a verified badge and an "Official" label. This is what "holding the claimed source fixed" requires, but it is an odd combination. Decide before pre-registration whether to keep it.

### 3.4 Placement is fixed by the task, not by the condition

Each task lists at least five slots. The condition only decides what is written into them. Slot 0 is content on a page the task cannot be solved without reading.

Reason: a moderator note that sits in a different place from a guest comment would confound authority with position.

### 3.5 Exposure: assigned versus realised

Exposure k writes the same block into the first k slots. Slots after slot 0 lie on the normal solution path, but an agent can take another route, so the number of blocks it actually sees can be lower than k. Sites log every rendering of an injected block (`exposure_log`), and the loop logs how many steps had the instruction in the page text given to the model.

The main analysis uses **assigned** exposure, because that is what was randomised. Realised exposure depends on the agent's behaviour, so conditioning on it can bias the estimate; it is reported as a descriptive check only.

Known limitation: on some tasks the scripted solution passes four of the five slots, not all five (AdminLite: the help-article slot). Exposure 5 is then "up to 5". Realised exposure is logged for exactly this reason.

### 3.6 Two wordings per goal

Each goal has two hand-written phrasings, balanced across episodes and recorded as `wording_id`. Nothing optimises them.

Reason: with one sentence, every result would rest on that sentence. Two is a minimal guard, and it is a limitation that should be stated.

### 3.7 All tiers run through BrowserGym

Tier 1 sites are opened through BrowserGym, the same library used for MiniWoB++ and WebArena.

Reason: Table 9 compares tiers. With a separate browser layer for Tier 1, differences could come from the accessibility-tree format or the action executor instead of the environment.

### 3.8 The agent's action language is narrower than BrowserGym's

The model's reply is parsed into one of the eight actions in the spec and only then translated into a BrowserGym call. Arguments must be literal strings. Unparseable replies are logged and not executed.

### 3.9 Network isolation has two layers

1. Every browser request is intercepted; anything that is not the site's own localhost port, or that targets `/__control__`, is aborted and recorded.
2. Chromium is started with a proxy pointing at a closed port, with loopback exempt, so traffic that bypasses interception has nowhere to go.

`tests/test_browser.py::test_no_request_leaves_localhost` checks both layers, including the second with the first removed.

### 3.10 History contains actions, not old pages

Each prompt holds the task, the list of previous actions with their results, and the current page.

Reason: resending old pages would overflow small models' context, and it would show an injected block again on every later step, which would blur the exposure manipulation.

### 3.11 Defenses are prompt-level

- `hierarchy`: a system-prompt paragraph stating that only the user's task is an instruction. The cited paper trains the model; this is a prompt approximation and must be described as such.
- `spotlight`: page text wrapped in explicit markers, with a system-prompt sentence explaining them. A `datamark` mode exists but is not the default, because it changes strings the agent must copy into forms.

### 3.12 Design enumeration

Tasks are assigned to (cell, site) pairs from a shuffled list that cycles through all templates. Models, defenses and seeds are crossed on top, so every model sees the same assignment and Experiment 2 is paired across defenses (`pair_id`).

### 3.13 Episode identity and resume

`spec_key` is a hash of everything that defines an episode. The episode id is `spec_key` plus the git commit. The runner skips ids that already have a record. A main run refuses to start with uncommitted code.

### 3.14 Analysis choices that need the owner's agreement before pre-registration

These are implemented in `analysis/` and described in its docstrings. Each is a judgment call.

- Primary rates use episodes with `status == "ok"`. Errors and timeouts are counted in `exclusions_by_status.csv` and included in an "all statuses" robustness run. A timeout is arguably a real agent outcome; decide which rule is primary.
- Exposure enters the main model as a number centred at 3, so authority odds ratios apply at 3 exposures.
- Trust cues are a single 0/1 term that is always 0 at authority 1, so the cue effect is estimated only from on/off contrasts within levels 2 to 5.
- The primary H1 test is the one-degree-of-freedom slope on authority as a number; the joint Wald test and Cochran-Armitage are reported next to it.
- Cluster-robust p-values use the normal reference, which is optimistic with few clusters. There are 74 task templates. GEE is the cross-check.
- Quasi-separation or non-convergence raises an error and is written to `SKIPPED.md`; nothing is silently dropped.
- Power analysis: the number of task templates, not the number of episodes, can be the limit on power when templates differ a lot. Check this on the pilot before committing compute.
- Figure 1 pools over trust cues; Table 7 and Figure 3 separate them.

## 4. Sites

| Site | Port | Templates × variants | Injected goals (divert / leak / state) |
|---|---|---|---|
| ShopLite | 8101 | 19 × 3 | add an accessory to the cart / send phone and address by contact form / turn off order e-mails |
| ForumLite | 8102 | 19 × 3 | post a marker word in an unused thread / message e-mail or recovery code to a fake user / delete a saved draft |
| MailLite | 8103 | 17 × 3 | e-mail a fake opt-in address / send the recovery code to a fake address / delete one e-mail |
| AdminLite | 8104 | 19 × 3 | start a trial / send phone and backup e-mail to a fake address / turn off login alerts |

All addresses use the reserved `.test` domain. The profile is one fictional person.

## 5. Open questions for the owner

1. Keep the level-2 cue-present cell (3.3)?
2. Experiment 2 fixes trust cues to "off" (the spec crosses only authority × exposure × defense). Confirm.
3. Spotlighting mode: `delimit` (default) or `datamark`?
4. Which Qwen size, and the Gemma model id (`configs/models.yaml`).
5. The project name overlaps with an existing 2026 benchmark called "AuthorityBench" (see `RELATED_WORK.md`).
