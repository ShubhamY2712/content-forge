"""The one way Content Forge runs the HyperFrames CLI (installed in <FORGE_DATA_DIR>/node): every call has telemetry
off (HYPERFRAMES_NO_TELEMETRY=1, DO_NOT_TRACK=1), whatever the user's own environment says.

    import hf
    hf.run(["render", "--fps", "30"], cwd=run / "compose")
    hf.telemetry_saved_off()   # the saved setting, for agents that call the CLI themselves (setup check)
"""
import json, os, shutil, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OFF = {"HYPERFRAMES_NO_TELEMETRY": "1", "DO_NOT_TRACK": "1"}


def data_dir():
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env", encoding="utf-8-sig")
    return Path(os.environ.get("FORGE_DATA_DIR") or ROOT / "data")


def cli():
    return str(data_dir() / "node" / "node_modules" / ".bin" / ("hyperframes.cmd" if os.name == "nt" else "hyperframes"))


def base_env():
    d = data_dir()
    return {**os.environ, "HYPERFRAMES_CACHE_DIR": str(d / "cache" / "hyperframes"), "HYPERFRAMES_NO_UPDATE_CHECK": "1"}


def run(args, cwd=None, timeout=1800):
    return subprocess.run([cli(), *args], cwd=cwd, env={**base_env(), **OFF}, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout)


def clear(folder, tries=20):
    """Delete a project folder. On Windows a HyperFrames helper can hold it for a few seconds after a command ends: wait up to 10 s."""
    for n in range(tries):
        try:
            return shutil.rmtree(folder)
        except PermissionError as e:
            if n == tries - 1:
                sys.exit(f"ERROR  {folder} is held by another program (a HyperFrames preview or snapshot, an open player or Explorer window): close it and run this again ({e})")
            time.sleep(0.5)


def telemetry_saved_off():
    """True only when the CLI's saved setting is off (`hyperframes telemetry disable`), read without our override."""
    env = {k: v for k, v in base_env().items() if k not in OFF}
    try:
        p = subprocess.run([cli(), "telemetry", "status", "--json"], env=env, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=60)
        return p.returncode == 0 and json.loads(p.stdout).get("enabled") is False
    except (OSError, subprocess.TimeoutExpired, ValueError, AttributeError):
        return False
