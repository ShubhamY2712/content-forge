"""Part 3 (v1.2.0) step 1: run states for Part 3, the stylised split, one GPU job and one CPU job at a time,
and HyperFrames telemetry kept off."""
import json, subprocess, sys

import pytest

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))
import validate  # noqa: E402
try:
    import hf, jobs  # noqa: E402
except ImportError:  # before step 1 is built
    hf = jobs = None
from test_part2 import do_part2, rj, run  # noqa: E402,F401  (fixture)


def wj(p, d):
    Path(p).write_text(json.dumps(d), encoding="utf-8")


# ---- run states ------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("status", ["awaiting_approval_3", "approved_3"])
def test_part3_states_are_valid(run, status):
    st = rj(run / "state.json")
    st.update(part=3, status=status)
    assert validate.schema_errors(st, "state") == []


def test_part2_checks_still_run_once_part3_has_started(run, capsys):
    do_part2(run)
    st = rj(run / "state.json")
    st.update(part=3, status="awaiting_approval_3", step="final-review")
    wj(run / "state.json", st)
    validate.main(run)
    out = capsys.readouterr().out
    assert "OK      sources-review" in out and "resume from: treat-assets" in out  # Part 2 passes, Part 3 goes on


def test_split_may_hold_stylised_seconds(run):
    do_part2(run)
    p = rj(run / "plan.json")
    p["split"] = {"stock": 4.0, "stylised": 2.0, "brand kit": 6.0, "made in edit": 8.0, "AI": 0.0}
    assert [e for e in validate.schema_errors(p, "plan") if "split" in e] == []


# ---- jobs: one GPU job and one CPU job at once -----------------------------------------------------------------------

def test_second_gpu_job_waits(tmp_path):
    with jobs.slot(tmp_path, "gpu", "wan A01"):
        with pytest.raises(TimeoutError, match="wan A01"):
            with jobs.slot(tmp_path, "gpu", "voice", timeout=0.3, poll=0.1):
                pass
    with jobs.slot(tmp_path, "gpu", "voice", timeout=0.3, poll=0.1):  # free again after the first job
        pass
    assert not (tmp_path / ".gpu.lock").exists()


def test_gpu_and_cpu_slots_are_separate(tmp_path):
    with jobs.slot(tmp_path, "gpu", "wan A01"):
        with jobs.slot(tmp_path, "cpu", "render", timeout=0.3, poll=0.1):
            assert (tmp_path / ".gpu.lock").exists() and (tmp_path / ".cpu.lock").exists()


def test_lock_left_by_a_dead_process_is_cleared(tmp_path):
    p = subprocess.Popen([sys.executable, "-c", "pass"])
    p.wait()
    wj(tmp_path / ".gpu.lock", {"pid": p.pid, "job": "crashed", "at": "2026-12-21T09:00:00+05:30"})
    with jobs.slot(tmp_path, "gpu", "voice", timeout=0.3, poll=0.1):
        assert rj(tmp_path / ".gpu.lock")["job"] == "voice"


def test_lock_is_released_when_the_job_fails(tmp_path):
    with pytest.raises(RuntimeError):
        with jobs.slot(tmp_path, "gpu", "wan A01"):
            raise RuntimeError("out of memory")
    assert not (tmp_path / ".gpu.lock").exists()


def test_unknown_slot_kind_is_refused(tmp_path):
    with pytest.raises(ValueError):
        with jobs.slot(tmp_path, "disk", "x"):
            pass


# ---- HyperFrames: telemetry off ---------------------------------------------------------------------------------------

def test_every_hyperframes_call_has_telemetry_off(monkeypatch, tmp_path):
    seen = {}

    def fake(cmd, **kw):
        seen.update(cmd=cmd, env=kw["env"])
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setenv("FORGE_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DO_NOT_TRACK", "0")  # a user setting that would turn it back on
    monkeypatch.setattr(hf.subprocess, "run", fake)
    hf.run(["render", "--fps", "30"], cwd=tmp_path)
    assert seen["env"]["HYPERFRAMES_NO_TELEMETRY"] == "1" and seen["env"]["DO_NOT_TRACK"] == "1"
    assert Path(seen["cmd"][0]).parent == tmp_path / "node" / "node_modules" / ".bin"
    assert seen["cmd"][1:] == ["render", "--fps", "30"]


@pytest.mark.parametrize("enabled,ok", [(False, True), (True, False)])
def test_setup_check_reads_the_saved_telemetry_setting(monkeypatch, enabled, ok):
    """The saved setting matters for an agent that calls the CLI itself, so it is read without our env override."""
    seen = {}

    def fake(cmd, **kw):
        seen["env"] = kw["env"]
        return subprocess.CompletedProcess(cmd, 0, json.dumps({"enabled": enabled, "source": "config"}), "")

    monkeypatch.setattr(hf.subprocess, "run", fake)
    assert hf.telemetry_saved_off() is ok
    assert "HYPERFRAMES_NO_TELEMETRY" not in seen["env"] and "DO_NOT_TRACK" not in seen["env"]


def test_telemetry_status_that_cannot_be_read_counts_as_on(monkeypatch):
    monkeypatch.setattr(hf.subprocess, "run", lambda cmd, **kw: subprocess.CompletedProcess(cmd, 1, "", "not found"))
    assert hf.telemetry_saved_off() is False


def test_setup_check_main_can_reach_the_hyperframes_helper():
    """main() has its own local `hf` (the Hugging Face folder); the helper module must not share that name."""
    import setup_check
    assert setup_check.hfcli is hf and "hfcli" not in setup_check.main.__code__.co_varnames
