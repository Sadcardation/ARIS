# Research runs

`/research-pipeline` owns experiment scheduling, comparison and recovery
for new empirical work. Use the configured models, compute providers,
checkpoints and review gates. Only pass `research_run` to children within
that workflow. Standalone skills and older runs keep their own behavior.

## Before spending compute

1. Read the request and `RESEARCH_BRIEF.md`. Determine whether success means finding
   a better solution (**open**) or answering a question about a particular method
   (**fixed**). A reference paper is compatible with either. For mixed instructions
   protect any requested reproduction, finish it separately before an authorized
   search. For ambiguous scope keep the named method and flag uncertainty. Never
   infer permission to replace it from a reviewer, a timeout or a negative result.
2. Use the literature survey as needed to identify a credible baseline.
   Record the problem, tested limitation, strongest credible reference and source,
   benchmark, matched resource constraints, primary metric and direction. Define
   the minimum gain, equivalence margin (optional), paired uncertainty procedure,
   simplicity and efficiency measures before looking at results. Lock the splits,
   seeds and protocol in the experiment plan. Keep a designated held-out test
   split for confirmation. Required repeat trials belong to the study.
3. Resolve `DISCOVERY` alongside `RUN_STATE` with the host's helper lookup.
   Use one concise run ID across the parent stages (keep it short enough that
   queue screen names `EQ_<run_id>_<job.id>` stay under GNU `screen`'s ~70-char
   socket limit). Derive a distinct child ID for
   each idea-discovery evidence gate. Run from the experiment project's root.
   The parent writes a JSON object per action and calls:

```bash
python3 "$DISCOVERY" init "$ROOT" "$RUN_ID" policy.json
python3 "$DISCOVERY" status "$ROOT" "$RUN_ID"
python3 "$DISCOVERY" "$ACTION" "$ROOT" "$RUN_ID" event.json
```

A dash in place of a file reads JSON from stdin. Read the response before acting.
A nonzero exit means the requested transition did not complete. Reconcile using
`status` and `.aris/runs/<run_id>.json`. Never infer permission to launch from
an error. Always use the actual executor and reviewer identities. For Codex set
`provisional_advances` true. For mainline keep it false. Policy example:

```json
{
  "request": "Improve the method in this paper",
  "mode": "open", "reason": "The objective permits a replacement",
  "objective": "Improve validation accuracy at equal training cost",
  "reference": "Published model A, Table 2",
  "protocol": "plan-v1, matched seeds, untouched test split",
  "metric": "accuracy in percentage points", "direction": "max",
  "gain": 0.1, "margin": 0.2,
  "rule": "95% paired interval, complexity by parameter count, cost by GPU-hours",
  "constraints": "same data and optimizer budget",
  "effort": "balanced", "assurance": "draft", "auto_write": false,
  "auto_proceed": true, "human_checkpoint": false, "max_pivots": 1
}
```

Supply `executor`, `provisional_advances`, `review_settings` including overrides,
and relevant venue, figure and provider settings from the invocation. Keep secrets
out of the record. Omit `assurance` to derive it from effort. Omit `gpu_hours`
unless a total cap exists. `pilot_hours` defaults to 8 across all pilots,
`pilot_max_hours` to 2 per GPU, `max_pilots` to 3 ideas (2 for lite). Keep
the pilot timeout and all tighter user and effort limits. Only use a recorded
`pilot_exception` when a representative subset is scientifically invalid.

`init` creates the five normal phases atomically. For open work, list any
mandatory control test keys in `required_controls`. Complete them for each
version before advancing a full evaluation. Check its resolved mode and
reason before any nested skill. On resume, use `status`, never initialize over
another run. Restore policy and the current version, read pending jobs, reviews,
feedback and costs, then resume the first incomplete action. Inspect
`stale_files` before trusting a verified handoff. For changed evidence call
`reopen` with a `reason` and repeat affected reviews on the same ledger.
A different method requires a new candidate with its own comparison. A run without `research` follows the original procedure. For an unsupported version use the
matching ARIS release. If local persistence is disabled, use a temporary project
workspace for accounting during this invocation and retain the experiment records
with the project. If helpers cannot be resolved, retain the same routing,
limits and review rules in the project ledger and state the recovery limitation.

## Candidate decisions

For any scientific judgment use the configured reviewer in a fresh context.
`reviewer` and `trace` identify the actual model and durable verdict. Missing,
ambiguous or unavailable review cannot advance a candidate. Keep the independent
phase gates in `run_state.py`. A helper decision never creates a phase acceptance.

- **Fixed.** Set `reference` to the requested method. Set `require_baseline` to true
  if the source protocol requires a comparator. List mandatory control test
  keys in `required_controls`. Use `/experiment-plan`
  with the source protocol, required controls and success or falsification
  criteria, and record the approved protocol in `idea-stage/docs/research_contract.md`
  (using `templates/RESEARCH_CONTRACT_TEMPLATE.md`) so the writing handoff is
  complete before `seal`. Get protocol review through `/research-review` and the normal
  user checkpoint. Send `protocol` with reviewer and trace only after approval.
  Discovery is skipped. Use candidate `target` for the specified study and
  `baseline` for any comparator. No novelty hurdle, rival methods or pivots.
- **Open.** Have the reviewer check the limitations. Use `/idea-creator` to
  generate distinct hypotheses and rank by novelty. Get `/novelty-check` and
  `/research-review` evidence for each idea before investing in it. Preserve
  the nested discovery gate and its own receipts. Store each candidate's
  contract, plan and results under `.aris/experiments/<run_id>/<candidate>/`.
  Run children with the candidate workspace as their output root. Keep paper
  and canonical research files untouched while evaluating a challenger.
- Send `propose` with `id, kind, idea, reason, reviewer, trace`. Use a stable
  slug. Start with up to two proposals of kind `idea` in `round` 1. Later, pair
  an untested idea with a `revision` naming a `parent`, a specific finding
  from the execution record and the predicted effect of the change. Include
  negative findings. Use the last default pilot slot for a revision when
  possible. Limit the search to four rounds or four successful full ideas.
- A reviewer may request `tuning` (parent required, up to two revisions
  per lineage). Treat a changed method as a new version. A true `pivot` needs
  a parent refuted by a fair, confident test, a new round or available slot
  and remaining `max_pivots`. Refresh Gate 1. Ordinary comparisons and
  revisions do not consume pivots. Stop on exhausted allowances, no viable
  ideas or no affordable useful tests. Report gaps if no candidate qualifies.

## Launch and recovery

Only `/research-pipeline` authorizes jobs. Children return proposed tests before launching
anything, including sanity checks, debugging, screening and review fixes. Assign
one stable `test` key per scientific comparison within a version, shared across
requesters. A logical evaluation can use a suite manifest with all seeds and its
aggregate metrics. For independently scheduled jobs, reserve and settle each
separately as controls and use one final primary evaluation referencing those
outputs. Never charge an underlying job twice.

1. Send `prioritize` an `options` array of proposed reservations with integer
   `priority` (lower first). Assign priorities from the scientific decision at
   stake. Favor required controls and decisive full comparisons as funds run
   low. The helper updates estimates using observed overruns on matched work,
   filters ineligible jobs and breaks scheduling ties by estimated cost. Use
   its returned estimate in `reserve`. If `next` is null, inspect the blockers
   and stop or narrow the scope. The parent also checks provider, wall-time
   and user limits before launch.
2. Send `reserve` before every dispatch. This example is a baseline pilot:

```json
{
  "candidate": "baseline", "stage": "pilot", "test": "pilot-v1",
  "command": "python train.py --config pilot.json", "config": "pilot.json",
  "code": "source-revision", "environment": "env.lock",
  "design": {"data": "benchmark-v1", "split": "pilot-10pct",
             "seeds": [7, 11, 42], "resources": "10 epochs"},
  "estimate": 1.2, "gpus": 1
}
```

   `estimate` is total GPU-hours, with `gpus: 0` and zero estimate for CPU.
   Use the returned `job.id` and `job.directory` for a distinct manifest,
   code snapshot, exact configuration, logs, raw outputs and metrics. When
   scaling a completed `pilot` up to `full` (or fixing a code-review bug
   without changing the method) produces a new `code` revision, include
   `scale_up_reason` on the `full` reservation; an actual method change still
   requires a new candidate. Set a
   worker time limit consistent with the allocation. Only `dispatch: true`
   authorizes a launch. On false, inspect the existing attempt. A reservation
   with an unknown launch outcome requires checking the provider, queue and
   outputs before declaring a failure. Never optimistically submit again.
3. Use `/run-experiment` for individual jobs or `/experiment-queue` for batches.
   Give each batch a separate manifest, state and log directory. Set top-level
   `"managed": true` in the final manifest and use `<run_id>_<job.id>` for
   each queue job ID. Collect `queue_state.json` including attempt history.
   The queue returns OOM failures to the parent. Send `attach` with `id, handle`
   as soon as the scheduler or process is known.
4. Send `finish` with `id, actual, log, status`. Use measured GPU-hours including
   failed attempts. For `failed` give `failure` and preserve partial artifacts.
   A failed launch costs zero only if confirmed unstarted. Infrastructure failure
   is never a scientific rejection. An authorized retry uses the original
   specification plus `retry` set to the failed ID and a fresh reservation.
   Carry the provider retry limit in `max_attempts` (default three attempts).
   A `completed` job supplies `output` and, for pilot/full, primary `score`.
   Supply comparable `cost` and `complexity` when measured (lower is better).
   Check totals after every finish. Active commitments and actual spend survive
   restarts. The budget is the same for drafts and submissions.
5. For `pilot` and `full`, run the baseline first on the same design as the
   candidates. Reuse it across matched comparisons. An idea must advance on
   the subset before full evaluation unless the policy explains why screening
   cannot work. Full evaluation uses the complete comparison suite and the
   strongest credible comparator. For fixed studies follow the original
   protocol directly. Additional stages are `sanity`, `control`, `supplement`
   (one targeted question per lineage), `ablation` and `review-test`.

## Compare and refine

Send `assess` for a completed primary job with `id, reviewer, trace, reason`
and a reviewer `verdict` of `advance`, `revise`, `retire` or `inconclusive`.
For open work include `against`, the matched baseline job ID on pilots and
the current best full job ID on full comparisons (use the full baseline until
a candidate wins). Use `constraints_met: true` only after checking the frozen
protocol. A pilot only decides whether to scale up. Keep all evidence and
reasoning. Use `fair: true, refuted: true` only for a genuine refutation.

Full advancement requires the `/result-to-claim` checkpoint with primary
`supported: true` and `confidence` of `medium` or `high`. For fixed work
record `outcome` as `positive` or `negative` according to the evidence.
For open work give `interval: [lower, upper]` for the paired advantage over
the incumbent, oriented so positive favors the challenger. Use the agreed
uncertainty procedure, or a point interval for an exact deterministic result.
Missing uncertainty means inconclusive. The lower bound must exceed `gain`
to win outright. Otherwise only an interval entirely within ±`margin` (or
entirely non-negative when `margin` is configured) permits
a tiebreak. Prefer lower measured complexity or cost without regressions on
the other. Conflicts and uncertain results keep the incumbent. Never select
from a pilot alone or convert an infrastructure failure to a loss.

Use `/ablation-planner` on the selected version. Compare each component to a
matched removal. If warranted, propose one `ablation` revision with the selected
parent and run the full comparison directly. Repeat affected ablations after
a win. Fixed studies use controls only. Keep changes in separate workspaces.
When a winner changes, archive the prior evidence and reopen affected phases.
Use the actual selected contract and results for `/auto-review-loop` and the
full final `/result-to-claim` review. After the qualifying summary gate,
send `seal` with `candidate, supported, reviewer, trace` from the final claims
review. This binds the four canonical handoff files to the selected version.

## Manuscript feedback

Keep `AUTO_WRITE=false` as the default. For a later explicit manual handoff
check `status` for `stale_files` and send `writing` with any explicit assurance
override before Phase 5 `feedback`. Preserve the original run
ID through deferred venue and figure checkpoints and pass `research_run` and
`candidate` to paper-claim audits so they inspect `.aris/experiments/<run_id>/<candidate>/`.
Never attach a standalone
paper or a text-only resubmission to a research run by guessing its ID.

During paper writing, send `feedback` with `candidate, paper` (revision ID),
`action, reason, reviewer, trace` (using a fresh trace). Use the saved results first.

- `test` includes `claim, test, criterion` for a specific unresolved question.
  Admit up to two targeted follow-up experiment requests (`action: test`). Schedule through the parent as
  `review-test`, review changed evidence and refresh claims, figures, tables and
  the handoff before reviewing the revised paper. When unaffordable, qualify
  the claim or record the gap.
- For the final assessment, use a fresh reviewer to judge the revised paper,
  unresolved critiques and responses against the venue bar. `redesign` permits
  one `paper-review` challenger in open work only. Apply the full comparison rule.
  On a win, archive the old `PAPER_ACCEPTANCE_CONTRACT.md`, negotiate a new
  version and repeat affected ablations, research review, writing and audits.
  On a loss, retain the original version and disclose unresolved objections.
- `accept` records a favorable paper review only. `stop` records an unresolved
  blocker. Preserve all current ARIS readiness checks. Only a successful
  verifier with accepted overall assurance may certify submission readiness.
  Keep provisional receipts provisional. No scientific review or integrity
  check can be waived by the scheduler.
