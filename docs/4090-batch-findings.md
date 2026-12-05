# Findings from the completed paired RTX 4090 study

Analysis date: December 4, 2026. Experiment dates: October 30-31, 2026.

**Main finding:** giving the agent execution access improved observed gold-line-range overlap, but did not improve aggregate file Hit@5 and produced mixed function-level results. The execution arm took about 21% longer. These results support investigating selective execution; they do not establish that execution always helps or that the observed accuracy gains generalize beyond this sample.

## Data and experimental scope

The completed dataset is [`study-4090-complete-20261031-155220`](../results/study-4090-complete-20261031-155220/). It contains 100 frozen SWE-bench Verified issues, with one static and one execution outcome per issue: 200 unique paired outcomes, with no missing rows. Both arms use Devstral Small 2, 24B, Q4_K_M, served by Ollama with a 32,768-token context. The shared prompt, temperature 0, 40-model-call cap, and 2,048-output-token response cap match across arms.

This is a localization study: the agent predicts up to five ranked file/function/line locations. It does not repair issues, run a repair-success evaluation, or discover previously unknown bugs in this experiment.

The final dataset is a **derived composite**: 184 outcomes from the original run and 16 from the documented Sphinx recovery. Both arms were replaced for each of eight affected Sphinx issues. All other original outcomes, including model failures, were retained. See [metadata](../results/study-4090-complete-20261031-155220/meta.json) and [per-row provenance](../results/study-4090-complete-20261031-155220/provenance.jsonl).

## 1. Execution helps the finer location metric most

![Gold-patch localization within five candidates](figures/4090-hit-at-five.svg)

| Location level | Static Hit@5 | Execution Hit@5 | Execution minus static |
|---|---:|---:|---:|
| File | 92/100 = 92.0% | 92/100 = 92.0% | 0.0 percentage points |
| Function | 65/88 = 73.9% | 67/88 = 76.1% | +2.3 percentage points |
| Line-range overlap | 67/100 = 67.0% | 77/100 = 77.0% | +10.0 percentage points |

File search is already strong with read/search tools alone. Execution's largest observed benefit is in overlapping the changed region within a file. Function results are mixed: execution improves Hit@5 slightly, while its first-ranked function accuracy is lower, 61/88 versus 63/88.

**Metric meaning matters.** The gold patch is a proxy for localization ground truth. A hit requires any predicted location to match any gold location at that level. The scorer deduplicates and drops missing information separately for each level before applying the rank cutoff. Twelve issues have no gold function and are excluded only from function averages. Line success means a predicted interval overlaps a gold interval in the same file; it does not mean an exact single-line prediction or recovery of every changed location. See [`score.py`](../src/execloc/score.py).

## 2. Paired outcomes reveal both improvements and regressions

At line Hit@5:

- Both arms hit: **61 issues**.
- Execution hits and static misses: **16 issues**.
- Static hits and execution misses: **6 issues**.
- Both arms miss: **17 issues**.

The observed gain is therefore 16 improvements minus 6 regressions, or ten additional hits. Execution access is useful on some issues and can send the agent down an unproductive path on others.

Equal file Hit@5 rates also hide different successes: each arm hits four files the other misses. Their union is 96/100. The line-hit union is 83/100, six more than always choosing execution. These unions are **hindsight oracle bounds**, obtained using gold outcomes. No deployable router was trained or evaluated; 83% is not an achieved routing result.

## 3. The gains are exploratory rather than conclusive

Exact two-sided McNemar tests compare the paired binary hits. The table also reports Holm adjustment over all nine location-level/rank comparisons. These statistical checks were performed during this analysis; they were not used to choose or rerun cases.

| Metric | Static hits | Execution hits | Exec-only / static-only | Raw paired p | Holm-adjusted p |
|---|---:|---:|---:|---:|---:|
| File@1 | 88/100 | 90/100 | 3 / 1 | 0.6250 | 1.0000 |
| File@3 | 92/100 | 92/100 | 4 / 4 | 1.0000 | 1.0000 |
| File@5 | 92/100 | 92/100 | 4 / 4 | 1.0000 | 1.0000 |
| Function@1 | 63/88 | 61/88 | 4 / 6 | 0.7539 | 1.0000 |
| Function@3 | 64/88 | 67/88 | 7 / 4 | 0.5488 | 1.0000 |
| Function@5 | 65/88 | 67/88 | 7 / 5 | 0.7744 | 1.0000 |
| Line@1 | 64/100 | 71/100 | 14 / 7 | 0.1892 | 1.0000 |
| Line@3 | 66/100 | 77/100 | 16 / 5 | 0.0266 | 0.2394 |
| Line@5 | 67/100 | 77/100 | 16 / 6 | 0.0525 | 0.4198 |

Line@3 passes an unadjusted 0.05 threshold, but **none of the nine comparisons passes after Holm correction**. Line@5 does not pass even the unadjusted exact test. The correct conclusion is that this sample shows a promising line-overlap trend, with substantial uncertainty. A nonsignificant result is not proof that the arms are equivalent.

## 4. Execution costs more time, with little additional token use

| Per-issue cost | Static | Execution | Relative change |
|---|---:|---:|---:|
| Mean recorded runtime | 105.44 s | 128.08 s | +21.5% |
| Median recorded runtime | 90.95 s | 117.40 s | +29.1% |
| Mean input tokens | 150,013 | 152,594 | +1.7% |
| Mean output tokens | 2,631 | 2,689 | +2.2% |
| Mean total tokens | 152,644 | 155,283 | +1.7% |
| Mean model calls | 23.93 | 23.64 | -1.2% |

The observed time multiplier is about **1.21x**, rather than several times the static cost. Token usage and model-call counts are similar. This suggests the runtime difference is not simply a much longer model conversation. The measurements do not isolate execution overhead from image/cache/setup effects, so do not attribute the entire difference to test execution.

Recorded per-instance time includes environment/image preparation, checkout/preflight, inference, and cleanup. It excludes separate serving preparation, later image pruning, unscheduled gaps, and discarded earlier attempts. Selected composite rows sum to 6.49 hours; that is not the full end-to-end experiment duration. Token counts are cumulative across all model responses, including rejected responses; they are not the size of one context window.

Each arm has 99 `Submitted` outcomes and one `RepeatedFormatError`, both on `psf__requests-6028`. The failed rows remain in the main results. Restricting cost to successful submissions still gives about 21.2% higher mean runtime. Excluding the shared failure changes line Hit@5 to 67/99 versus 77/99 without changing the ten-hit difference.

## 5. Availability of execution is not the same as using it

The treatment is **execution access**, not compulsory execution on every issue. A local audit of all selected trajectories found actual Python/test invocations on **35/100 execution-arm issues**. The remaining 65 issues had no recognized execution invocation. This count does not establish that the issue was faithfully reproduced or that every diagnostic execution helped the final answer.

The prediction field `exec_attempts` totals 143 in the execution arm. It is a lexical command counter, not a count of successful tests. Static has 60 recorded attempts, principally interpreter commands rejected by its restricted environment, plus lexical false positives. The audit found no genuine Python execution in the static trajectories. See the counter's documented meaning in [`parse.py`](../src/execloc/parse.py).

Both arm configurations request Docker `--network none`. The original launch precheck recorded no routes, no Docker socket, and a failed internet probe. Host-side image downloads and repository preparation are separate from the agent container's access. These controls prevent live web lookup from the sandbox, but do not rule out knowledge of public repositories or historical issues in model pretraining.

## 6. Broader intervals can improve the overlap metric

The median first-prediction interval spans **8 lines for static** and **10 for execution**. The corresponding means are 17.09 and 19.63 lines. Under an any-overlap rule, broader ranges have more opportunities to hit gold.

This does not prove that interval breadth explains the gain. It does mean we should say **"higher gold-line-range overlap"**, rather than "ten percentage points better exact-line precision." A follow-up should compare predictions at equal line budgets, report interval width or precision, and inspect semantically correct predictions adjacent to gold insertion lines.

The agents also rarely use all five allowed locations: 79 static submissions and 73 execution submissions contain only one location. Mean list lengths are 1.40 and 1.43. Thus the small differences between Hit@1, Hit@3, and Hit@5 partly reflect short output lists, rather than five fully populated candidates for every issue.

## 7. The issue-type hypothesis remains unresolved

An exploratory traceback split searches only the initial `<issue>` text for the standard `Traceback (most recent call last)` header. The two arms' initial issue texts agree. This simple rule identifies eight issues; it misses nonstandard, abbreviated, or differently formatted traces.

| Issue-text group | n | Static line Hit@5 | Execution line Hit@5 | Exec-only / static-only |
|---|---:|---:|---:|---:|
| Standard traceback header | 8 | 4/8 = 50.0% | 6/8 = 75.0% | 2 / 0 |
| Header absent | 92 | 63/92 = 68.5% | 71/92 = 77.2% | 14 / 6 |

Both groups show an observed increase. This split does **not** support the claim that execution helps only when an issue lacks a traceback. The traceback group is too small, and the heuristic too narrow, for a strong issue-type conclusion. A broader, blinded annotation scheme and more cases would be needed.

Repository-level results are also descriptive, not rankings of tool quality by project:

| Repository | n | Static line hits@5 | Execution line hits@5 |
|---|---:|---:|---:|
| astropy/astropy | 6 | 4 | 5 |
| django/django | 34 | 24 | 28 |
| matplotlib/matplotlib | 8 | 3 | 4 |
| mwaskom/seaborn | 2 | 2 | 1 |
| pallets/flask | 1 | 1 | 1 |
| psf/requests | 4 | 3 | 3 |
| pydata/xarray | 6 | 4 | 6 |
| pylint-dev/pylint | 4 | 2 | 3 |
| pytest-dev/pytest | 6 | 5 | 5 |
| scikit-learn/scikit-learn | 7 | 6 | 7 |
| sphinx-doc/sphinx | 9 | 7 | 8 |
| sympy/sympy | 13 | 6 | 6 |

Django supplies 34% of the sample and four of the ten net additional line hits. Several repositories have very small groups. Equal aggregate rates, such as SymPy's 6/13 in both arms, can still contain different successes and failures.

## 8. Qualitative examples explain the tradeoff

These examples come from a local audit of the trajectories named in the committed provenance manifest. Raw trajectories are ignored by Git and must be shared separately to inspect the complete interactions. Predictions and gold locations are committed.

- **Runtime evidence helps: `sympy__sympy-24562`.** A Python diagnostic evaluates `Rational('0.5', '100')` as `1/100100`, contradicting the agent's initial assumption about string handling. Execution predicts lines 1629-1631, overlapping gold line 1630; static predicts 1483-1600 and misses. This illustrates how observing a computation can correct a plausible but wrong static explanation.
- **Execution can distract: `sphinx-doc__sphinx-8621`.** The execution agent locates and searches Docutils/site-packages while investigating a keyboard-role issue, then submits `sphinx/roles.py:35-45`. Static submits `sphinx/builders/html/transforms.py:38-58`, which overlaps gold line 40. Execution uses 39 calls and 153.6 seconds; static uses 12 calls and 47.2 seconds. More investigation did not yield a better location.
- **Scoring boundaries matter: `sympy__sympy-19346`.** Runtime diagnostics identify missing dict/set representation handling, but the predicted interval 144-145 misses gold insertion lines 146-147. Static's broader 144-150 interval hits. A binary overlap metric can therefore disagree with the usefulness of the diagnosis.

## Provenance and recovery checks

- All 200 selected prediction keys are unique and paired, all selected local trajectory files exist, and per-row hashes match the provenance manifest. Recomputing `score_rows` from the committed predictions and frozen gold reproduces `scores.jsonl` exactly.
- The original launch source/config/data hashes match source commit `774de21c048eb9ba9a3123658e444c525174dd47`. The original metadata's dirty flag should still be disclosed, but the public source identity is recoverable from those hashes.
- Original and recovery rows share the model digest, shared settings, and sample identity. The recovery has a different source hash for the dependency-pin preflight exception; the exact hashes and assembly rule are retained in the composite metadata.
- Excluding all eight recovered issues leaves **60/92 static versus 70/92 execution** line Hit@5. Recovery contributes seven hits per arm, so it does not create the net ten-hit gain.
- Per-instance Docker image digests and the exact serving-engine version were not systematically recorded. Pin these in a stricter rerun. One model build, one sample, and one observation per arm do not establish robustness across models, samples, or repeated trials.

## What we can say, and what to do next

For a presentation or report:

> In our paired 100-issue study, execution access left file Hit@5 unchanged at 92%, improved function Hit@5 modestly from 73.9% to 76.1%, and increased gold-line-range overlap from 67% to 77%. Mean recorded runtime increased by 21.5%, while token usage increased by 1.7%. The line-overlap improvement is exploratory: no accuracy comparison survived correction across nine tests, and execution predicted somewhat broader intervals. The results motivate selective execution rather than a blanket claim that execution is always better.

Priorities for a follow-up:

1. **Strengthen the line metric.** Evaluate equal-width predictions or a fixed total line budget, and report interval width or precision alongside overlap.
2. **Inspect the 22 discordant line@5 cases.** Separate successful reproduction, useful diagnostics, setup friction, distraction, and scoring-boundary artifacts.
3. **Test routing on held-out issues.** Use observable signals such as static confidence, issue context, or failed reproduction. Do not use gold hits or hindsight arm choice as a deployable decision rule.
4. **Repeat under a frozen environment.** Add repeated trials and/or models, pin Docker digests and serving versions, and preserve raw trajectories before making broader performance claims.

## Sources and reproduction

- [Aggregate scores](../results/study-4090-complete-20261031-155220/summary.csv)
- [Per-issue scores](../results/study-4090-complete-20261031-155220/scores.jsonl)
- [Predicted locations and costs](../results/study-4090-complete-20261031-155220/predictions.jsonl)
- [Composite metadata](../results/study-4090-complete-20261031-155220/meta.json) and [row provenance](../results/study-4090-complete-20261031-155220/provenance.jsonl)
- [Frozen sample](../data/instances.jsonl) and [gold locations](../data/gold.jsonl)
- [Scorer](../src/execloc/score.py), [token/command accounting](../src/execloc/parse.py), and [shared protocol](../configs/base.yaml)

Reproduce the existing aggregate scores without Docker or model inference:

```text
uv sync --frozen
uv run execloc score study-4090-complete-20261031-155220
```

For each paired metric, let `b` be execution-only hits and `c` static-only hits. The exact two-sided McNemar p-value is `min(1, 2 * BinomialCDF(min(b,c); b+c, 0.5))`. Holm adjustment sorts the nine raw p-values, multiplies them by 9 down to 1, and enforces a nondecreasing adjusted sequence, capped at 1. These calculations need only the committed paired scores. Traceback classification and qualitative command audits additionally require the local trajectories identified in `provenance.jsonl`.
