"""Experiment planning, tracking and selection for /research-pipeline.

Skills own scientific judgments and actual launches. This helper admits work,
records immutable evidence and applies the comparison policy. See the shared
research-runs.md for the JSON event contract. No event executes a command.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

if __package__:
    from . import run_state
    from .provenance import content_hash, model_family
else:
    import run_state
    from provenance import content_hash, model_family

PHASES = ["idea-discovery", "experiment-bridge", "auto-review-loop", "summary", "paper-writing"]
HANDOFF = (
    "idea-stage/docs/research_contract.md",
    "refine-logs/EXPERIMENT_RESULTS.md",
    "CLAIMS_FROM_RESULTS.md",
    "NARRATIVE_REPORT.md",
)
ACTIVE = {"reserved", "running"}
PRIMARY = {"pilot", "full"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def string(data, key):
    value = data.get(key)
    require(isinstance(value, str) and value.strip(), f"missing or empty {key}")
    return value.strip()


def number(value, *, signed=False):
    require(
        type(value) in (int, float) and math.isfinite(value) and (signed or value >= 0),
        f"invalid measurement or limit: {value!r}",
    )
    return value


def integer(value):
    require(type(value) is int and value >= 0, "expected a nonnegative integer")
    return value


def route(request, brief="", mode=None):
    """Use the parent's semantic reading for free-form tasks, with a conservative fallback."""
    require(mode in (None, "open", "fixed"), "mode must be open or fixed")
    if mode == "fixed":
        return "fixed", "specified study"
    hard_fixed = (
        r"\b(replicate|replication of|reproduce|reproduction of|"
        r"do not (?:change|modify|replace)|keep (?:the |my )?method fixed)\b"
    )
    validate_fixed = (
        r"\b(validation of|validate (?:(?:my|our|this|the) )?"
        r"(?:(?:proposed|existing|given|specified|current|prior|published) )?"
        r"(?:method|approach|model|algorithm|architecture|system|framework|"
        r"claim|claims|result|results|hypothesis|paper|protocol|implementation|baseline|idea|solution))\b"
    )
    bare_validate = r"\bvalidate\b"
    open_goal = r"\b(improve|develop|discover|design|solve|outperform|explore|invent|optimize)\b"
    if re.search(hard_fixed, request, re.IGNORECASE) or re.search(validate_fixed, request, re.IGNORECASE):
        return "fixed", "request specifies validation, replication or a locked method"
    if mode == "open" or re.search(open_goal, request, re.IGNORECASE):
        return "open", "objective permits competing methods"
    if re.search(bare_validate, request, re.IGNORECASE):
        return "fixed", "request specifies validation, replication or a locked method"
    if (
        not re.search(hard_fixed, brief, re.IGNORECASE)
        and not re.search(validate_fixed, brief, re.IGNORECASE)
        and re.search(open_goal, brief, re.IGNORECASE)
    ):
        return "open", "brief permits competing methods"
    return "fixed", "unclear scope: preserve the method and clarify before alternatives"


def initialize(root, run_id, data):
    request = string(data, "request")
    executor = string(data, "executor") if "executor" in data else "claude"
    require(model_family(executor) not in ("unknown", "deterministic"), "invalid executor model")
    brief = Path(root) / "RESEARCH_BRIEF.md"
    mode, why = route(request, brief.read_text(encoding="utf-8") if brief.exists() else "", data.get("mode"))
    effort = data.get("effort", "balanced")
    require(effort in ("lite", "balanced", "max", "beast"), "invalid effort")
    assurance = data.get("assurance", "submission" if effort in ("max", "beast") else "draft")
    require(assurance in ("draft", "submission"), "invalid assurance")
    require(data.get("direction") in ("min", "max"), "direction must be min or max")
    for key in ("objective", "protocol", "metric", "rule", "reference", "constraints"):
        string(data, key)
    for key in ("gpu_hours", "margin", "gain", "pilot_hours", "pilot_max_hours"):
        if data.get(key) is not None:
            number(data[key])
    for key in ("auto_write", "auto_proceed", "human_checkpoint", "provisional_advances", "require_baseline"):
        require(type(data.get(key, False)) is bool, f"invalid {key}")
    controls = data.get("required_controls", [])
    require(
        isinstance(controls, list) and all(isinstance(k, str) and k.strip() for k in controls),
        "required_controls must list the protocol's control test keys",
    )
    require(integer(data.get("max_attempts", 3)) > 0, "max_attempts must be positive")
    if "pilot_exception" in data:
        string(data, "pilot_exception")
    reason = why if data.get("mode", mode) != mode else data.get("reason") or why
    policy = dict(
        data,
        executor=executor,
        mode=mode,
        reason=reason,
        effort=effort,
        assurance=assurance,
        auto_write=data.get("auto_write", False),
        auto_proceed=data.get("auto_proceed", True),
        gpu_hours=data.get("gpu_hours"),
        gain=number(data.get("gain", 0)),
        pilot_hours=number(data.get("pilot_hours", 8)),
        pilot_max_hours=number(data.get("pilot_max_hours", 2)),
        max_pilots=integer(data.get("max_pilots", 2 if effort == "lite" else 3)),
        max_pivots=integer(data.get("max_pivots", 1)),
        max_rounds=min(4, integer(data.get("max_rounds", 4))),
    )
    versions = {"baseline": {"kind": "baseline", "idea": policy["reference"]}}
    if mode == "fixed":
        versions["target"] = {"kind": "fixed", "idea": policy["reference"], "lineage": "target"}
    research = {
        "version": 1,
        "policy": policy,
        "versions": versions,
        "jobs": {},
        "reviews": [],
        "feedback": [],
        "sealed_traces": [],
        "selected": None,
        "verified": None,
    }
    state = run_state.start_run(
        root,
        run_id,
        PHASES,
        executor=executor,
        provisional_advances=data.get("provisional_advances", False),
        research=research,
    )
    require("research" in state, "legacy run: resume the original workflow")
    require(state["research"]["policy"] == policy, "run exists with another policy; use status")
    return summary(state)


def budget(r, pilots=False):
    jobs = [j for j in r["jobs"].values() if not pilots or j["stage"] == "pilot"]
    cap = r["policy"]["pilot_hours" if pilots else "gpu_hours"]
    spent = math.fsum(j["actual"] for j in jobs if j["status"] not in ACTIVE)
    committed = math.fsum(j["estimate"] for j in jobs if j["status"] in ACTIVE)
    return {
        "cap": cap,
        "spent": spent,
        "committed": committed,
        "available": None if cap is None else round(cap - spent - committed, 10),
    }


def changed_files(root, r):
    if not r["verified"]:
        return []
    return [
        name
        for name, digest in r["verified"]["files"].items()
        if not (Path(root) / name).is_file() or content_hash(str(Path(root) / name)) != digest
    ]


def summary(state):
    r = state["research"]
    pending = {k: v for k, v in r["jobs"].items() if v["status"] in ACTIVE}
    return {
        "policy": r["policy"],
        "selected": r["selected"],
        "verified": r["verified"],
        "protocol_review": r.get("protocol_review"),
        "versions": r["versions"],
        "pending": pending,
        "feedback": r["feedback"],
        "reviews": r["reviews"],
        "budget": budget(r),
        "pilots": budget(r, True),
        "resume": next(
            (p["phase"] for p in state["phases"] if p["status"] not in run_state._terminal_statuses(state)),
            None,
        ),
    }


def prioritize(r, event):
    """Fit the most decision-relevant next test to both remaining allowances.

    The parent supplies scientific priorities. Adjust estimates for observed
    overruns on comparable workloads without changing the underlying ranking.
    Reservations always recheck both caps under the write lock.
    """
    choices = []
    for option in event["options"]:
        require(isinstance(option, dict), "each option must be an object")
        candidate, stage = string(option, "candidate"), string(option, "stage")
        test = string(option, "test")
        samples = [
            j
            for j in r["jobs"].values()
            if j["stage"] == stage
            and j["status"] == "completed"
            and j["design"] == option["design"]
            and j["estimate"]
        ]
        factor = max([1.0] + [j["actual"] / j["estimate"] for j in samples])
        estimate = round(number(option["estimate"]) * factor, 10)
        try:
            result = reserve({"research": r}, dict(option, estimate=estimate), preview=True)
        except ValueError:
            continue
        if result["dispatch"]:
            choices.append((integer(option["priority"]), estimate, candidate, stage, test))
    if not choices:
        return {"next": None}
    _, estimate, candidate, stage, test = min(choices)
    return {"next": test, "candidate": candidate, "stage": stage, "estimate": estimate}


def receipt(state, event):
    reviewer = string(event, "reviewer")
    family = model_family(reviewer)
    executor_family = state.get("executor_family")
    require(
        family not in ("unknown", "deterministic")
        and isinstance(executor_family, str)
        and executor_family not in ("unknown", "deterministic"),
        "unavailable scientific review",
    )
    same = family == executor_family
    require(not same or state["policy"]["provisional_advances"], "independent review required")
    return {
        "reviewer": reviewer,
        "trace": string(event, "trace"),
        "standing": "provisional" if same else "accepted",
    }


def propose(state, event):
    r = state["research"]
    p, versions = r["policy"], r["versions"]
    require(p["mode"] == "open", "fixed method cannot be replaced")
    name, kind = string(event, "id"), string(event, "kind")
    require(
        re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", name) and name not in versions,
        "invalid or duplicate candidate",
    )
    parent = event.get("parent")
    if kind == "idea":
        require(parent is None, "new ideas do not have parents")
    if r["verified"]:
        require(kind == "paper-review", "only paper review can reopen a verified method")
    record = {
        "kind": kind,
        "idea": string(event, "idea"),
        "reason": string(event, "reason"),
        "parent": parent,
        "lineage": name,
        **receipt(state, event),
    }
    require(all(v["idea"] != record["idea"] for v in versions.values()), "duplicate idea")
    if kind != "idea":
        require(parent in versions and parent != "baseline", "a prior candidate is required")
        old = versions[parent]
    proposals = list(versions.values())
    if kind in ("idea", "revision", "pivot"):
        n = integer(event.get("round"))
        latest = max((v.get("round", 0) for v in proposals), default=0)
        require(1 <= n <= p["max_rounds"] and latest <= n <= latest + 1, "round limit or sequence")
        peers = [v for v in proposals if v.get("round") == n and v["kind"] != "tuning"]
        require(len(peers) < 2, "two candidates per round")
        require(sum(v.get("qualified", False) for v in proposals) < 4, "four successful ideas")
        if kind == "revision":
            require(old.get("round", 0) < n and old.get("decision"), "need earlier scientific feedback")
            require(not any(v["kind"] == kind for v in peers), "pair a revision with an untested idea")
        if kind == "pivot":
            require(
                old.get("refuted") and sum(v["kind"] == "pivot" for v in proposals) < p["max_pivots"],
                "a pivot requires a fair refutation and remaining allowance",
            )
        record["round"] = n
    elif kind == "tuning":
        require(old.get("decision") == "revise" and "round" in old, "reviewer must request revision")
        record.update(lineage=old["lineage"], round=old["round"])
        require(
            sum(v["kind"] == kind and v["lineage"] == record["lineage"] for v in proposals) < 2,
            "tuning limit",
        )
    elif kind in ("ablation", "paper-review"):
        require(parent == r["selected"], "only refine the selected method")
        if kind == "ablation":
            require(
                any(
                    j["candidate"] == parent and j["stage"] == "ablation" and j["status"] == "completed"
                    for j in r["jobs"].values()
                ),
                "missing ablation",
            )
            require(not any(v["kind"] == kind for v in proposals), "ablation revision limit")
        else:
            require(
                r["feedback"]
                and r["feedback"][-1]["action"] == "redesign"
                and not any(v["kind"] == kind for v in proposals),
                "paper review return unavailable",
            )
    else:
        raise ValueError("unknown candidate kind")
    versions[name] = record
    return record


def completed(r, candidate, stage):
    return [
        j
        for j in r["jobs"].values()
        if j["candidate"] == candidate and j["stage"] == stage and j["status"] == "completed"
    ]


def reserve(state, event, *, preview=False):
    """Return dispatch=true exactly once, before the worker starts."""
    r = state["research"]
    p = r["policy"]
    name, stage = string(event, "candidate"), string(event, "stage")
    require(name in r["versions"], f"unknown candidate: {name}")
    version = r["versions"][name]
    require(
        stage in PRIMARY | {"sanity", "ablation", "supplement", "control", "review-test"}, "unknown stage"
    )
    test = string(event, "test")
    design = event["design"]
    require(
        isinstance(design, dict)
        and all(design.get(k) for k in ("data", "split", "resources"))
        and isinstance(design.get("seeds"), list)
        and design["seeds"],
        "incomplete design",
    )
    command = string(event, "command")
    config = string(event, "config")
    code = string(event, "code")
    environment = string(event, "environment")
    estimate = number(event["estimate"])
    gpus = integer(event.get("gpus", 1))
    require((estimate > 0) == (gpus > 0), "use gpus=0 and estimate=0 only for CPU jobs")
    jobs = list(r["jobs"].values())
    # Canonical test names come from the experiment plan, independent of caller.
    previous = [j for j in jobs if j["candidate"] == name and j["test"] == test]
    if previous:
        last = previous[-1]
        require(
            last["design"] == design
            and last["code"] == code
            and last["config"] == config
            and last["environment"] == environment
            and last["command"] == command
            and last["gpus"] == gpus,
            "test identity changed; use a new test or candidate",
        )
        if last["status"] != "failed" or event.get("retry") != last["id"]:
            return {"dispatch": False, "job": last}
        require(last["stage"] == stage, "retry must preserve stage")
        require(len(previous) < integer(p.get("max_attempts", 3)), "attempt limit")
    else:
        require("retry" not in event, "unknown retry")
    if p["mode"] == "fixed":
        require(r.get("protocol_review"), "review the fixed protocol before launch")
        require(stage != "pilot", "no candidate pilots in a fixed study")
    scale_up_reason = string(event, "scale_up_reason") if "scale_up_reason" in event else None
    if stage in PRIMARY:
        stage_attempts = [j for j in jobs if j["candidate"] == name and j["stage"] == stage]
        require(len(stage_attempts) < integer(p.get("max_attempts", 3)), "attempt limit")
        if name != "baseline":
            prior_primary = [
                j
                for j in jobs
                if j["candidate"] == name and j["stage"] in PRIMARY and j["status"] == "completed"
            ]
            if any(j["code"] != code for j in prior_primary):
                can_scale_up = (
                    stage == "full"
                    and all(j["stage"] == "pilot" for j in prior_primary)
                    and scale_up_reason is not None
                )
                require(
                    can_scale_up,
                    "changed method requires a new candidate (or record scale_up_reason for engineering scale-up from pilot)",
                )
            if version["kind"] in ("ablation", "paper-review"):
                require(
                    version["parent"] == r["selected"] and stage == "full",
                    "refinement requires the current parent and a full evaluation",
                )
            elif p["mode"] == "open":
                require(
                    sum(v.get("qualified", False) for v in r["versions"].values()) < 4,
                    "four successful ideas",
                )
        require(
            not any(j["candidate"] == name and j["stage"] == stage and j["status"] != "failed" for j in jobs),
            "primary test already recorded",
        )
        if name != "baseline" and p["mode"] == "open":
            baseline = completed(r, "baseline", stage)
            require(baseline and baseline[0]["design"] == design, "missing or unmatched baseline")
            if (
                stage == "full"
                and version["kind"] not in ("ablation", "paper-review")
                and not p.get("pilot_exception")
            ):
                require(version.get("decision") == "advance", "pilot has not advanced")
        if stage == "pilot":
            require(not p.get("pilot_exception"), "pilot waived for this protocol")
            lineages = {
                r["versions"][j["candidate"]]["lineage"]
                for j in jobs
                if j["stage"] == stage and j["candidate"] != "baseline"
            }
            if name != "baseline":
                lineages.add(version["lineage"])
            require(len(lineages) <= p["max_pilots"], "pilot idea cap")
            require(
                estimate <= gpus * p["pilot_max_hours"] and estimate <= budget(r, True)["available"],
                "pilot budget exceeded",
            )
    if stage == "supplement":
        require(name != "baseline" and completed(r, name, "full"), "missing full result")
        for j in jobs:
            if j["stage"] == stage and r["versions"][j["candidate"]]["lineage"] == version["lineage"]:
                require(previous and j["test"] == test and j["candidate"] == name, "one supplement per idea")
    if stage in ("review-test", "ablation"):
        require(name == r["selected"], "test the selected method")
    if stage == "review-test":
        require(
            any(
                f["action"] == "test" and f["candidate"] == name and f["test"] == test for f in r["feedback"]
            ),
            "missing review request",
        )
    available = budget(r)["available"]
    require(available is None or estimate <= available, "insufficient compute budget")
    if preview:
        return {"dispatch": True}
    job_id = f"j{len(jobs) + 1:04d}"
    directory = f".aris/experiments/{state['run_id']}/{name}/{job_id}"
    job = {
        "command": command,
        "code": code,
        "config": config,
        "environment": environment,
        "candidate": name,
        "stage": stage,
        "test": test,
        "design": design,
        "estimate": estimate,
        "id": job_id,
        "status": "reserved",
        "directory": directory,
        "gpus": gpus,
        "created": run_state._now(),
    }
    if "retry" in event:
        job["retry"] = event["retry"]
    if scale_up_reason is not None:
        job["scale_up_reason"] = scale_up_reason
    r["jobs"][job_id] = job
    return {"dispatch": True, "job": job}


def update_job(state, event, op):
    r = state["research"]
    job_id = string(event, "id")
    require(job_id in r["jobs"], f"unknown job: {job_id}")
    job = r["jobs"][job_id]
    if op == "attach":
        handle = string(event, "handle")
        require(
            job["status"] in ACTIVE and job.get("handle", handle) == handle, "cannot replace a job handle"
        )
        job.update(status="running", handle=handle)
        return job
    require(job["status"] in ACTIVE, "attempt already settled")
    actual = number(event["actual"])
    status = string(event, "status")
    require(status in ("failed", "completed"), "invalid outcome")
    job.update(actual=actual, status=status, log=string(event, "log"), ended=run_state._now())
    if status == "failed":
        job["failure"] = string(event, "failure")
        return job
    job["output"] = string(event, "output")
    if job["stage"] in PRIMARY:
        job["score"] = number(event["score"], signed=True)
        for k in ("cost", "complexity"):
            if k in event:
                job[k] = number(event[k])
    if job["candidate"] == r["selected"] and job["stage"] != "sanity":
        run_state.invalidate_from(state, "experiment-bridge", "new evidence " + job["id"])
        r["verified"] = None
    return job


def compare(policy, job, incumbent, interval):
    """A paired interval for the signed primary advantage, higher is always better."""
    delta = (job["score"] - incumbent["score"]) * (1 if policy["direction"] == "max" else -1)
    require(isinstance(interval, list) and len(interval) == 2, "need paired advantage interval")
    lo, hi = (number(x, signed=True) for x in interval)
    require(
        lo <= hi
        and (lo <= delta or math.isclose(lo, delta, rel_tol=1e-9, abs_tol=1e-12))
        and (delta <= hi or math.isclose(delta, hi, rel_tol=1e-9, abs_tol=1e-12)),
        "interval excludes observed advantage",
    )
    margin = policy.get("margin")
    if lo > policy["gain"]:
        return "gain"
    if margin is not None and lo >= -margin and (hi <= margin or lo >= 0):
        differences = [job[k] - incumbent[k] for k in ("complexity", "cost") if k in job and k in incumbent]
        if differences and min(differences) < 0 and max(differences) <= 0:
            return "tiebreak"
        return "equivalent"
    return "loss" if hi < 0 else "inconclusive"


def assess(state, event):
    r = state["research"]
    job_id = string(event, "id")
    require(job_id in r["jobs"], f"unknown job: {job_id}")
    job = r["jobs"][job_id]
    name, stage = job["candidate"], job["stage"]
    require(
        name != "baseline" and job["status"] == "completed" and stage in PRIMARY,
        "assessment needs a completed candidate pilot or full evaluation",
    )
    candidate = r["versions"][name]
    verdict = string(event, "verdict")
    require(verdict in ("advance", "revise", "retire", "inconclusive"), "unknown reviewer decision")
    require(
        not any(j["status"] in ACTIVE and j["candidate"] == name for j in r["jobs"].values()),
        "evidence still pending",
    )
    require(
        not any(j["candidate"] == name and j["stage"] == "full" for j in r["jobs"].values())
        or stage == "full",
        "cannot revisit a pilot after scale-up",
    )
    if stage == "pilot":
        require(not any(review["id"] == job["id"] for review in r["reviews"]), "pilot already assessed")
    trace = string(event, "trace")
    require(
        not any(review["trace"] == trace for review in r["reviews"]), "review trace already used"
    )
    record = {
        **receipt(state, event),
        "id": job["id"],
        "verdict": verdict,
        "constraints_met": event.get("constraints_met"),
        "confidence": event.get("confidence"),
        "supported": event.get("supported"),
        "fair": event.get("fair"),
        "reason": string(event, "reason"),
        "candidate": name,
        "evidence": [
            j["id"] for j in r["jobs"].values() if j["candidate"] == name and j["status"] == "completed"
        ],
    }
    if verdict == "advance":
        require(event.get("constraints_met") is True, "constraints not met")
    fixed = r["policy"]["mode"] == "fixed"
    current = r["selected"]
    if fixed:
        require(name == "target" and verdict != "revise", "preserve the fixed method")
    else:
        reference = current if stage == "full" and current and current != name else "baseline"
        incumbent = completed(r, reference, stage)[0]
        require(event.get("against") == incumbent["id"], "stale comparator; reassess")
        record["against"] = incumbent["id"]
    if stage == "full" and verdict == "advance":
        if fixed and r["policy"].get("require_baseline"):
            require(completed(r, "baseline", "full"), "the protocol requires a baseline")
        controls = {j["test"] for j in completed(r, name, "control")}
        missing = set(r["policy"].get("required_controls", [])) - controls
        require(not missing, f"missing controls: {sorted(missing)}")
        require(
            event.get("supported") is True and event.get("confidence") in ("medium", "high"),
            "a supported full result is required",
        )
        if fixed:
            outcome = string(event, "outcome")
            require(outcome in ("positive", "negative"), "report the fixed study outcome")
        else:
            outcome = compare(r["policy"], job, incumbent, event.get("interval"))
            record["interval"] = event["interval"]
        record["outcome"] = outcome
        if outcome in ("gain", "tiebreak", "positive", "negative"):
            candidate["qualified"] = True
            if current != name:
                run_state.invalidate_from(state, "experiment-bridge", "selected " + name)
                r["selected"], r["verified"] = name, None
        else:
            verdict = "inconclusive" if outcome == "inconclusive" else "retire"
    if stage == "full" and verdict == "retire" and event.get("refuted") is True:
        require(
            event.get("confidence") in ("medium", "high") and event.get("fair") is True,
            "pivot needs a fair, confident refutation",
        )
        candidate["refuted"] = True
    if stage == "full" and verdict != "advance":
        candidate.pop("qualified", None)
    if name == current and verdict != "advance":
        run_state.invalidate_from(state, "experiment-bridge", "support withdrawn for " + name)
        r["selected"], r["verified"] = None, None
    candidate["decision"] = record["decision"] = verdict
    record["selected"] = r["selected"]
    r["reviews"].append(record)
    return record


def seal(root, state, event):
    """Bind the writing handoff to current evidence and actual research review."""
    r = state["research"]
    require(r["selected"] and r["selected"] == event.get("candidate"), "no matching selected method")
    require(not changed_files(root, r), "stale handoff: reopen the affected reviews")
    require(not r["verified"], "handoff already sealed; reopen before resealing")
    require(not any(j["status"] in ACTIVE for j in r["jobs"].values()), "jobs still pending")
    for phase in PHASES[:4]:
        ph = run_state._find_phase(state, phase)
        if phase == "idea-discovery" and r["policy"]["mode"] == "fixed":
            require(ph["status"] == "skipped", "fixed studies skip discovery")
        else:
            require(
                ph["status"] in run_state._terminal_statuses(state) - {"skipped"},
                f"phase review incomplete: {phase}",
            )
    if r["policy"]["mode"] == "open":
        discovery_phase = run_state._find_phase(state, "idea-discovery")
        require(
            discovery_phase["review_independence"] in ("same-family", "cross-family"),
            "idea discovery review must be scientific",
        )
    review = run_state._find_phase(state, "auto-review-loop")
    require(
        review["review_independence"] in ("same-family", "cross-family"), "research review must be scientific"
    )
    require(event.get("supported") is True, "final claims unsupported")
    trace = string(event, "trace")
    prior_traces = set(r.get("sealed_traces", []))
    previous = r.get("last_verified")
    if previous:
        prior_traces.add(previous["claims_review"]["trace"])
    require(trace not in prior_traces, "superseded final claims review")
    files = {}
    for path in HANDOFF:
        source = Path(root) / path
        require(source.is_file() and source.stat().st_size, "missing handoff: " + path)
        files[path] = content_hash(str(source))
    claims_text = (Path(root) / HANDOFF[2]).read_text(encoding="utf-8")
    require(
        not re.search(r"(?im)^\s*(?:verdict\s*:\s*)?REVIEW_UNAVAILABLE\b", claims_text),
        "final review unavailable",
    )
    snapshot = {
        "candidate": r["selected"],
        "research_review": review["verdict_id"],
        "claims_review": receipt(state, event),
        "files": files,
        "evidence": [
            j["id"]
            for j in r["jobs"].values()
            if j["candidate"] in (r["selected"], "baseline") and j["status"] == "completed"
        ],
    }
    r["verified"] = r["last_verified"] = snapshot
    r.setdefault("sealed_traces", [])
    if trace not in r["sealed_traces"]:
        r["sealed_traces"].append(trace)
    return snapshot


def feedback(root, state, event):
    r = state["research"]
    require(
        r["verified"] and event.get("candidate") == r["selected"], "review the current verified handoff first"
    )
    require(r["policy"]["auto_write"], "writing disabled")
    require(not changed_files(root, r), "stale handoff: reopen the affected reviews")
    require(not any(j["status"] in ACTIVE for j in r["jobs"].values()), "jobs still pending")
    action = string(event, "action")
    require(action in ("test", "redesign", "accept", "stop"), "invalid response")
    record = {
        **receipt(state, event),
        "action": action,
        "candidate": r["selected"],
        "reason": string(event, "reason"),
        "paper": string(event, "paper"),
    }
    previous = [f for f in r["feedback"] if f["action"] == action]
    if action == "test":
        record.update(
            test=string(event, "test"), claim=string(event, "claim"), criterion=string(event, "criterion")
        )
        if any(f["test"] == record["test"] and f["candidate"] == r["selected"] for f in previous):
            return {"duplicate": True}
        require(len(previous) < 2, "experimental review limit")
    if action == "redesign":
        require(r["policy"]["mode"] == "open" and not previous, "method return unavailable")
    used_traces = (
        {f["trace"] for f in r["feedback"]}
        | {rev["trace"] for rev in r["reviews"]}
        | set(r.get("sealed_traces", []))
    )
    if r.get("last_verified"):
        used_traces.add(r["last_verified"]["claims_review"]["trace"])
    if r.get("protocol_review"):
        used_traces.add(r["protocol_review"]["trace"])
    require(record["trace"] not in used_traces, "review trace already used")
    if action in ("test", "redesign"):
        run_state.invalidate_from(state, "paper-writing", "review request: " + record["trace"])
    r["feedback"].append(record)
    return record


def apply(root, run_id, op, event=None):
    """Python and CLI share the same serialized transitions."""
    event = {} if event is None else event
    require(isinstance(event, dict), "event must be an object")
    if op == "init":
        return initialize(root, run_id, event)
    if op in ("status", "prioritize"):
        state = run_state.load_run(root, run_id)
        require("research" in state, "legacy run: resume the original workflow")
        if op == "status":
            return {**summary(state), "stale_files": changed_files(root, state["research"])}
        return prioritize(state["research"], event)
    with run_state.research_update(root, run_id) as state:
        r = state["research"]
        if op == "protocol":
            require(r["policy"]["mode"] == "fixed", "protocol review is for fixed studies")
            require(not r["jobs"], "protocol is locked after dispatch")
            r["protocol_review"] = receipt(state, event)
            return r["protocol_review"]
        if op == "propose":
            return propose(state, event)
        if op == "reserve":
            return reserve(state, event)
        if op in ("attach", "finish"):
            return update_job(state, event, op)
        if op == "assess":
            return assess(state, event)
        if op == "seal":
            return seal(root, state, event)
        if op == "feedback":
            return feedback(root, state, event)
        if op == "reopen":
            run_state.invalidate_from(state, "experiment-bridge", string(event, "reason"))
            r["verified"] = None
            return summary(state)
        if op == "writing":
            # An explicit manual handoff can reopen a report-only run.
            require(r["verified"], "no verified handoff")
            require(not changed_files(root, r), "stale handoff: reopen the affected reviews")
            policy = r["policy"]
            assurance = event.get("assurance", policy["assurance"])
            require(assurance in ("draft", "submission"), "invalid assurance")
            if not policy["auto_write"] or assurance != policy["assurance"]:
                run_state.invalidate_from(state, "paper-writing", "new writing settings")
                policy.update(auto_write=True, assurance=assurance)
            return policy
        raise ValueError("unknown action")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action",
        choices=(
            "init",
            "status",
            "prioritize",
            "protocol",
            "propose",
            "reserve",
            "attach",
            "finish",
            "assess",
            "seal",
            "feedback",
            "reopen",
            "writing",
        ),
    )
    parser.add_argument("root")
    parser.add_argument("run_id")
    parser.add_argument("event", nargs="?", help="JSON event file, or - for stdin")
    args = parser.parse_args()
    try:
        data = None
        if args.event:
            data = (
                json.load(sys.stdin)
                if args.event == "-"
                else json.loads(Path(args.event).read_text(encoding="utf-8"))
            )
        result = apply(args.root, args.run_id, args.action, data)
        print(json.dumps(result, ensure_ascii=False, allow_nan=False))
    except (OSError, ValueError, KeyError, TypeError, OverflowError) as exc:
        print(f"discovery: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
