# Does Code Execution Help LLM Agents Localize Bugs? A Progress Report

*CS527 Project — Updated October 31, 2026*  
*Based on branch `smoke/4090`, commit `774de21`; latest recorded live validation: October 27, 2026.*

## 1. Motivation and Research Question

Fault localization identifies the source-code locations responsible for a reported software defect. Before repairing a bug, developers need to narrow a repository to relevant files, functions, and lines. An LLM agent can assist by interpreting the issue, searching the repository, and examining candidate implementations. With execution access, it can also run tests or reproduction scripts and use their outputs to investigate suspected causes.

Our central research question is: **Does code execution improve an LLM agent’s localization accuracy compared with source-code reading and searching alone?** We also investigate the associated cost in elapsed time, tokens, and agent steps. Execution may provide useful evidence, but preparing and running commands can consume resources without improving the final prediction.

The project uses an existing agent framework and a locally served open-weight model. Agents return ranked suspected locations rather than repair patches, making localization the direct outcome. Since the previous report, the project has progressed from data preparation and serving setup to an implemented experimental workflow with real-model smoke tests, partial paired calibration, and verified interruption/resume behavior.

## 2. Experimental Design

The experiment uses **100 frozen SWE-bench Verified instances**, sampled with a fixed seed and stratified by repository. Sampling allocates at least three instances per repository where available and distributes remaining slots proportionally. Each instance records its repository and base commit. The planned full study runs every instance in two conditions, producing 200 agent runs.

Both arms use mini-SWE-agent with Devstral Small 2, a 24-billion-parameter model served locally through Ollama in Q4_K_M quantization. The model digest is recorded for reproducibility, and the validated active context is 32,768 tokens. The arms share the prompt, model, temperature zero, command timeout, observation handling, and interaction budgets. The current protocol permits **40 model calls and at most 2,048 output tokens per response**.

- **Static arm:** The agent reads and searches a read-only checkout of the frozen base commit. Its container supplies shell utilities and Git but excludes Python and project dependencies.
- **Execution arm:** The agent uses the official instance-specific SWE-bench image and its prepared Python environment, allowing code inspection, tests, and reproduction commands.

Each agent submits up to five ranked locations containing a file path, an optional qualified function name, and a line range. The shared agent supplies budget reminders and reserves the final three calls for submission, preventing continued investigation from consuming the entire budget without an answer.

Gold locations come from benchmark patches against the original source, excluding test files. Evaluation computes Hit@1, Hit@3, and Hit@5 at file, function, and line levels. Paths are normalized, function predictions are matched within the corresponding file, and line predictions receive credit when their range overlaps a reference range. Rankings are deduplicated separately at each level. Thus, line-level success measures range overlap rather than exact single-line identification.

Each outcome records status, parsing errors, tokens, elapsed time, steps, and execution attempts. Failures remain visible. Small validation runs use matching gold subsets for scoring; those subsets are never supplied to the localization agents. The full study will compare both conditions on the same frozen instances.

## 3. Work Completed

### Experimental workflow and reproducibility

All planned implementation milestones are now recorded as complete. The `execloc` CLI supports environment checking, data preparation, static-image construction, experiment execution, and scoring. The README provides a cross-platform quickstart, paired-run instructions, serving configuration, and batch/resume guidance. The frozen sample and gold files remain unchanged at 100 records each.

The environment checker reports pass, warning, or failure for Python, architecture, workspace storage, Docker, the local endpoint, model availability, and exposed serving context and revision. Checks are bounded and read-only. The runner performs container preflight checks, while its metadata captures source, dependency, configuration, model, and sample identity. Extending an existing run requires compatible provenance.

Batch execution supports worker selection, on-demand image pulling, and optional removal of individual completed execution images. Outcomes are written atomically, and an operating-system lock prevents competing writers to the same run. Interruption stops new scheduling while allowing active work to finish. Resume skips saved terminal outcomes, retries interrupted work, and requires an explicit option to retry other failures.

A real five-instance static pilot verified this behavior: interruption after the first checkpoint allowed the active second case to finish, and resuming completed the remaining three. The saved prediction rows and trajectory hashes for completed cases stayed unchanged. A second resume check also passed under the bounded-response protocol.

### Harness fixes and automated verification

Live testing exposed integration problems that have been addressed. Both arms now use `bash -lc`, which activates the execution image’s prepared environment. Container cleanup uses a bounded, Windows-compatible subprocess call and removes only the harness-owned container. The successful paired smoke verified automatic cleanup and execution with the required dependencies.

A later execution response generated more than 16,000 tokens without returning an action. This motivated the shared 2,048-token response cap. Another preflight failure arose because an official image changed executable permission bits on 935 Python files without changing their contents. The corrected guard compares Git blob identities and file types, allowing those permission changes while rejecting Python content, path, existence, or type changes. The affected real image subsequently passed preflight.

The latest recorded automated validation reports **182 passing tests**. Coverage includes scoring, parsing, agent budget enforcement, Windows workers, interruption/resume, run locking, atomic writes, explicit retries, cleanup, provenance checks, source validation, and Docker error reporting. This is recorded branch validation; no new live experiment was launched for this report.

### Preliminary experimental results

The successful paired smoke on `astropy__astropy-13579` produced valid submissions from both arms. Both ranked the same function first and achieved file, function, and line-overlap Hit@1. Static used 28 model calls and 95.7 seconds; execution used 36 calls and 211.3 seconds. The execution trajectory included successful reproduction scripts. This smoke used an earlier protocol and is kept separate from the subsequent bounded pilot.

The bounded pilot completed five static submissions and three execution submissions. Its three matched cases were scored using a dedicated subset, with no missing predictions or parsing errors in either arm:

| Metric | Static | Execution |
|---|---:|---:|
| Matched instances | 3 | 3 |
| File Hit@1 | 100% | 100% |
| Function Hit@1 | 100% | 100% |
| Line-overlap Hit@1 | 66.7% | 66.7% |
| Mean model calls | 22.7 | 23.0 |
| Mean elapsed time | 77.3 s | 297.4 s |
| Mean input tokens | 141,053 | 212,795 |
| Mean output tokens | 2,846 | 6,023 |

Hit@3 and Hit@5 equal Hit@1 at each level in this subset. Execution used more time and tokens without improving these aggregate accuracy measures. However, all three cases are from Astropy and were selected for calibration; they do not establish the outcome of the full study. Input-token totals sum API usage across calls, including repeated conversation history. Results from different protocol revisions are not pooled.

The committed [pilot summary](results/pilot-4090-20261027-bounded/summary.csv), [paired smoke record](docs/4090-smoke-fixed.md), and [milestone validation record](docs/milestones-m1-m5-m7.md) provide the supporting evidence.

## 4. Problems to Be Fixed

The immediate blocker is recurring Docker Linux engine HTTP 500 errors on the RTX 4090 machine. The latest follow-up stopped before its first model call, while endpoint, model revision, and active-context checks passed. Manual Docker recovery and a successful environment check are required before further runs. Two execution pilot cases remain unvalidated, and the full 100-instance-per-arm study has not started. On October 27, the owner explicitly deferred further live runs. The reproduction-file policy also needs clarification before finalizing the study protocol, since smoke trajectories created scripts despite the prompt’s prohibition on file modifications.

## 5. Next Steps and Expected Contribution

When the owner resumes validation, the first step is recovering Docker and rerunning the environment checker while preserving the model configuration. The remaining two pilot IDs should then run in both arms under a fresh run ID and the current source revision. This will verify the corrected image guard within complete model runs and finish the outstanding calibration checks.

After validation, we will freeze the protocol and launch both arms over all 100 instances. A single worker is the documented default for the shared GPU server. Atomic checkpoints, resume support, and targeted image cleanup will support reliable execution. Predictions, failures, and metadata will be retained together so unsuccessful cases remain part of the evaluation.

Analysis will compare accuracy at all three granularities and ranking cutoffs alongside time, tokens, and steps. Cases where the arms disagree will help explain when execution evidence changes localization decisions. The expected contribution remains a reproducible empirical assessment of whether execution access improves fault localization enough to justify its computational cost. The implemented workflow and preliminary results now provide a practical foundation for that study.
