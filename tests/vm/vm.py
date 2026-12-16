import json
import os
import socket
import subprocess
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PC_SETUP = Path(os.environ.get("PC_SETUP", REPO.parent / "pc-setup"))
FEDORA_VM = PC_SETUP / "vm" / "fedora-vm"
STATE = PC_SETUP / "vm" / "state"
HOST_CACHE = Path(os.environ.get("ICHOR_HOST_CACHE",
                                 Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "ichor-vm"))
GUEST_CACHE = ".cache/ichor"
CACHED = ("downloads", "rpms")
DNF_CACHE = "/var/cache/libdnf5"
QMP_SOCKET = STATE / "qmp.sock"
SCREEN = tuple(int(n) for n in os.environ.get("RESOLUTION", "1920x1080").split("x"))
TABLET_RANGE = 0x7FFF


def guard_paused(guard_log=STATE / "guard.log"):
    lines = guard_log.read_text().splitlines() if guard_log.exists() else []
    return bool(lines) and "paused at" in lines[-1]


def wait_until(predicate, seconds, guard_log=STATE / "guard.log", poll=1.0):
    left = seconds
    while left > 0:
        started = time.monotonic()
        if guard_paused(guard_log):
            time.sleep(poll)
            continue
        if predicate():
            return True
        time.sleep(poll)
        left -= time.monotonic() - started
    return False


def fedora_vm(*args, check=True, env=None):
    result = subprocess.run([str(FEDORA_VM), *args], capture_output=True, text=True, env={**os.environ, **(env or {})})
    if check and result.returncode != 0:
        raise RuntimeError(f"fedora-vm {' '.join(args)} exited {result.returncode}: {result.stderr.strip()}")
    return result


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
    if not wait_until(running, 60):
        raise RuntimeError(f"fedora-vm run did not start; see {STATE / 'run.log'}")
    fedora_vm("unlock")


def session():
    return fedora_vm("session").stdout.strip()


def push(path, dest=None):
    fedora_vm("push", str(path), *([dest] if dest else []))


def push_cache():
    for part in CACHED:
        (HOST_CACHE / part).mkdir(parents=True, exist_ok=True)
        push(HOST_CACHE / part, f"{GUEST_CACHE}/{part}")
    packages = HOST_CACHE / "dnf"
    packages.mkdir(parents=True, exist_ok=True)
    archive = subprocess.run(["tar", "-C", str(packages), "-cf", "-", "."], check=True, capture_output=True).stdout
    subprocess.run([str(FEDORA_VM), "ssh", f"sudo mkdir -p {DNF_CACHE} && sudo tar -C {DNF_CACHE} -xf -"], input=archive, check=True)


def pull_cache():
    for part in CACHED:
        target = HOST_CACHE / part
        target.mkdir(parents=True, exist_ok=True)
        archive = subprocess.run([str(FEDORA_VM), "ssh", f"mkdir -p ~/{GUEST_CACHE}/{part} && tar -C ~/{GUEST_CACHE}/{part} -cf - ."],
                                 check=True, capture_output=True).stdout
        subprocess.run(["tar", "-C", str(target), "-xf", "-"], input=archive, check=True)
    packages = HOST_CACHE / "dnf"
    packages.mkdir(parents=True, exist_ok=True)
    archive = subprocess.run([str(FEDORA_VM), "ssh", f"sudo mkdir -p {DNF_CACHE} && sudo tar -C {DNF_CACHE} -cf - ."],
                             check=True, capture_output=True).stdout
    subprocess.run(["tar", "-C", str(packages), "-xf", "-"], input=archive, check=True)


def reboot():
    ssh("sudo systemctl reboot", check=False)
    if not wait_until(lambda: ssh("true", check=False).returncode != 0, 120):
        raise RuntimeError("the guest did not go down for the reboot")
    fedora_vm("unlock")
    return session()


def shot(path):
    fedora_vm("shot", str(path))


def move_pointer(x, y):
    events = [{"type": "abs", "data": {"axis": axis, "value": position * TABLET_RANGE // (extent - 1)}}
              for axis, position, extent in (("x", x, SCREEN[0]), ("y", y, SCREEN[1]))]
    with socket.socket(socket.AF_UNIX) as qmp:
        qmp.connect(str(QMP_SOCKET))
        channel = qmp.makefile("rw")
        channel.readline()
        for request in ({"execute": "qmp_capabilities"}, {"execute": "input-send-event", "arguments": {"events": events}}):
            channel.write(json.dumps(request) + "\n")
            channel.flush()
            reply = json.loads(channel.readline())
            while "return" not in reply and "error" not in reply:
                reply = json.loads(channel.readline())
            if "error" in reply:
                raise RuntimeError(f"qmp {request['execute']}: {reply['error']}")


def halt():
    if not running():
        return
    fedora_vm("stop", check=False)
    if not wait_until(lambda: not running(), 120):
        fedora_vm("kill", check=False)
        wait_until(lambda: not running(), 30)


SESSION_ENV = "set -a; . <(systemctl --user show-environment); set +a;"


def in_session(command, check=False):
    return ssh(f"{SESSION_ENV} {command}", check=check).stdout.strip()


def kwin_script(source, name):
    path = f"/tmp/{name}.js"
    ssh(f"cat > {path} <<'JS'\n{source}\nJS")
    loaded = in_session(f"busctl --user call org.kde.KWin /Scripting org.kde.kwin.Scripting loadScript ss {path} {name}")
    in_session(f"busctl --user call org.kde.KWin /Scripting/Script{loaded.split()[-1]} org.kde.kwin.Script run")
    time.sleep(1)
    in_session(f"busctl --user call org.kde.KWin /Scripting org.kde.kwin.Scripting unloadScript s {name}")


def window_info(caption):
    matches = in_session(f"busctl --user -j call org.kde.KWin /WindowsRunner org.kde.krunner1 Match s {caption}")
    found = [m for m in json.loads(matches or '{"data": [[]]}')["data"][0] if m[1] == caption]
    if not found:
        return None
    uuid = found[0][0].split("_", 1)[1]
    info = json.loads(in_session(f"busctl --user -j call org.kde.KWin /KWin org.kde.KWin getWindowInfo s '{uuid}'"))["data"][0]
    return {key: value["data"] for key, value in info.items()}
