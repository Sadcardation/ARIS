---
name: research-pipeline
description: "Full end-to-end research pipeline: from open discovery or fixed-method validation and replication through experiments and review all the way to a polished paper PDF. Use when user says \"full pipeline\", \"end-to-end research\", or wants the complete autonomous research lifecycle."
argument-hint: "[research-direction] [— resume <run_id>]"
allowed-tools: Bash(*), Read, Write, Edit, Grep, Glob, WebSearch, WebFetch, Skill, mcp__codex__codex, mcp__codex__codex-reply
---

# Full Research Pipeline: Idea → Experiments → Submission

> **Before each reviewer slot**, follow [Selectable Reviewers](../shared-references/reviewer-backends.md):
> resolve invocation → `.aris/reviewer.json` → Claude Code default (Codex MCP)
> with `reviewer_route.py` through the canonical helper resolver, preserving this
> slot's tier, fresh contexts, source/image inputs and deterministic gates.
> Codex examples/pins below apply only to `backend=codex`; other routes use their
> own first-call/reply contract. Save the route and actual returned identity;
> unavailable selections are `REVIEW_UNAVAILABLE`. Classify acceptance from actual
> families/completion/scope. Forward invocation reviewer/model/effort overrides
> to reviewer-bearing children. Generation workers are unchanged.


> ⏱ **External cadence: non-judgmental heartbeat only.** An overnight `/loop` /
> `CronCreate` heartbeat may wake, detect a **stalled** phase (no progress, dead
> process, blocked on a freed resource) and **nudge** it forward — it may NEVER
> decide the work is good (paper good enough, proof holds, claim supported).
> Every such verdict stays on its own skill's internal cadence and terminates in
> the cross-model jury. A heartbeat may say "keep going," never "good enough."
> See
> [`shared-references/external-cadence.md`](../shared-references/external-cadence.md)
> (overnight-pipeline rule + stall detection & forced structural pivot). At heartbeat
> startup, touch the run state first each tick and register this run with the watchdog
> `loop` type (so a silent death surfaces as STALE); unregister on completion. The
> watchdog only detects — it never acquits. Each tick also record the new-finding count
> via the `iteration_log.py` helper (resolve through the canonical
> `.aris/tools → tools → $ARIS_REPO/tools → $ARIS_REPO/tools via ~/.aris/repo`
> chain, integration-contract §2; warn-and-skip if unresolved):
> `python3 "$ITER_LOG" note <root> <run_id> <phase> <n>`. On the returned
> `pivot=structural` (stale ≥ 2) the nudge must change a STRUCTURAL constraint and pick an
> untried diagnostic within the authorized protocol. Never replace a fixed method. On `pivot=human` (stale ≥ 4) flag for attention. Counting only —
> never a quality verdict.

End-to-end autonomous research workflow for: **$ARGUMENTS**

## Optional formal proof route

Before creating an experimental run, route theorem-centered requests for Lean
to [`/lean-formalize`](../lean-formalize/SKILL.md) and report its actual proof
result. Run the experimental stages below when the task includes empirical
research. In a mixed project, use Lean for a user-requested formal proof or a
specific mathematical obligation whose formal verification would materially
help; return its checked scope and remaining obligations to the research summary
and applicable proof audit. Ordinary mathematics stays in the existing theory
skills. Difficulty alone does not make Lean mandatory, and a formal sublemma
does not establish an empirical claim.

## Objective routing before compute

Read the request and `RESEARCH_BRIEF.md` together before any pilot, recovery
action or nested skill. Use the [research run protocol](../shared-references/research-runs.md)
for every new empirical run, including the empirical part of mixed work.
The original objective governs all phases, including unattended heartbeats.

- **Open** ("improve this paper", "solve this problem") starts Stage 1.
  Test competing candidates against a matched baseline. A reference alone
  does not lock the method.
- **Fixed** ("validate my proposed method", "reproduce this paper") skips
  `/idea-discovery` and novelty screening. Call `/experiment-plan` on the
  requested protocol and `/research-review` on its fidelity and controls, and
  record the approved protocol in `idea-stage/docs/research_contract.md` (using
  `templates/RESEARCH_CONTRACT_TEMPLATE.md`) so the Stage 4 handoff is complete.
  Record `protocol` after approval. Apply Gate 1's `AUTO_PROCEED` rule to
  this protocol, then go directly to Stage 2 with `target`. Keep supported
  negative results. Preserve the method on every retry, stall and review.
  If ambiguous, protect the named method and flag the uncertainty.

Only the parent schedules work. Propagate `research_run: $RUN_ID`,
`candidate: $CANDIDATE`, the absolute run root, effort and reviewer settings
through all participating children. Child requests come back before compute.
Use `prioritize` then `reserve` for every job. Launch once only on
`dispatch: true`, pass the returned attempt ID and directory to the worker,
`attach` its handle and `finish` with evidence and actual usage. Include
failed attempts and retries. Keep the remaining compute available for research.
These rules take precedence over single-idea and direct-launch instructions
below. Standalone workflows and existing legacy runs retain their behavior.

## Constants

- **GPU_HOURS = unset** — Map `gpu_hours` to the total cap only when supplied.
  Map `MAX_TOTAL_GPU_HOURS` to `pilot_hours`, `PILOT_MAX_HOURS` to
  `pilot_max_hours` and `MAX_PILOT_IDEAS` to `max_pilots`. Keep provider and
  time limits in force. Restore these values on every resume.
- **EFFORT = balanced** — Derive `ASSURANCE` from effort (`max` and `beast`
  imply `submission`, other levels imply `draft`) unless explicitly set.
  Use `status.policy` to restore both after deferred writing.
- **MAX_PIVOTS = 1** — Maximum automatic direction changes across this pipeline and its restarts. Set to 0 to disable or specify a larger nonnegative integer. The original budget and scope always apply.
- **AUTO_PROCEED = true** — When `true`, every selection checkpoint is informational: report the choice and continue in the same turn. When `false`, ask for explicit user confirmation and end the turn at the checkpoint.
- **ARXIV_DOWNLOAD = false** — When `true`, `/research-lit` downloads the top relevant arXiv PDFs during literature survey. When `false` (default), only fetches metadata via arXiv API. Passed through to `/idea-discovery` → `/research-lit`.
- **HUMAN_CHECKPOINT = false** — When `true`, the auto-review loops (Stage 3) pause after each round's review to let you see the score and provide custom modification instructions before fixes are implemented. When `false` (default), loops run fully autonomously. Passed through to `/auto-review-loop`.
- **REVIEWER_DIFFICULTY = medium** — How adversarial the reviewer is. `medium` (default): standard MCP review. `hard`: adds reviewer memory + debate protocol. `nightmare`: GPT reads repo directly via `codex exec` + memory + debate. Passed through to `/auto-review-loop`.
- **CODE_REVIEW = true** — the configured reviewer reviews experiment code before deployment. Catches logic bugs before wasting GPU hours. Set `false` to skip. Passed through to `/experiment-bridge`.
- **BASE_REPO = false** — GitHub repo URL to use as base codebase. When set, `/experiment-bridge` clones the repo first and implements experiments on top of it. When `false` (default), writes code from scratch or reuses existing project files. Passed through to `/experiment-bridge`.
- **COMPACT = false** — When `true`, generates compact summary files for short-context models and session recovery. Passed through to `/idea-discovery` and `/experiment-bridge`.
- **AUTO_WRITE = false** — When `true`, automatically invoke Workflow 3 (`/paper-writing`) after Stage 4. `VENUE` is needed only when Stage 5 begins — a missing venue defers paper writing; it never blocks Stages 1-4. When `false` (default), Stage 4 generates `NARRATIVE_REPORT.md` and stops — user invokes `/paper-writing` manually.
- **VENUE = (unset)** — Target venue for paper writing; bound only when Stage 5 begins. Options: `ICLR`, `NeurIPS`, `ICML`, `CVPR`, `ACL`, `AAAI`, `ACM`, `IEEE_CONF`, `IEEE_JOURNAL`. No default: a missing venue defers paper writing — it never blocks Stages 1-4 and is never guessed.
- **RENDER_HTML = true** — When `true` (default), auto-render `NARRATIVE_REPORT.md` to HTML at Stage 4 completion via `/render-html`. Uses `--no-review` (this is an internal handoff doc to `/paper-writing`, not a reviewer-facing final artifact — the upstream Stage 3 auto-review loop already cross-model-reviewed the claims). Set `false` to skip, or pass `— render html: false`. **Non-blocking**: if `/render-html` fails or Codex MCP is unavailable, log the failure and continue — the HTML view is a nice-to-have, not a Stage 4 prerequisite.

- **RESUMABLE = true** — When `true` (default), the pipeline records per-stage state to `.aris/runs/<run_id>.json` so a crashed/interrupted run can resume via `/research-pipeline — resume <run_id>` instead of restarting. Stage status splits `done` (executor finished writing) from `accepted` (the stage's cross-model gate / deterministic verifier passed); resume re-validates any `done`-but-unaccepted stage. See `shared-references/resumable-runs.md`.

> 💡 Override via argument, e.g., `/research-pipeline "topic" — AUTO_PROCEED: false, human checkpoint: true, difficulty: nightmare, code review: false, base repo: https://github.com/org/project, auto_write: true, venue: NeurIPS`.

## Checkpoint execution rule

Resolve `AUTO_PROCEED` once from `$ARGUMENTS` before Stage 1 and pass that
resolved value to nested workflows.

- **`AUTO_PROCEED=true` is non-blocking.** A checkpoint is a progress update,
  not a question. State the result and the automatically selected next action,
  then continue executing in the **same turn**. Do not ask for confirmation,
  request user input, sleep, wait for silence, or end the turn at a checkpoint.
- **`AUTO_PROCEED=false` is blocking.** Present the options, ask the user, and
  end the turn. Resume only after an explicit reply.

Never implement auto-proceed as “ask, then continue if there is no response.”
Once a turn ends, silence cannot resume the pipeline. The user can still
interrupt a non-blocking run at any time.

This rule governs only `AUTO_PROCEED`-controlled selection checkpoints. If the
user explicitly enables a Feishu **interactive** gate, that external approval
or reply is an intentional blocking exception; wait for that user-controlled
gate rather than treating it as a silence timeout. Feishu off/push-only modes
remain non-blocking under `AUTO_PROCEED=true`.

## Overview

This skill chains the entire research lifecycle into a single pipeline:

```
open:  /idea-discovery → matched pilots → refine or advance
fixed: /experiment-plan → protocol review
both:  /experiment-bridge → /result-to-claim (checkpoint)
  → continue to /auto-review-loop → /paper-writing (optional)
  → supplement in Stage 2, return to Gate 1, or stop
```

It orchestrates up to four major workflows in sequence. Workflow 3 (paper writing) is optional and controlled by `AUTO_WRITE`.

## Resumable runs (`— resume <run_id>`)

This pipeline is long and can fail mid-run; it tracks per-stage state via
`run_state.py` so you can resume instead of restarting (see
[`shared-references/resumable-runs.md`](../shared-references/resumable-runs.md)).
With `RESUMABLE=false` keep the accounting for this invocation only.

Resolve the helper via the canonical chain (integration-contract §2):
`.aris/tools/run_state.py` → `tools/run_state.py` → `$ARIS_REPO/tools/run_state.py`
→ `$ARIS_REPO/tools/run_state.py` via `~/.aris/repo`.
Set `ROOT` to the absolute project directory and `RUN_STATE` to the resolved
helper. Resolve `DISCOVERY="$(dirname "$RUN_STATE")/discovery.py"`. If either
helper is missing, use the manual ledger fallback in the run protocol.

**Phases**, in order: `idea-discovery, experiment-bridge, auto-review-loop, summary, paper-writing`.

- **New empirical run.** Derive a unique `RUN_ID` from the direction and time.
  Freeze the comparison rules and record execution settings in `policy.json`
  as described in the run protocol. Use the actual executor, with `provisional_advances: false`.
  `python3 "$DISCOVERY" init "$ROOT" "$RUN_ID" policy.json` starts the normal
  phases and records the route together. Never call a bare `start` first.
- **Resume.** For a managed run call `python3 "$DISCOVERY" status "$ROOT" "$RUN_ID"`
  before `run_state.py resume`. Reconnect to pending jobs, reconcile uncertain
  launches, restore budgets and counters, and revalidate unfinished judgments.
  If `stale_files` is nonempty, use `reopen` before trusting the phase pointer.
  A legacy run resumes via `run_state.py resume` alone. Do not reuse a phase
  approval for a different candidate or issue a second launch on restart.
- **Per stage:** `set <root> <run_id> <phase> running` on entry; `set <root> <run_id> <phase>
  done --artifact <path>` once the stage's artifact is written.
- **Mark `accepted` ONLY after the stage's gate passes** — never on the executor's
  own say-so (`run_state.py accept` requires a recorded verdict id + reviewer):

  | phase | what sets `accepted` | record as reviewer |
  |-------|----------------------|--------------------|
  | `idea-discovery` | Gate 1 cross-model jury / novelty-check passed | `codex-<actual-model>` + thread id |
  | `experiment-bridge` | experiments actually ran (jobs completed) — deterministic | `deterministic:experiment-bridge` |
  | `auto-review-loop` | the loop hit its positive STOP (`score>=6 AND verdict∈{ready,almost}` — codex's verdict) | `codex-<actual-model>` + final review trace id |
  | `summary` | `NARRATIVE_REPORT.md` written (+ rendered if `RENDER_HTML`) — deterministic | `deterministic:summary` |
  | `paper-writing` | `verify_paper_audits.sh` exit 0 and `overall_assurance=accepted` → `accept`; if `overall_assurance=provisional`, keep `done` (never call `accept` or `mark-provisional` with a `deterministic:*` reviewer) | `deterministic:verify_paper_audits.sh` |

**If `AUTO_WRITE = false`** (default), `paper-writing` is not part of this run:
after `summary` is accepted, `set <root> <run_id> paper-writing skipped` so `resume`
reports COMPLETE instead of pointing forever at a pending stage. Record each
`accept` `verdict_id` as a **durable handle** — the codex thread/trace id, or the
path/sha of the deterministic verifier's report (e.g. the `verify_paper_audits.sh`
output JSON) — not just the reviewer label.

A stage left `done` (gate failed/ambiguous, or the run crashed before the gate)
is re-validated on the next resume — the acceptance obligation is never skipped.

## Overnight heartbeat: stall detection → forced structural pivot

Only when an unattended heartbeat is driving this run (overnight `/loop` /
`CronCreate`). Skip otherwise. Doctrine + rationale:
[`shared-references/external-cadence.md`](../shared-references/external-cadence.md)
→ "Stall detection & forced structural pivot". This is a Type-A signal — it counts
findings and changes *direction*, never *judges quality*.

Resolve the helper via the canonical chain (integration-contract §2), warn-and-skip
if unresolved (never block the run):
```bash
ITER_LOG=".aris/tools/iteration_log.py"
[ -f "$ITER_LOG" ] || ITER_LOG="tools/iteration_log.py"
[ -f "$ITER_LOG" ] || ITER_LOG="${ARIS_REPO:-}/tools/iteration_log.py"
[ -f "$ITER_LOG" ] || { [ -z "${ARIS_REPO:-}" ] && [ -f "$HOME/.aris/repo" ] && ARIS_REPO="$(cat "$HOME/.aris/repo" 2>/dev/null)"; } || true
[ -f "$ITER_LOG" ] || ITER_LOG="${ARIS_REPO:-}/tools/iteration_log.py"
[ -f "$ITER_LOG" ] || { echo "WARN: iteration_log.py not resolved; skipping stall detection" >&2; ITER_LOG=""; }
```
Then, **each heartbeat tick**, record how many concrete new findings the current
stage produced and read the returned `pivot`:
```bash
[ -n "$ITER_LOG" ] && python3 "$ITER_LOG" note "$ROOT" "$RUN_ID" "$STAGE" "$N_NEW_FINDINGS"
# → {"stale_count": N, "pivot": "none|structural|human"}
```
Act on `pivot`:
- `none` — keep going.
- `structural` (stale ≥ 2) — the next nudge must change a **structural constraint**
  within the original objective and user permissions. For fixed studies vary only
  the diagnostic approach. An open direction change needs the Stage 2 pivot decision. Record the chosen frame so future
  ticks can avoid it: `python3 "$ITER_LOG" note "$ROOT" "$RUN_ID" "$STAGE" 0 --direction "<the new frame>"`.
- `human` (stale ≥ 4) — stop nudging blindly; flag for human attention (escalate, do
  not silently abandon).

The heartbeat may say "keep going / change direction," never "good enough" — every
quality verdict still terminates in the cross-model jury (`acceptance-gate.md`).

## Pipeline

### Stage 1: Idea Discovery (Workflow 1)

Only for open problems. Use the brief as context while preserving the current
request. Run the following cycle, recording the reviewer’s decision for each version.

```
/idea-discovery "$ARGUMENTS" — AUTO_PROCEED: $AUTO_PROCEED, research_run: $RUN_ID, effort: $EFFORT
```

1. Verify the limitations and obtain a ranked set of distinct ideas. Use `propose`
   for each reviewed version. Pilot the baseline first, then up to two
   candidates in round one under the same subset, seeds and resource limits.
2. Use `assess` to advance, revise or retire each screened candidate. Use
   `/research-refine-pipeline` to prepare each survivor's full plan. Gate 1
   selects which survivors to run next. A pilot alone never selects a winner.
3. After full results return from Stage 2, use successful and failed records
   to pair a revision with an untested idea when affordable. Reapply the
   novelty and review gates. Keep a slot for a revision under the three-pilot
   default. Stop after four rounds, four successful ideas or earlier if
   effort, pilots, time, viable proposals or compute run out.

This internally runs: `/research-lit` → `/idea-creator` → `/novelty-check` → `/research-review`

**Output:** `idea-stage/IDEA_REPORT.md` with ranked, validated, pilot-tested ideas.

**🚦 Gate 1 — Idea Selection:**

After `idea-stage/IDEA_REPORT.md` is generated, present the top ideas.

**If `AUTO_PROCEED=true` (non-blocking):** report the selection and continue
immediately in the same turn. Do not phrase the update as a question:

```
📋 Idea Discovery complete. Top ideas:

1. [Idea 1 title] — Pilot: POSITIVE (+X%), Novelty: CONFIRMED
2. [Idea 2 title] — Pilot: WEAK POSITIVE (+Y%), Novelty: CONFIRMED
3. [Idea 3 title] — Pilot: NEGATIVE, eliminated

AUTO_PROCEED: selected Idea 1 — [title]. Continuing to Stage 2.
```

**If `AUTO_PROCEED=false` (blocking):** present the same ranking, ask
`Recommended: Idea 1. Shall I proceed with implementation?`, then end the turn.
The user may:
- **Approve the idea** → proceed to Stage 2. `/experiment-bridge` reads `refine-logs/EXPERIMENT_PLAN.md` already generated by `/idea-discovery`.
- **Request changes** (e.g., "combine Idea 1 and 3", "focus more on X") → update the idea prompt with user feedback, re-run `/idea-discovery` with refined constraints, and present again.
- **Reject all ideas** → collect feedback on what's missing, re-run Stage 1 with adjusted research direction. Repeat until the user commits to an idea.
- **Stop here** → save current state to `idea-stage/IDEA_REPORT.md` for future reference.

> ⚠️ **This gate waits for user confirmation when AUTO_PROCEED=false.** When `true`, it auto-proceeds after presenting results. The rest of the pipeline (Stages 2-3) is expensive (GPU time + multiple review rounds), so set `AUTO_PROCEED=false` if you want a final review checkpoint before committing GPU resources.

### Stage 2: Experiment Bridge (Workflow 1.5)

Implement each authorized test in its own workspace. For discovery, evaluate
the full matched baseline before survivors. For fixed studies follow the
original protocol and agreed controls. Supply only the authorized attempt
to `/experiment-bridge`. The child returns additional work to the parent.

```
/experiment-bridge "$CHOSEN_IDEA_TITLE" — code review: $CODE_REVIEW, base repo: $BASE_REPO, compact: $COMPACT, research_run: $RUN_ID, candidate: $CANDIDATE, attempt: $JOB_ID
```

> **Queue routing is automatic.** `/experiment-bridge` Phase 4 routes each
> milestone by job count and dependencies. For a batch, reserve every attempt
> before dispatch and set `managed: true` on the queue manifest. The parent
> accounts for out-of-memory failures and reserves any retry separately.

**What this does (fully autonomous):**
1. Parses `refine-logs/EXPERIMENT_PLAN.md` — extracts milestones, run order, compute budget
2. Implements the approved protocol or scales a successful pilot to full evaluation
3. **Cross-model code review** — the configured reviewer reviews the implementation for logic bugs, incorrect metrics, and ground-truth misuse before any GPU time is spent
4. Runs the smallest authorized sanity check first and returns failures to the parent for debugging within the attempt limit
5. Deploys authorized experiments through `/run-experiment` or `/experiment-queue`
6. Collects initial results — parses outputs, updates `refine-logs/EXPERIMENT_TRACKER.md`, runs `/training-check` if W&B is configured
7. Returns ablation requests to the parent for the selected method

**Output:**
- `refine-logs/EXPERIMENT_RESULTS.md` — structured results by milestone
- `refine-logs/EXPERIMENT_TRACKER.md` — updated run-by-run status
- `EXPERIMENT_LOG.md` (when `COMPACT=true`) — session-recovery-friendly log

**Monitor progress** (while experiments run):

```
/monitor-experiment [server]
```

Wait for `/experiment-bridge` to complete and report its handoff summary before proceeding.

### Stage 2 decision: continue, supplement, or pivot

Before entering Stage 3 (including on resume), compare the primary prediction
and success criterion from `idea-stage/docs/research_contract.md` with
`refine-logs/EXPERIMENT_RESULTS.md`. Job completion proves execution only.
Sanity checks alone stay in Stage 2.

First check the recovery record below. For a new decision, invoke
[result-to-claim](../result-to-claim/SKILL.md) in **pipeline checkpoint**
mode with those artifacts, the strongest credible comparator and its source.
Forward reviewer settings. Use the primary claim's judgment even if secondary
metrics look good. On `REVIEW_UNAVAILABLE`, missing primary evidence or an
unresolved integrity failure, record the blocker and stop before review or
writing. Missing evidence alone cannot falsify a hypothesis.

For fixed studies, send `assess` the verdict for `target` against the agreed
protocol. Record a supported positive or negative outcome after the required
controls. Keep the original method regardless of the outcome.

For each open candidate, submit the checkpoint verdict, constraints and paired
primary advantage to `assess`. Compare against the current best full job,
or the matched baseline initially. A clear primary gain wins. Simplicity or
efficiency breaks a proven tie only. Keep the incumbent on uncertainty or
conflicting tiebreakers. Run the next eligible comparison before closing
discovery. If no method qualifies, report the evidence gap and stop.

For the selected version merge all requests by test key and call
`/ablation-planner`. Run matched component removals. For an open project
allow one ablation-driven revision, compare it at full scale under the same
rule and repeat affected ablations if it wins. Fixed-method ablations are
diagnostic controls. Stage 3 consumes only the selected version.

- **Continue** to Stage 3 when the reviewer finds a meaningful supported
  result (`yes`, medium or high confidence). Use the original objective.
  Matching accuracy at half the cost can meet an efficiency target. A rigorous
  negative replication can answer the question it set out to test.
- **Supplement** for partial or uncertain support if one test could change the decision, e.g. match training
  budgets before interpreting a loss. Write down both outcomes and what each
  would change. Run only that comparison through Stage 2 within the remaining
  budget, then reassess with the new evidence. Allow one supplement per idea.
  If still inconclusive (including low confidence), or no decisive test fits,
  stop and report the gap. Do not pivot on an inconclusive comparison.
- **Pivot** only when a fair test with adequate confidence defeats the primary prediction or rules out
  a meaningful contribution on the original objective. Preserve the failed
  prediction and all results. Return to Gate 1 with the best untried viable
  alternative from `idea-stage/IDEA_REPORT.md` or `IDEA_CANDIDATES.md`.
  Respect `AUTO_PROCEED` and all user approvals. Refresh the research contract
  and experiment plan for the new idea via Stage 1 before running Stage 2.
  **Stop** and report instead if the user fixed the method or requested a
  replication, the pivot limit is reached, or no authorized alternative fits
  the remaining time and compute.

A post-hoc subgroup win is a lead. To pursue a diagnostic claim, state a
new falsifiable prediction and a competing explanation. Require independent
evidence and the same contribution standard. Keep the original verdict.
Changing the research question requires user approval. If no route qualifies,
stop and explain what remains unresolved.

**Recovery.** Even if the run tracker points directly to Stage 3, read the
Stage 2 decision before starting review. Before dispatch, append the run/idea, original target, comparator,
result paths and gap, reviewer trace, decision, counts, remaining budget and
next action to `findings.md`. Record the job handle when available. Reuse a
completed checkpoint for unchanged inputs and reviewer settings, reconnect to
pending work and honor a recorded stop. A restart never resets the allowance.
On pivot, archive prior artifacts and create a separate child for the new
idea within the same parent ledger. Preserve the pivot count and budget.
Never carry over the prior idea's phase approvals or review receipts. This decision is part of the
experiment handoff, independent of the overnight stall counter.

### Stage 3: Auto Review Loop (Workflow 2)

Only after **Continue**, pass the original target and decision record into the review loop:

```
/auto-review-loop "$ARGUMENTS — [chosen idea title], difficulty: $REVIEWER_DIFFICULTY, research_run: $RUN_ID, candidate: $CANDIDATE, human checkpoint: $HUMAN_CHECKPOINT"
```

**What this does (up to 4 rounds):**
1. The selected reviewer assesses evidence and contribution (score, weaknesses, minimum fixes)
2. The executor implements fixes (code changes, new experiments, claim revisions)
3. Deploy fixes, collect new results
4. Re-review → repeat until (score ≥ 6/10 AND verdict ∈ {ready, almost}) or 4 rounds reached

**Output:** `review-stage/AUTO_REVIEW.md` with full review history and final assessment.

### Stage 4: Research Summary & Writing Handoff

Prepare the writing handoff only after a qualifying positive review and the full final `/result-to-claim` check. Stop on unavailable review or unsupported main claims. Preserve the actual acceptance status.

**Step 1:** Publish one consistent handoff from the selected workspace.
Save `idea-stage/docs/research_contract.md`, `refine-logs/EXPERIMENT_RESULTS.md` and final
`CLAIMS_FROM_RESULTS.md` together. Trace each claim to its recorded output.
Archive prior versions before replacement. Keep unsuccessful work separate.

**Step 2:** Generate `NARRATIVE_REPORT.md` from:
- `IDEA_REPORT.md` for open work, or the reviewed fixed protocol and original source
- Implementation details from the repo
- Experiment configs and final results
- `AUTO_REVIEW.md` (review history, weaknesses fixed, remaining limitations)

The narrative report must contain:
- Problem statement and core claim
- Method summary
- Key quantitative results with evidence for each claim
- Figure/table inventory (which exist, which need manual creation)
- Limitations and remaining follow-up items

**Output:** `NARRATIVE_REPORT.md` + research pipeline report.

After the summary gate, call `seal` with the selected candidate and final
claims review receipt. Reopen affected checks on changed inputs. Preserve
the last verified handoff while evaluating any challenger.

```markdown
# Research Pipeline Report

**Direction**: $ARGUMENTS
**Objective and route**: [open or fixed, reason, primary rule, selected version and run ID]
**Study method**: [selected version or requested method]
**Date**: [start] → [end]
**Pipeline**: [discovery or protocol review] → experiment-bridge → result-to-claim checkpoint → auto-review-loop

## Journey Summary
- Open work: ideas piloted, refined and compared. Fixed work: protocol and controls.
- Implementation: [brief description of what was built]
- Experiments: [number of GPU experiments, total compute time]
- Review rounds: N/4, final score: X/10

## Writing Handoff
- NARRATIVE_REPORT.md: ✅ generated
- Venue: [VENUE or "not set — run /paper-writing manually"]
- Manual figures needed: [list or "none"]

## Remaining TODOs (if any)
- [items flagged by reviewer that weren't addressed]
```

### Stage 5: Paper Writing (Workflow 3 — Optional)

**Skip this stage if `AUTO_WRITE=false` (default).** Present the `/paper-writing` command for manual use:

```
📝 Research complete. To write the paper:
/paper-writing "NARRATIVE_REPORT.md" — venue: <VENUE>, AUTO_PROCEED: $AUTO_PROCEED, effort: $EFFORT, assurance: $ASSURANCE, research_run: $RUN_ID, candidate: $CANDIDATE, human checkpoint: $HUMAN_CHECKPOINT
```

**If `AUTO_WRITE=true`:**

🚦 **Gate 2 — Writing Checkpoint:**

```
📝 Research pipeline complete. Ready for Workflow 3.

- Venue: [VENUE]
- Input: NARRATIVE_REPORT.md
- Manual figures required: [list or none]
- Next step: /paper-writing "NARRATIVE_REPORT.md" — venue: [VENUE], AUTO_PROCEED: $AUTO_PROCEED, effort: $EFFORT, assurance: $ASSURANCE, research_run: $RUN_ID, candidate: $CANDIDATE, human checkpoint: $HUMAN_CHECKPOINT

Proceeding with paper writing...
```

Checks before proceeding (venue binds HERE — Stages 1-4 are venue-independent):
- If `VENUE` is missing: with `AUTO_PROCEED=false`, ask now. With
  `AUTO_PROCEED=true`, do not guess and do not wait — stamp
  "VENUE NOT SPECIFIED — paper writing deferred" in the report and checkpoint,
  leave the paper-writing phase pending, and finish the run cleanly for a later
  resume. Never silently pick a venue.
- If manual figures are required: with `AUTO_PROCEED=false`, pause and list
  them. With `AUTO_PROCEED=true`, record "paper writing deferred (manual
  figures: <list>)" and finish cleanly the same way.

Then invoke:

```
/paper-writing "NARRATIVE_REPORT.md" — venue: $VENUE, AUTO_PROCEED: $AUTO_PROCEED, effort: $EFFORT, assurance: $ASSURANCE, research_run: $RUN_ID, candidate: $CANDIDATE, human checkpoint: $HUMAN_CHECKPOINT
```

Pass the resolved `AUTO_PROCEED` explicitly so Workflow 3 cannot silently
fall back to its own default mode.

This delegates to Workflow 3 which handles its own phases:
`/paper-plan → /paper-figure → /paper-write → /paper-compile → /auto-paper-improvement-loop`

Before final paper audits handle returned `feedback` under the run protocol.
Use saved evidence first. Fund up to two rounds of targeted tests
where a material gap remains. Reassess changed evidence and update the paper.
For open work, a fresh paper review can request one redesign. Compare it
to the incumbent at full scale. Reopen affected ablations, reviews, claims and paper
checks on a win. Otherwise retain the prior method and report any unresolved
concerns. Fixed methods never change. Honor the existing gates. Submission
uses the recorded results and never queues an independent rerun.

When Workflow 3 finishes, update the pipeline report with:
- Paper writing completion status
- Final PDF path (`paper/main.pdf`)
- Improvement scores (round 0 → round N)
- Remaining issues

**Output:** `paper/` directory with LaTeX source, compiled PDF, and `PAPER_IMPROVEMENT_LOG.md`.

## Render HTML view (auto, when `RENDER_HTML = true`)

After Stage 4 finalizes `NARRATIVE_REPORT.md` (before paper writing branches), invoke `/render-html` on the narrative report:

```
/render-html "NARRATIVE_REPORT.md" --no-review
```

`--no-review` is intentional: this is an internal handoff doc, not reviewer-facing — retain the actual Stage 3 review status. Output: `NARRATIVE_REPORT.html` next to the MD, with embedded source SHA256.

**Non-blocking**: if `/render-html` fails (helper missing, file write error, etc.), log the failure and continue Stage 4 — the HTML view is a convenience artifact, not a pipeline prerequisite.

Skip this step if `RENDER_HTML = false`.

## Output Protocols

> Follow these shared protocols for all output files:
> - **[Output Versioning Protocol](../shared-references/output-versioning.md)** — write timestamped file first, then copy to fixed name
> - **[Output Manifest Protocol](../shared-references/output-manifest.md)** — log every output to MANIFEST.md
> - **[Output Language Protocol](../shared-references/output-language.md)** — respect the project's language setting

## Key Rules

- **Large file handling**: If the Write tool fails due to file size, immediately retry using Bash (`cat << 'EOF' > file`) to write in chunks. Do NOT ask the user for permission — just do it silently.

- **The Stage 1 checkpoint is controlled by AUTO_PROCEED.** When `false`, do not proceed without user confirmation. When `true`, report the top selection and continue in the same turn without asking or waiting.
- **Stages 2-3 can run autonomously** once the idea is selected. This is the "sleep and wake up to results" part.
- **If Stage 3 ends at round 4 without positive assessment**, stop and report remaining issues. Do not loop forever.
- **Budget awareness**: Track total GPU-hours across the pipeline. Flag if approaching user-defined limits.
- **Documentation**: Every stage updates its own output file. The full history should be self-contained.
- **Fail gracefully**: If any stage fails (no good ideas, experiments crash, review loop stuck), report clearly and suggest alternatives rather than forcing forward.

## Typical Timeline

| Stage | Duration | Can sleep? |
|-------|----------|------------|
| 1. Idea Discovery | 30-60 min | Yes if AUTO_PROCEED=true |
| 2. Experiment Bridge | 30-120 min (implement + review + deploy + collect) | Yes ✅ |
| 3. Auto Review | 1-4 hours (depends on experiments) | Yes ✅ |

**Sweet spot**: Run Stage 1 in the evening, launch Stage 2-3 before bed, wake up to a reviewed paper.
