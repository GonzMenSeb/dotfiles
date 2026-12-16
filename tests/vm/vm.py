import os
import subprocess
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PC_SETUP = Path(os.environ.get("PC_SETUP", REPO.parent / "pc-setup"))
FEDORA_VM = PC_SETUP / "vm" / "fedora-vm"
STATE = PC_SETUP / "vm" / "state"
HOST_CACHE = Path(os.environ.get("ICHOR_HOST_CACHE",
                                 Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "ichor-vm"))
GUEST_DOWNLOADS = ".cache/ichor/downloads"


def fedora_vm(*args, check=True, env=None):
    return subprocess.run([str(FEDORA_VM), *args], check=check, capture_output=True, text=True,
                          env={**os.environ, **(env or {})})


def ssh(command, check=True):
    return fedora_vm("ssh", command, check=check)


def running():
    return "VM: running" in fedora_vm("status").stdout


def reset():
    if running():
        halt()
    fedora_vm("reset")


def boot(outputs=1):
    log = open(STATE / "run.log", "w")
    subprocess.Popen([str(FEDORA_VM), "run"], env={**os.environ, "OUTPUTS": str(outputs)},
                     stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    while not running():
        time.sleep(0.5)
    fedora_vm("unlock")


def session():
    return fedora_vm("session").stdout.strip()


def push(path, dest=None):
    fedora_vm("push", str(path), *([dest] if dest else []))


def push_cache():
    (HOST_CACHE / "downloads").mkdir(parents=True, exist_ok=True)
    push(HOST_CACHE / "downloads", GUEST_DOWNLOADS)


def pull_cache():
    target = HOST_CACHE / "downloads"
    target.mkdir(parents=True, exist_ok=True)
    archive = subprocess.run([str(FEDORA_VM), "ssh", f"tar -C ~/{GUEST_DOWNLOADS} -cf - ."],
                             check=True, capture_output=True).stdout
    subprocess.run(["tar", "-C", str(target), "-xf", "-"], input=archive, check=True)


def reboot():
    ssh("sudo systemctl reboot", check=False)
    while ssh("true", check=False).returncode == 0:
        time.sleep(1)
    fedora_vm("unlock")
    return session()


def shot(path):
    fedora_vm("shot", str(path))


def halt():
    fedora_vm("stop", check=False)
    while running():
        time.sleep(1)
