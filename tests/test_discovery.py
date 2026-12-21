"""Managed research flows, with deterministic reviewers and an offline CPU worker."""

import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from tools import discovery as d
from tools import run_state as rs

ROOT = Path(__file__).resolve().parents[1]
RUN = "study"
POLICY = {
    "request": "Improve the method in this paper",
    "objective": "minimize error",
    "reference": "constant predictor",
    "metric": "MAE",
    "direction": "min",
    "protocol": "held-out regression",
    "constraints": "same inputs",
    "margin": 0.2,
    "rule": "paired absolute error on frozen examples",
    "gpu_hours": 100,
}
REVIEW = {"reviewer": "gemini", "trace": "protocol-1"}
CHOICE = dict(id="a", idea="linear predictor", kind="idea", round=1, reason="fit the trend", **REVIEW)


def send(root, op, **data):
    return d.apply(root, RUN, op, data)


def start(root, **overrides):
    return send(root, "init", **{**POLICY, **overrides})


def spec(name, stage, estimate=0, **changes):
    return {
        "candidate": name,
        "stage": stage,
        "test": stage,
        "command": "python train.py",
        "code": "code-" + name,
        "config": "config.json",
        "environment": "cpu-v1",
        "design": {
            "data": "v1",
            "split": "subset" if stage == "pilot" else "validation",
            "seeds": [7, 11],
            "resources": "10 epochs",
        },
        "estimate": estimate,
        "gpus": 1 if estimate else 0,
        **changes,
    }


def run(root, name, stage, score=1, estimate=0, **kwargs):
    result = send(root, "reserve", **spec(name, stage, estimate))
    assert result["dispatch"]
    job = result["job"]
    send(root, "attach", id=job["id"], handle="queue-" + job["id"])
    return send(
        root,
        "finish",
        id=job["id"],
        actual=estimate,
        status="completed",
        score=score,
        output=job["directory"] + "/metrics",
        log="log",
        **kwargs,
    )


def judge(root, job, against=None, **overrides):
    values = {
        "id": job["id"],
        "verdict": "advance",
        "reason": "matched test",
        "reviewer": "gemini",
        "trace": job["id"],
        "constraints_met": True,
        "supported": True,
        "confidence": "high",
    }
    if against:
        delta = against["score"] - job["score"]
        values.update(against=against["id"], interval=[delta, delta])
    return send(root, "assess", **{**values, **overrides})


def selected(root, **overrides):
    start(root, **overrides)
    send(root, "propose", **CHOICE)
    base = run(root, "baseline", "pilot", 5)
    judge(root, run(root, "a", "pilot", 4), base)
    full = run(root, "baseline", "full", 6)
    job = run(root, "a", "full", 4, cost=10, complexity=2)
    assert judge(root, job, full)["selected"] == "a"
    return job


def seal(root, name, codex=False, trace="primary"):
    state = rs.load_run(root, RUN)
    for phase in d.PHASES[:4]:
        if rs._find_phase(state, phase)["status"] == "skipped":
            continue
        rs.set_status(root, RUN, phase, "done")
        if codex and phase in ("idea-discovery", "auto-review-loop"):
            rs.mark_provisional(root, RUN, phase, trace + phase, "gpt")
        else:
            rs.accept(
                root,
                RUN,
                phase,
                trace + phase,
                "gemini" if phase in ("idea-discovery", "auto-review-loop") else "deterministic:files",
            )
    for file in d.HANDOFF:
        path = root / file
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(name + " " + trace)
    return send(
        root, "seal", candidate=name, reviewer="gpt" if codex else "gemini", trace=trace, supported=True
    )


@pytest.mark.parametrize(
    "request_text,mode",
    [
        ("Improve the method in this paper", "open"),
        ("Reproduce this paper", "fixed"),
        ("Validate my proposed method", "fixed"),
        ("Solve an open problem", "open"),
        ("Test an existing method", "fixed"),
        ("Improve accuracy but keep my method fixed", "fixed"),
    ],
)
def test_route_before_pilots(tmp_path, request_text, mode):
    status = start(tmp_path, request=request_text)
    assert status["policy"]["mode"] == mode
    assert status["resume"] == ("experiment-bridge" if mode == "fixed" else "idea-discovery")


def test_fixed_protocol_survives_retry_and_can_report_negative(tmp_path):
    (tmp_path / "RESEARCH_BRIEF.md").write_text("Improve performance")
    start(tmp_path, request="Reproduce this paper")
    with pytest.raises(ValueError, match="protocol"):
        run(tmp_path, "target", "full")
    send(tmp_path, "protocol", **REVIEW)
    with pytest.raises(ValueError, match="fixed"):
        send(tmp_path, "propose", **CHOICE)
    with pytest.raises(ValueError, match="pilot"):
        run(tmp_path, "target", "pilot")
    job = run(tmp_path, "target", "full")
    assert judge(tmp_path, job, outcome="negative")["selected"] == "target"
    with pytest.raises(ValueError, match="another policy"):
        start(tmp_path)
    assert send(tmp_path, "status")["selected"] == "target"


def test_budget_and_retry(tmp_path):
    start(tmp_path, effort="beast")
    assert send(tmp_path, "status")["policy"]["assurance"] == "submission"
    run(tmp_path, "baseline", "full", 4, 50)
    active = spec("baseline", "control", 10)
    intent = send(tmp_path, "reserve", **active)["job"]
    assert send(tmp_path, "status")["budget"]["available"] == 40
    send(tmp_path, "attach", id=intent["id"], handle="remote-1")
    assert not send(tmp_path, "reserve", **active)["dispatch"]
    other = spec("baseline", "control", 12, test="second")
    send(tmp_path, "reserve", **other)
    assert send(tmp_path, "status")["budget"]["available"] == 28
    with pytest.raises(ValueError, match="budget"):
        send(tmp_path, "reserve", **spec("baseline", "control", 29, test="third"))
    send(tmp_path, "finish", id=intent["id"], status="failed", log="oom.log", failure="oom", actual=3)
    with pytest.raises(ValueError, match="completed"):
        judge(tmp_path, intent)
    assert send(tmp_path, "status")["budget"]["available"] == 35
    assert not send(tmp_path, "reserve", **active)["dispatch"]
    retry = send(tmp_path, "reserve", **active, retry=intent["id"])
    assert retry["dispatch"] and retry["job"]["directory"] != intent["directory"]
    assert send(tmp_path, "status")["budget"]["available"] == 25
    with pytest.raises(ValueError, match="settled"):
        send(tmp_path, "finish", id=intent["id"], actual=0)
    assert not send(tmp_path, "reserve", **active, retry=intent["id"])["dispatch"]


@pytest.mark.skipif(rs.fcntl is None, reason="advisory locking requires fcntl")
def test_two_resumers_cannot_dispatch_twice(tmp_path):
    start(tmp_path)
    event = spec("baseline", "pilot", 2)
    with ThreadPoolExecutor(max_workers=4) as pool:
        intents = list(pool.map(lambda _: send(tmp_path, "reserve", **event), range(6)))
    assert sum(i["dispatch"] for i in intents) == 1
    assert len(send(tmp_path, "status")["pending"]) == 1
    assert start(tmp_path)["pilots"]["committed"] == 2


def test_adaptive_options_use_actual_cost_and_both_caps(tmp_path):
    start(tmp_path, gpu_hours=10, pilot_hours=1)
    job = send(tmp_path, "reserve", **spec("baseline", "control", 2))["job"]
    send(tmp_path, "finish", id=job["id"], actual=4, status="completed", output="results", log="log")
    options = [
        spec("baseline", "control", 4, priority=0, test="unaffordable"),
        spec("baseline", "pilot", 2, priority=0),
        spec("baseline", "control", 2, priority=1, test="informative"),
        spec("baseline", "control", 1, priority=2, test="cheap"),
    ]
    choice = send(tmp_path, "prioritize", options=options)
    assert choice["next"] == "informative" and choice["estimate"] == 4
    assert not send(tmp_path, "status")["pending"]
    with pytest.raises(ValueError, match="pilot budget"):
        run(tmp_path, "baseline", "pilot", estimate=2)


def test_failed_idea_guides_revision_and_pilot_cannot_win(tmp_path):
    start(tmp_path)
    send(tmp_path, "propose", **CHOICE)
    with pytest.raises(ValueError, match="baseline"):
        run(tmp_path, "a", "pilot")
    base = run(tmp_path, "baseline", "pilot", 5)
    with pytest.raises(ValueError, match="unmatched"):
        send(tmp_path, "reserve", **spec("a", "pilot", design={**base["design"], "seeds": [99]}))
    full = run(tmp_path, "baseline", "full", 2)
    with pytest.raises(ValueError, match="pilot"):
        run(tmp_path, "a", "full")
    assert judge(tmp_path, run(tmp_path, "a", "pilot", 1), base)["selected"] is None
    result = judge(tmp_path, run(tmp_path, "a", "full", 3), full)
    assert result["outcome"] == "loss" and result["selected"] is None
    send(
        tmp_path,
        "propose",
        id="b",
        kind="revision",
        round=2,
        parent="a",
        idea="regularized fit",
        reason="reduce measured overfit",
        **REVIEW,
    )
    judge(tmp_path, run(tmp_path, "b", "pilot", 3), base)
    assert judge(tmp_path, run(tmp_path, "b", "full", 1), full)["selected"] == "b"


@pytest.mark.parametrize(
    "score,interval,cost,size,expected",
    [
        (3, [0.4, 1.1], 40, 4, "b"),
        (4.1, [-0.15, 0.02], 5, 2, "b"),
        (4.1, [-0.4, 0.2], 5, 2, "a"),
        (4.5, [-0.6, -0.4], 1, 1, "a"),
        (4, [-0.1, 0.1], 4, 3, "a"),
        (4, [-0.1, 0.1], 10, 1, "b"),
    ],
)
def test_ablation_primary_then_proven_equivalence(tmp_path, score, interval, cost, size, expected):
    incumbent = selected(tmp_path)
    run(tmp_path, "a", "ablation")
    send(
        tmp_path,
        "propose",
        kind="ablation",
        id="b",
        parent="a",
        idea="prune",
        reason="remove redundant component",
        **REVIEW,
    )
    changed = run(tmp_path, "b", "full", score, cost=cost, complexity=size)
    assert judge(tmp_path, changed, incumbent, interval=interval)["selected"] == expected


def test_same_family_and_review_test_deduplication(tmp_path):
    selected(tmp_path, auto_write=True)
    with pytest.raises(ValueError, match="independent"):
        send(tmp_path, "propose", **{**CHOICE, "id": "b", "idea": "new", "reviewer": "claude"})
    seal(tmp_path, "a")
    event = dict(
        action="test",
        test="control-1",
        candidate="a",
        reason="confounding",
        paper="paper-v1",
        claim="gain",
        criterion="match budget",
        **REVIEW,
    )
    send(tmp_path, "feedback", **event)
    assert send(tmp_path, "feedback", **event)["duplicate"]
    event = spec("a", "review-test", 3, test="control-1")
    job = send(tmp_path, "reserve", **event)["job"]
    assert not send(tmp_path, "reserve", **{**event, "stage": "control"})["dispatch"]
    send(tmp_path, "finish", id=job["id"], actual=2, status="completed", log="log", output="result")
    assert send(tmp_path, "status")["verified"] is None
    assert rs.resume_point(tmp_path, RUN)["phase"] == "experiment-bridge"
    assert rs.load_run(tmp_path, RUN)["research"]["history"]


@pytest.mark.parametrize("wins", [True, False])
def test_paper_review_preserves_or_reopens_approved_version(tmp_path, wins):
    best = selected(tmp_path, auto_write=True)
    snapshot = seal(tmp_path, "a")
    event = dict(candidate="a", action="redesign", reason="conflated features", paper="paper-v1", **REVIEW)
    send(tmp_path, "feedback", **event)
    with pytest.raises(ValueError, match="unavailable"):
        send(tmp_path, "feedback", **event)
    send(
        tmp_path,
        "propose",
        id="b",
        kind="paper-review",
        parent="a",
        idea="independent features",
        reason="separate effects",
        **REVIEW,
    )
    job = run(tmp_path, "b", "full", 3 if wins else 5)
    judge(tmp_path, job, best)
    status = send(tmp_path, "status")
    assert status["selected"] == ("b" if wins else "a")
    assert status["verified"] == (None if wins else snapshot)
    assert status["resume"] == ("experiment-bridge" if wins else "paper-writing")
    assert rs.load_run(tmp_path, RUN)["research"]["last_verified"] == snapshot


@pytest.mark.parametrize("codex", [False, True], ids=["main", "codex"])
@pytest.mark.parametrize("fixed", [False, True], ids=["discovery", "replication"])
@pytest.mark.parametrize("output", ["report", "draft", "submission"])
def test_cpu_workflow(tmp_path, codex, fixed, output):
    """An interruption after dispatch or research review cannot change the outcome."""
    uninterrupted = cpu_workflow(tmp_path / "first", codex, fixed, output, resume=False)
    restored = cpu_workflow(tmp_path / "restored", codex, fixed, output, resume=True)
    assert restored == uninterrupted


def cpu_workflow(root, codex, fixed, output, resume):
    writing = output != "report"
    settings = {
        "request": ("Reproduce" if fixed else "Improve") + " this paper",
        "auto_write": writing,
        "executor": "gpt" if codex else "claude",
        "provisional_advances": codex,
        "effort": "max",
        "assurance": "submission" if output == "submission" else "draft",
    }
    start(root, **settings)
    if fixed:
        send(root, "protocol", **REVIEW)
    else:
        send(root, "propose", **CHOICE)
        send(root, "propose", **{**CHOICE, "idea": "quadratic", "id": "b"})

    def worker(name, stage):
        event = spec(name, stage)
        job = send(root, "reserve", **event)["job"]
        if resume:
            # Another invocation sees an unresolved launch and must not submit it.
            assert send(root, "status")["pending"][job["id"]]["status"] == "reserved"
            assert not send(root, "reserve", **event)["dispatch"]
        directory = root / job["directory"]
        directory.mkdir(parents=True)
        xs = range(2 if stage == "pilot" else 6)
        coefficient = {"baseline": 0, "target": 1, "a": 1, "b": 3}[name]
        values = [abs(coefficient * x - x) for x in xs]
        path = directory / "errors.json"
        path.write_text(json.dumps(values))
        return send(
            root,
            "finish",
            id=job["id"],
            actual=0,
            status="completed",
            score=sum(values) / len(values),
            output=str(path),
            log=str(path),
        )

    if fixed:
        judge(root, worker("target", "full"), outcome="positive")
        winner, count = "target", 1
    else:
        pilot = worker("baseline", "pilot")
        judge(root, worker("a", "pilot"), pilot)
        judge(root, worker("b", "pilot"), pilot, verdict="retire")
        comparator = worker("baseline", "full")
        judge(root, worker("a", "full"), comparator)
        winner, count = "a", 5
    snapshot = seal(root, winner, codex)
    if not writing:
        rs.set_status(root, RUN, "paper-writing", "skipped")
    if resume:
        report = json.loads(
            subprocess.check_output(
                [sys.executable, str(ROOT / "tools/discovery.py"), "status", str(root), RUN], cwd=root
            )
        )
    else:
        report = send(root, "status")
    assert report["verified"] == snapshot and report["selected"] == winner
    assert report["policy"]["assurance"] == settings["assurance"]
    assert report["verified"]["claims_review"]["standing"] == ("provisional" if codex else "accepted")
    if writing:
        send(
            root,
            "feedback",
            action="accept",
            candidate=winner,
            paper="paper-v1",
            reason="resolved",
            reviewer="gemini",
            trace="paper-accept-1",
        )
        if fixed:
            with pytest.raises(ValueError, match="unavailable"):
                send(
                    root, "feedback", action="redesign", candidate=winner, paper="v1", reason="new", **REVIEW
                )
    if output == "submission":
        from tests.test_verify_paper_audits import _write_audits

        paper = root / "paper"
        _write_audits(
            paper,
            "same-family" if codex else "cross-family",
            executor=settings["executor"],
            reviewer="gpt" if codex else "gemini",
        )
        subprocess.run(
            [
                "bash",
                str(ROOT / "tools/verify_paper_audits.sh"),
                str(paper),
                "--assurance",
                report["policy"]["assurance"],
            ],
            cwd=root,
            check=True,
            capture_output=True,
        )
        verdict = json.loads((paper / ".aris/audit-verifier-report.json").read_text())
        assert verdict["overall_assurance"] == ("provisional" if codex else "accepted")
    assert len(rs.load_run(root, RUN)["research"]["jobs"]) == count
    assert not report["pending"] and report["budget"]["spent"] == 0
    return report


def test_stale_handoff_and_superseded_reviews(tmp_path):
    selected(tmp_path)
    seal(tmp_path, "a")
    changed = tmp_path / d.HANDOFF[1]
    changed.write_text("corrected evidence")
    assert send(tmp_path, "status")["stale_files"] == [d.HANDOFF[1]]
    with pytest.raises(ValueError, match="stale"):
        send(tmp_path, "writing", assurance="submission")
    send(tmp_path, "reopen", reason="corrected evidence")
    rs.set_status(tmp_path, RUN, "auto-review-loop", "done")
    with pytest.raises(ValueError, match="superseded"):
        rs.accept(tmp_path, RUN, "auto-review-loop", "primaryauto-review-loop", "gemini")
    seal(tmp_path, "a", trace="corrected")
    before = send(tmp_path, "status")
    send(tmp_path, "writing", assurance="submission")
    after = send(tmp_path, "status")
    assert before["budget"] == after["budget"]
    assert not after["stale_files"] and after["policy"]["auto_write"]


def test_one_supplement_and_no_conflicting_retries(tmp_path):
    selected(tmp_path)
    spec1 = spec("a", "supplement")
    result = send(tmp_path, "reserve", **spec1)
    assert result["dispatch"]
    with pytest.raises(ValueError, match="identity"):
        send(tmp_path, "reserve", **{**spec1, "code": "changed"})
    with pytest.raises(ValueError, match="one supplement"):
        send(tmp_path, "reserve", **{**spec1, "test": "other"})
    assert not send(tmp_path, "reserve", **spec1)["dispatch"]


def test_fixed_study_requires_planned_controls(tmp_path):
    start(tmp_path, request="Validate this result", require_baseline=True, required_controls=["placebo"])
    send(tmp_path, "protocol", **REVIEW)
    job = run(tmp_path, "target", "full")
    with pytest.raises(ValueError, match="baseline"):
        judge(tmp_path, job, outcome="positive")
    run(tmp_path, "baseline", "full")
    with pytest.raises(ValueError, match="placebo"):
        judge(tmp_path, job, outcome="positive")
    control = send(tmp_path, "reserve", **spec("target", "control", test="placebo"))["job"]
    send(tmp_path, "finish", id=control["id"], status="completed", actual=0, log="log", output="out")
    assert judge(tmp_path, job, outcome="negative")["selected"] == "target"


def test_direction_change_needs_confident_refutation_and_budget(tmp_path):
    start(tmp_path, pilot_exception="Small benchmark", max_pivots=1)
    send(tmp_path, "propose", **CHOICE)
    base = run(tmp_path, "baseline", "full", 1)
    failed = run(tmp_path, "a", "full", 3)
    alternative = dict(
        id="b", idea="new direction", reason="failed prediction", parent="a", kind="pivot", round=2, **REVIEW
    )
    with pytest.raises(ValueError, match="refutation"):
        send(tmp_path, "propose", **alternative)
    judge(tmp_path, failed, base, verdict="retire", fair=True, refuted=True)
    send(tmp_path, "propose", **alternative)
    with pytest.raises(ValueError, match="allowance"):
        send(tmp_path, "propose", **{**alternative, "id": "c", "idea": "another direction"})


def test_round_and_tuning_limits(tmp_path):
    start(tmp_path)
    send(tmp_path, "propose", **CHOICE)
    base = run(tmp_path, "baseline", "pilot", 1)
    parent = "a"
    for index in range(3):
        job = run(tmp_path, parent, "pilot", 2)
        judge(tmp_path, job, base, verdict="revise")
        event = dict(
            id=f"rev{index}",
            parent=parent,
            kind="tuning",
            idea=f"adjust {index}",
            reason="reduce instability",
            **REVIEW,
        )
        if index < 2:
            send(tmp_path, "propose", **event)
            parent = event["id"]
        else:
            with pytest.raises(ValueError, match="tuning limit"):
                send(tmp_path, "propose", **event)
    send(tmp_path, "propose", **{**CHOICE, "id": "b", "idea": "second"})
    with pytest.raises(ValueError, match="two candidates"):
        send(tmp_path, "propose", **{**CHOICE, "id": "c", "idea": "third"})


@pytest.mark.parametrize(
    "pack,installer", [(".claude", "install_aris.sh"), (".agents", "install_aris_codex.sh")]
)
def test_pipeline_install_and_helper_from_outside_checkout(tmp_path, pack, installer):
    import os

    if os.name == "nt":
        pytest.skip("shell installer")
    project = tmp_path / "my research"
    home = tmp_path / "home"
    home.mkdir()
    (project / pack).mkdir(parents=True)
    env = {**os.environ, "HOME": str(home)}
    subprocess.run(
        [
            "bash",
            str(ROOT / "tools" / installer),
            str(project),
            "--aris-repo",
            str(ROOT),
            "--skills",
            "research-pipeline",
            "--quiet",
            "--no-doc",
        ],
        check=True,
        cwd=project,
        env=env,
        capture_output=True,
    )
    skills = project / pack / "skills"
    for child in (
        "research-pipeline",
        "experiment-plan",
        "experiment-bridge",
        "ablation-planner",
        "auto-review-loop",
        "idea-discovery",
        "experiment-queue",
        "result-to-claim",
    ):
        text = (skills / child / "SKILL.md").read_text()
        assert "research_run" in text and "../shared-references/research-runs.md" in text
    assert (skills / "shared-references/research-runs.md").is_file()
    assert not (skills / "paper-writing").exists()
    if pack == ".agents":
        manifest = (project / ".aris/installed-skills-codex.txt").read_text()
        repo = next(line.split("\t")[1] for line in manifest.splitlines() if line.startswith("repo_root\t"))
        tools = Path(repo) / "tools"
    else:
        tools = project / ".aris/tools"
    result = subprocess.run(
        [sys.executable, str(tools / "discovery.py"), "init", ".", "example", "-"],
        check=True,
        input=json.dumps(POLICY),
        text=True,
        capture_output=True,
        cwd=project,
        env=env,
    )
    assert json.loads(result.stdout)["policy"]["mode"] == "open"
    assert (
        subprocess.check_output(
            [sys.executable, str(tools / "run_state.py"), "resume", ".", "example"],
            cwd=project,
            env=env,
            text=True,
        ).strip()
        == "idea-discovery"
    )


def test_invalid_executor_and_missing_executor_family_fail_closed(tmp_path):
    for bad in ("", "   ", None, "mystery-model", "deterministic:local", 123):
        with pytest.raises(ValueError):
            start(tmp_path / f"bad_{type(bad).__name__}", executor=bad)
    root = tmp_path / "tampered"
    start(root)
    path = root / ".aris/runs" / f"{RUN}.json"
    state = json.loads(path.read_text())
    state["executor_family"] = None
    path.write_text(json.dumps(state))
    with pytest.raises(ValueError, match="unavailable"):
        send(root, "propose", **{**CHOICE, "reviewer": "claude-opus-4-6"})


def test_pilot_to_full_code_update_requires_scale_up_reason(tmp_path):
    start(tmp_path)
    send(tmp_path, "propose", **CHOICE)
    bp = run(tmp_path, "baseline", "pilot", 5)
    ap = send(tmp_path, "reserve", **spec("a", "pilot", code="pilot-sha1"))["job"]
    ap = send(tmp_path, "finish", id=ap["id"], actual=0, status="completed", score=3, output="o", log="l")
    judge(tmp_path, ap, bp)
    bf = run(tmp_path, "baseline", "full", 5)
    with pytest.raises(ValueError, match="changed method"):
        send(tmp_path, "reserve", **spec("a", "full", code="full-sha2"))
    full = send(
        tmp_path,
        "reserve",
        **spec("a", "full", code="full-sha2", scale_up_reason="added DDP harness after code review"),
    )["job"]
    assert full["scale_up_reason"] == "added DDP harness after code review"
    done = send(tmp_path, "finish", id=full["id"], actual=0, status="completed", score=2, output="o", log="l")
    assert judge(tmp_path, done, bf)["selected"] == "a"


@pytest.mark.parametrize(
    "request_text,mode_arg,brief,expected",
    [
        ("Improve the transformer and validate on GLUE", "open", "", "open"),
        ("Improve the transformer and validate on GLUE", None, "", "open"),
        ("Design and validate a novel optimizer", None, "", "open"),
        ("Validate LoRA on Llama", None, "Improve performance", "fixed"),
        ("Improve accuracy and validate my proposed method", "open", "", "fixed"),
        ("Reproduce Table 2 and improve upon it", "open", "", "fixed"),
        ("Run the study", None, "Improve the model and validate on CIFAR-10", "open"),
    ],
)
def test_route_distinguishes_benchmark_validation_from_fixed_studies(
    request_text, mode_arg, brief, expected
):
    mode, _ = d.route(request_text, brief=brief, mode=mode_arg)
    assert mode == expected


def test_trace_normalization_pilot_lock_and_multi_reopen_seal(tmp_path):
    start(tmp_path, auto_write=True)
    send(tmp_path, "propose", **CHOICE)
    bp = run(tmp_path, "baseline", "pilot", 5)
    ap = run(tmp_path, "a", "pilot", 4)
    judge(tmp_path, ap, bp, verdict="retire", trace="t1")
    with pytest.raises(ValueError, match="pilot already assessed"):
        judge(tmp_path, ap, bp, verdict="advance", trace="t2")

    send(tmp_path, "propose", **{**CHOICE, "id": "b", "idea": "better"})
    bp2 = run(tmp_path, "b", "pilot", 3)
    with pytest.raises(ValueError, match="review trace already used"):
        judge(tmp_path, bp2, bp, verdict="advance", trace=" t1 ")
    judge(tmp_path, bp2, bp, verdict="advance", trace="t2")
    bf = run(tmp_path, "baseline", "full", 6)
    bf_b = run(tmp_path, "b", "full", 3)
    assert judge(tmp_path, bf_b, bf, trace="t3")["selected"] == "b"

    seal(tmp_path, "b", trace="S1")
    with pytest.raises(ValueError, match="already sealed"):
        send(tmp_path, "seal", candidate="b", reviewer="gemini", trace="S_dup", supported=True)
    send(tmp_path, "reopen", reason="edit 1")
    seal(tmp_path, "b", trace="S2")
    send(tmp_path, "reopen", reason="edit 2")
    # Replaying S1 (with or without whitespace) after a second reopen must fail.
    for ph, rev in [("experiment-bridge", "deterministic:eb"), ("auto-review-loop", "gemini"), ("summary", "deterministic:s")]:
        rs.set_status(tmp_path, RUN, ph, "done")
        rs.accept(tmp_path, RUN, ph, "v3" + ph, rev)
    with pytest.raises(ValueError, match="superseded"):
        send(tmp_path, "seal", candidate="b", reviewer="gemini", trace="S1", supported=True)
    with pytest.raises(ValueError, match="superseded"):
        send(tmp_path, "seal", candidate="b", reviewer="gemini", trace=" S2 ", supported=True)
    # Prose mentioning REVIEW_UNAVAILABLE is allowed; a verdict line is rejected.
    claims = tmp_path / d.HANDOFF[2]
    claims.write_text("verdict: REVIEW_UNAVAILABLE\n")
    with pytest.raises(ValueError, match="final review unavailable"):
        send(tmp_path, "seal", candidate="b", reviewer="gemini", trace="S3", supported=True)
    claims.write_text("Earlier outage hit REVIEW_UNAVAILABLE; retried and passed.\n")
    send(tmp_path, "seal", candidate="b", reviewer="gemini", trace="S3", supported=True)
    with pytest.raises(ValueError, match="review trace already used"):
        send(
            tmp_path,
            "feedback",
            action="accept",
            candidate="b",
            paper="v1",
            reason="ok",
            reviewer="gemini",
            trace="S3",
        )


def test_compare_near_zero_float_and_positive_tiebreak():
    pol = {"direction": "max", "gain": 0.5, "margin": 0.2}
    assert d.compare(pol, {"score": 0.1 + 0.2}, {"score": 0.3}, [0.0, 0.0]) == "equivalent"
    assert (
        d.compare(
            pol,
            {"score": 0.5, "cost": 5, "complexity": 2},
            {"score": 0.3, "cost": 10, "complexity": 2},
            [0.1, 0.3],
        )
        == "tiebreak"
    )


def test_withdrawn_winner_clears_qualified_and_guardrails(tmp_path):
    job = selected(tmp_path, max_attempts=2)
    assert rs.load_run(tmp_path, RUN)["research"]["versions"]["a"]["qualified"] is True
    # Withdraw support for selected winner; qualified must be cleared.
    judge(tmp_path, job, rs.load_run(tmp_path, RUN)["research"]["jobs"]["j0003"], verdict="retire", trace="withdraw-1")
    assert not rs.load_run(tmp_path, RUN)["research"]["versions"]["a"].get("qualified")
    # prioritize ignores unknown candidate options instead of raising KeyError.
    choice = send(
        tmp_path,
        "prioritize",
        options=[
            spec("ghost", "control", 0, priority=0, test="c0"),
            spec("baseline", "control", 0, priority=1, test="c1"),
        ],
    )
    assert choice["next"] == "c1"
    # command/gpus are part of test identity, and renaming test cannot bypass primary max_attempts.
    c1 = spec("baseline", "control", 0, test="ctrl-id")
    send(tmp_path, "reserve", **c1)
    with pytest.raises(ValueError, match="identity"):
        send(tmp_path, "reserve", **{**c1, "command": "python other.py"})
    send(tmp_path, "propose", **{**CHOICE, "id": "b", "idea": "second"})
    for idx in range(2):
        res = send(tmp_path, "reserve", **spec("b", "pilot", test=f"pilot-{idx}"))
        send(tmp_path, "finish", id=res["job"]["id"], actual=0, status="failed", log="l", failure="oom")
    with pytest.raises(ValueError, match="attempt limit"):
        send(tmp_path, "reserve", **spec("b", "pilot", test="pilot-renamed"))
    # Open discovery rejects deterministic acceptance on idea-discovery.
    rs.set_status(tmp_path, RUN, "idea-discovery", "done")
    with pytest.raises(ValueError, match="scientific reviewer"):
        rs.accept(tmp_path, RUN, "idea-discovery", "det-1", "deterministic:bypass")
