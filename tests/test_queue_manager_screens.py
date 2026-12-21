"""kill_screen must quit only the screen named exactly like the job.

`screen -S <name>` matches session names by prefix, so cleaning up a job whose
screen already exited would otherwise quit a live job whose id extends it
(`s42_N384_n50000` vs `s42_N384_n500000` in the build_manifest.py example).
"""

import importlib.util
from pathlib import Path

MODULE_PATH = (
    Path(__file__).resolve().parents[1]
    / "skills" / "experiment-queue" / "scripts" / "queue_manager.py"
)
SPEC = importlib.util.spec_from_file_location("queue_manager", MODULE_PATH)
queue_manager = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(queue_manager)

SCREEN_LS = (
    "There are screens on:\n"
    "\t4242.EQ_s42_N384_n500000\t(11/27/26 16:57:25)\t(Detached)\n"
    "\t4300.EQ_s42_N384_n150000\t(11/27/26 16:57:25)\t(Detached)\n"
    "2 Sockets in /run/screen/S-user.\n"
)


def _fake_run(listing, calls):
    def run(cmd, check=False, capture=True):
        calls.append(cmd)
        if cmd == "screen -ls":
            return listing, 0
        return "", 0
    return run


def test_kill_screen_leaves_a_longer_name_alone(monkeypatch):
    calls = []
    monkeypatch.setattr(queue_manager, "run", _fake_run(SCREEN_LS, calls))

    queue_manager.kill_screen("EQ_s42_N384_n50000")

    assert [c for c in calls if "-X quit" in c] == []


def test_kill_screen_quits_the_exact_session(monkeypatch):
    listing = SCREEN_LS.replace(
        "2 Sockets", "\t4100.EQ_s42_N384_n50000\t(11/27/26 16:57:25)\t(Detached)\n3 Sockets"
    )
    calls = []
    monkeypatch.setattr(queue_manager, "run", _fake_run(listing, calls))

    queue_manager.kill_screen("EQ_s42_N384_n50000")

    assert [c for c in calls if "-X quit" in c] == ["screen -S 4100.EQ_s42_N384_n50000 -X quit"]


def _duplicate_listing():
    return "\t4100.EQ_job\t(Detached)\n\t4200.EQ_job\t(Detached)\n"


def test_duplicate_exact_names_are_preserved(monkeypatch):
    import pytest
    calls = []
    monkeypatch.setattr(queue_manager, "run", _fake_run(_duplicate_listing(), calls))
    with pytest.raises(queue_manager.ScreenError, match="Ambiguous.*4100.EQ_job.*4200.EQ_job"):
        queue_manager.kill_screen("EQ_job")
    assert calls == ["screen -ls"]


def test_launch_refuses_duplicate_exact_names(monkeypatch):
    import pytest
    calls = []
    monkeypatch.setattr(queue_manager, "run", _fake_run(_duplicate_listing(), calls))
    with pytest.raises(queue_manager.ScreenError, match="Ambiguous"):
        queue_manager.launch_job({"id": "job", "cmd": "true"}, 0, "base", "/tmp", "/tmp", "true")
    assert not any("-dmS" in call or "-X quit" in call for call in calls)


def test_launch_refuses_session_remaining_after_cleanup(monkeypatch):
    import pytest
    calls = []
    monkeypatch.setattr(queue_manager, "run", _fake_run("\t4100.EQ_job\t(Detached)\n", calls))
    monkeypatch.setattr(queue_manager.time, "sleep", lambda _: None)
    with pytest.raises(queue_manager.ScreenError, match="launch refused"):
        queue_manager.launch_job({"id": "job", "cmd": "true"}, 0, "base", "/tmp", "/tmp", "true")
    assert not any("-dmS" in call for call in calls)


def test_step_records_cleanup_ambiguity_instead_of_success(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(queue_manager, "run", _fake_run(_duplicate_listing(), calls))
    monkeypatch.setattr(queue_manager, "resolve_conda_hook", lambda _: "true")
    monkeypatch.setattr(queue_manager, "free_gpus", lambda *_: [])
    monkeypatch.setattr(queue_manager, "job_status_check", lambda *_: ("completed", None))
    job = {"id": "job", "status": "running", "screen_name": "EQ_job", "gpu": 0}
    state = {"jobs": [job], "phases": []}
    queue_manager.step({}, state, str(tmp_path / "state.json"), str(tmp_path))
    assert job["status"] == "stuck"
    assert "Ambiguous" in job["error"]
    assert not any("-X quit" in call for call in calls)


def test_step_records_launch_ambiguity_without_starting_job(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(queue_manager, "run", _fake_run(_duplicate_listing(), calls))
    monkeypatch.setattr(queue_manager, "resolve_conda_hook", lambda _: "true")
    monkeypatch.setattr(queue_manager, "free_gpus", lambda *_: [0])
    job = {"id": "job", "status": "pending", "attempts": 0}
    monkeypatch.setattr(queue_manager, "pending_jobs_in_active_phases", lambda *_: [job])
    state = {"jobs": [job], "phases": []}
    queue_manager.step({}, state, str(tmp_path / "state.json"), str(tmp_path))
    assert job["status"] == "stuck"
    assert job["attempts"] == 0
    assert "Ambiguous" in job["error"]
    assert not any("-dmS" in call or "-X quit" in call for call in calls)


def test_cleanup_failure_is_reported(monkeypatch):
    import pytest
    calls = []
    def run(cmd, check=False, capture=True):
        calls.append(cmd)
        return ("\t4100.EQ_job\t(Detached)\n", 0) if cmd == "screen -ls" else ("", 1)
    monkeypatch.setattr(queue_manager, "run", run)
    with pytest.raises(queue_manager.ScreenError, match="Could not quit screen 4100.EQ_job"):
        queue_manager.kill_screen("EQ_job")
    assert calls[-2:] == ["screen -S 4100.EQ_job -X quit", "screen -ls"]


def test_cleanup_accepts_session_exiting_before_quit(monkeypatch):
    calls = []
    listings = iter(["\t4100.EQ_job\t(Detached)\n", "No Sockets found.\n"])
    def run(cmd, check=False, capture=True):
        calls.append(cmd)
        return (next(listings), 0) if cmd == "screen -ls" else ("", 1)
    monkeypatch.setattr(queue_manager, "run", run)
    queue_manager.kill_screen("EQ_job")
    assert calls == ["screen -ls", "screen -S 4100.EQ_job -X quit", "screen -ls"]


def test_managed_oom_returns_to_parent_and_records_attempt(monkeypatch, tmp_path):
    manifest = {"managed": True, "oom_retry": {"delay": 0, "max_attempts": 3},
                "phases": [{"name": "main", "jobs": [
                    {"id": "study_j0001", "cmd": "train", "expected_output": "metric.json"}]}]}
    path = str(tmp_path / "state.json")
    state = queue_manager.load_state(path, manifest)
    queue_manager.assign_jobs_to_phases(manifest, state)
    calls = []

    def launch(*args):
        # Intent is durable before the SSH screen can run.
        pending = queue_manager.load_state(path, manifest)
        assert pending["jobs"][0]["status"] == "dispatching"
        calls.append(args[0]["id"])
        return "EQ_study_j0001", 123

    monkeypatch.setattr(queue_manager, "launch_job", launch)
    monkeypatch.setattr(queue_manager, "resolve_conda_hook", lambda _: "true")
    monkeypatch.setattr(queue_manager, "free_gpus", lambda *_: [0])
    monkeypatch.setattr(queue_manager, "kill_screen", lambda *_: None)
    monkeypatch.setattr(queue_manager, "job_status_check", lambda *_: ("failed_oom", "OOM"))
    for _ in range(3):
        queue_manager.step(manifest, state, path, str(tmp_path))
        state = queue_manager.load_state(path, manifest)
    job = state["jobs"][0]
    assert calls == ["study_j0001"]
    assert job["status"] == "stuck" and job["attempts"] == 1
    assert job["history"][0]["status"] == "failed_oom"
    assert job["history"][0]["started"] and job["history"][0]["completed"]


def test_managed_unknown_dispatch_reconnects_without_launch(monkeypatch, tmp_path):
    monkeypatch.setattr(queue_manager, "resolve_conda_hook", lambda _: "true")
    monkeypatch.setattr(queue_manager, "free_gpus", lambda *_: [0])
    monkeypatch.setattr(queue_manager, "screen_exists", lambda name: name == "EQ_trial")
    job = dict(id="trial", phase="one", gpu=0, screen_name="EQ_trial", status="dispatching",
               managed=True, attempts=1)
    state = {"jobs": [job], "phases": [{"name": "one", "depends_on": []}]}
    manifest = {"managed": True, "phases": [{"name": "one"}]}
    queue_manager.step(manifest, state, str(tmp_path / "state.json"), str(tmp_path))
    assert job["status"] == "running" and job["attempts"] == 1


def test_managed_screen_error_flushes_stuck_and_history(monkeypatch, tmp_path):
    manifest = {
        "managed": True,
        "phases": [{"name": "main", "jobs": [{"id": "run_j0001", "cmd": "train", "expected_output": "out.json"}]}],
    }
    path = str(tmp_path / "state.json")
    state = queue_manager.load_state(path, manifest)
    queue_manager.assign_jobs_to_phases(manifest, state)
    monkeypatch.setattr(queue_manager, "resolve_conda_hook", lambda _: "true")
    monkeypatch.setattr(queue_manager, "free_gpus", lambda *_: [0])
    monkeypatch.setattr(queue_manager, "screen_exists", lambda name: name == "EQ_run_j0001")
    queue_manager.step(manifest, state, path, str(tmp_path))
    saved = queue_manager.load_state(path, manifest)["jobs"][0]
    assert saved["status"] == "stuck"
    assert saved["completed"] is not None
    assert saved["history"] and saved["history"][0]["status"] == "stuck"


def test_managed_invalid_job_id_and_build_manifest_forwards_managed():
    import pytest

    bad_manifest = {"managed": True, "phases": [{"name": "p1", "jobs": [{"id": "..", "cmd": "true"}]}]}
    with pytest.raises(ValueError, match="distinct run and attempt IDs"):
        queue_manager.assign_jobs_to_phases(bad_manifest, {"jobs": []})

    bm_path = MODULE_PATH.with_name("build_manifest.py")
    bm_spec = importlib.util.spec_from_file_location("build_manifest", bm_path)
    bm = importlib.util.module_from_spec(bm_spec)
    bm_spec.loader.exec_module(bm)
    out = bm.build({"managed": True, "phases": [{"name": "p1", "template": {"id": "run_j0001", "cmd": "true"}}]})
    assert out["managed"] is True
