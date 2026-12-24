"""One GPU job and one CPU job at a time in a run (Part 3). An 8 GB GPU cannot hold Wan and Indic Parler together,
so a second GPU job waits for the first instead of failing with out-of-memory.

    from jobs import slot
    with slot(run, "gpu", "wan A01"):
        ...

The lock is a file in the run folder (.gpu.lock / .cpu.lock) naming the process and job. A lock left by a process
that has ended (a crash, a closed window) is cleared by the next job.
"""
import json, os, time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

KINDS = ("gpu", "cpu")


def alive(pid):
    if os.name == "nt":
        import ctypes
        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        code = ctypes.c_ulong()
        k.GetExitCodeProcess(h, ctypes.byref(code))
        k.CloseHandle(h)
        return code.value == 259  # STILL_ACTIVE
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def holder(lock):
    try:
        return json.loads(lock.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


@contextmanager
def slot(run, kind, job, timeout=6 * 3600, poll=2.0):
    if kind not in KINDS:
        raise ValueError(f"slot kind must be one of {KINDS}, not {kind!r}")
    lock = Path(run) / f".{kind}.lock"
    me = json.dumps({"pid": os.getpid(), "job": job, "at": datetime.now().astimezone().isoformat(timespec="seconds")})
    end = time.monotonic() + timeout
    while True:
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except FileExistsError:
            h = holder(lock)
            if h is not None and not alive(h.get("pid", -1)):
                lock.unlink(missing_ok=True)  # left by a process that has ended
                continue
            if time.monotonic() >= end:
                raise TimeoutError(f"{kind} is busy with '{(h or {}).get('job', '?')}' (lock {lock})")
            time.sleep(poll)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(me)
    try:
        yield
    finally:
        lock.unlink(missing_ok=True)
