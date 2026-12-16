import contextlib
import os
import subprocess
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
FEDORA45 = "ID=fedora\nVERSION_ID=45\nVARIANT_ID=kde\n"
TESTED_KWIN = "6.8.4-2.fc45"


def run_install(*args, os_release=FEDORA45, kwin=TESTED_KWIN, steps=None, runtime_dir=None, as_uid0=False, env=None):
    work = Path(tempfile.mkdtemp(prefix="ichor-test-"))
    (work / "os-release").write_text(os_release)
    steps_dir = work / "steps"
    for relative, body in (steps or {}).items():
        step = steps_dir / relative
        step.parent.mkdir(parents=True, exist_ok=True)
        step.write_text(body + "\n")
    runtime = Path(runtime_dir) if runtime_dir else work / "runtime"
    runtime.mkdir(exist_ok=True)
    caller = {k: v for k, v in os.environ.items() if k not in ("WAYLAND_DISPLAY", "DBUS_SESSION_BUS_ADDRESS")}
    full_env = {
        **caller,
        "ICHOR_OS_RELEASE": str(work / "os-release"),
        "ICHOR_KWIN_VERSION": kwin,
        "ICHOR_STEPS": str(steps_dir),
        "XDG_RUNTIME_DIR": str(runtime),
        **(env or {}),
    }
    full_env = {k: v for k, v in full_env.items() if v != ""}
    command = [str(REPO / "install"), *args]
    if as_uid0:
        command = ["unshare", "-r", *command]
    return subprocess.run(command, env=full_env, capture_output=True, text=True, timeout=120)


@contextlib.contextmanager
def held_lock(runtime_dir):
    lock = Path(runtime_dir) / "ichor-install.lock"
    holder = subprocess.Popen(["flock", "-x", str(lock), "sleep", "30"])
    while subprocess.run(["flock", "-n", str(lock), "true"]).returncode == 0:
        time.sleep(0.05)
    try:
        yield
    finally:
        holder.kill()
        holder.wait()
