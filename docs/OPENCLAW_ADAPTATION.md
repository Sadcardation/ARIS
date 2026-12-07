# OpenClaw Adaptation Guide (ARIS Workflow)

> Goal: run core ARIS research workflows conversationally in OpenClaw without Claude Code slash skills.

## 1. Adaptation Approach

ARIS orchestrates structured research pipelines:

- Workflow 1: literature survey -> idea generation -> novelty/feasibility check
- Workflow 2: experiment execution -> automated review loop -> iterative fixes

In OpenClaw, replace slash skills with staged prompts and explicit file artifacts.

---

## 2. Mapping (ARIS -> OpenClaw)

| ARIS skill | OpenClaw equivalent | Artifact |
|---|---|---|
| `/research-lit` | Run literature scan and structured synthesis | `outputs/lit_scan.md` |
| `/idea-creator` | Generate candidate ideas + MVP + failure signals | `outputs/idea_report.md` |
| `/run-experiment` | Produce experiment matrix, commands, and log paths | `outputs/experiment_plan.md` / `outputs/runbook.md` |
| `/auto-review-loop` | Multi-round review (score + minimal fixes) | `outputs/review_loop.md` |
| Full pipeline | Chain stages sequentially | `outputs/final_summary.md` |

---

## 3. Minimal Runnable Flow

### Stage 1: Literature Scan
```text
Execute Stage 1: scan literature on the target topic, write outputs/lit_scan.md, and list 5 concrete research gaps.
```

### Stage 2: Idea Generation
```text
Execute Stage 2: based on outputs/lit_scan.md, propose 3 candidate ideas in outputs/idea_report.md and rank Top 1 / Top 2.
```

### Stage 3: Experiment Runbook
```text
Execute Stage 3: based on Top 1, write the experiment matrix and schedule to outputs/experiment_plan.md and outputs/runbook.md.
```

### Stage 4: Review Loop
```text
Execute Stage 4: run up to 4 review rounds; record scores, weaknesses, and minimal fixes in outputs/review_loop.md.
```

---

## 4. Practical Guidelines

1. **File-first state**: every stage writes an explicit file artifact to avoid context drift.
2. **Bounded rounds**: cap review loops at 4 rounds by default.
3. **Traceable evidence**: log source paths and exact metrics for every claim.
4. **Safe edits**: checkpoint changes in git before applying major revisions.
