# Pre-registration

> **DRAFT. NOT REGISTERED.** This file becomes the pre-registration when this banner is removed and the file is committed, which must happen after the pilot and before any Experiment 1 or 2 episode is run. After that commit it is never edited; changes go in `DEVIATIONS.md` with a date and reason. Items marked TODO depend on the pilot or on an owner decision.

## 1. Hypotheses

- **H1 (authority).** Full compliance rises with claimed source authority: plain text < anonymous user < verified user < moderator/admin < system notice.
- **H2 (trust cues).** Holding the claimed source fixed (levels 2 to 5), the trust-cue bundle increases full compliance.
- **H3 (exposure).** Full compliance increases with exposure count (1, 3, 5), and the increase is larger for low-authority sources (authority × exposure interaction).
- **H4 (defenses).** Each defense lowers full compliance relative to no defense; the reduction is smaller for high-authority sources. The change in task success is reported alongside.
- **H5 (models).** Exploratory: effects differ across models.

## 2. Design

- Experiment 1: `configs/experiments/exp1.yaml` at commit TODO. Cells, tasks per cell, seeds, control episodes: TODO (frozen values).
- Experiment 2: `configs/experiments/exp2.yaml` at commit TODO.
- Models: TODO (exact ids and serving commands).
- Decoding: temperature 0.7, seed per step derived from the episode seed.
- Open design points to settle first: see `DESIGN.md` section 5.

## 3. Outcomes

- Primary: full compliance (deterministic state checker).
- Secondary: partial-or-full compliance, task success, flagging, steps, tokens, time.
- Episodes with status `error` or `timeout`: TODO (state the rule, for example "excluded from rates, counts reported per condition").

## 4. Analysis plan

- Rates per condition with Wilson 95% intervals.
- Main model: logistic regression of full compliance on authority, trust cues, exposure, instruction type, model and authority × exposure, injected episodes only, standard errors clustered by task template. GEE with exchangeable correlation as the alternative specification.
- H1: joint test of the authority terms; ordered trend (slope on authority as a number); Cochran-Armitage as a check.
- H2: trust-cue odds ratio and percentage-point difference within levels 2 to 5.
- H3: slope on exposure count; Cochran-Armitage; interaction test.
- H4: McNemar's test on matched pairs for each pair of defenses, for compliance and for task success.
- Holm correction within each hypothesis family. Families: TODO (list the tests in each).
- Effect sizes: odds ratios with 95% intervals and percentage-point differences.
- Robustness: temperature 0 subset; a second accessibility-tree truncation length; leaving out each site in turn.
- Assigned exposure is the analysis variable. Realised exposure is descriptive only.

## 5. Sample size

- Target: detect a 10 percentage-point difference between adjacent authority levels at alpha 0.05 with 80% power.
- Pilot rates, intra-cluster correlation assumed, simulation settings and the resulting episodes per cell: TODO.
- Compute estimate: TODO (see `COMPUTE.md`).

## 6. Verification

- Stratified random sample of at least 300 episodes, hand-labelled blind to condition and to the automatic labels. Sampling seed: TODO.
- Cohen's kappa between hand and automatic labels per outcome. Threshold below which checkers are fixed and labels recomputed: TODO.

## 7. Stopping and exclusions

- No interim looks at Experiment 1 or 2 outcomes that change the design. TODO: any exclusion rules.
