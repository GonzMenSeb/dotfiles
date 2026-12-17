import fcntl
import json
import os
import shlex
import socket
import string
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
HEAVY_LOCK = Path(os.environ.get("XDG_RUNTIME_DIR") or "/tmp") / "ichor-heavy.lock"
MODIFIER_BITS = {"Shift": 0x02000000, "Ctrl": 0x04000000, "Alt": 0x08000000, "Meta": 0x10000000}
QMP_SOCKET = STATE / "qmp.sock"
TABLET_STEPS = 32768
EDGE_PUSH_GAP = 0.07
UNREACHABLE = "Connection timed out during banner exchange"
UNREACHABLE_ATTEMPTS = 3
NAMED_KEYS = {"Esc": 0x01000000, "Tab": 0x01000001, "Backtab": 0x01000002, "Return": 0x01000004, "Space": 0x20}
TYPED_KEYS = {" ": "spc", ".": "dot", "-": "minus", "/": "slash", "\n": "ret"}
TILDE = ("shift", "grave_accent")
LOCKER_COMM = "kscreenlocker_g"
SCREEN_SAVER = "busctl --user call org.freedesktop.ScreenSaver /ScreenSaver org.freedesktop.ScreenSaver"

_claims = {}


def _open_fd_to(path):
    for fd in os.listdir("/proc/self/fd"):
        try:
            if os.readlink(f"/proc/self/fd/{fd}") == path:
                return int(fd)
        except OSError:
            pass
    return None


def claim(lock=HEAVY_LOCK):
    lock = str(lock)
    if lock in _claims:
        return
    fd = _open_fd_to(lock)
    if fd is None:
        fd = os.open(lock, os.O_RDONLY | os.O_CREAT, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        raise RuntimeError(f"another run is using the VM ({lock}); go through tests/run --vm or flock {lock}") from None
    _claims[lock] = fd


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
    for attempt in range(UNREACHABLE_ATTEMPTS):
        result = subprocess.run([str(FEDORA_VM), *args], capture_output=True, text=True, env={**os.environ, **(env or {})})
        if UNREACHABLE not in result.stderr:
            break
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
    archive = subprocess.run(["tar", "-C", str(packages), "--exclude=ichor-local-*", "-cf", "-", "."], check=True, capture_output=True).stdout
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
    archive = subprocess.run([str(FEDORA_VM), "ssh", f"sudo mkdir -p {DNF_CACHE} && sudo tar -C {DNF_CACHE} --exclude=ichor-local-\\* -cf - ."],
                             check=True, capture_output=True).stdout
    subprocess.run(["tar", "-C", str(packages), "-xf", "-"], input=archive, check=True)


GREETER_OUTPUTS = "/var/lib/sddm/.config/kwinoutputconfig.json"


def reboot(login=True):
    ssh(f"sudo install -D -m 644 -o sddm -g sddm ~/.config/kwinoutputconfig.json {GREETER_OUTPUTS}", check=False)
    ssh("sudo systemctl reboot", check=False)
    if not wait_until(lambda: ssh("true", check=False).returncode != 0, 120):
        raise RuntimeError("the guest did not go down for the reboot")
    fedora_vm("unlock")
    if not login:
        greeter()
        return ""
    return session()


def greeter():
    fedora_vm("greeter")


def login():
    fedora_vm("login")


def screendump(path):
    fedora_vm("screenshot", str(path))
    return Path(path)


def shot(path):
    fedora_vm("shot", str(path))


def key(action, *qcodes):
    fedora_vm("key", action, *qcodes)


def chord(*qcodes):
    *held, last = qcodes
    if held:
        key("down", *held)
    key("tap", last)
    if held:
        key("up", *reversed(held))


def typed_code(char):
    if char in string.ascii_lowercase + string.digits:
        return char
    if char in TYPED_KEYS:
        return TYPED_KEYS[char]
    raise ValueError(f"cannot type {char!r}")


def type_text(text):
    codes = [None if char == "~" else typed_code(char) for char in text]
    pending = []
    for code in codes:
        if code is None:
            if pending:
                key("tap", *pending)
                pending = []
            chord(*TILDE)
        else:
            pending.append(code)
    if pending:
        key("tap", *pending)


def click(x, y):
    fedora_vm("pointer", str(x), str(y), "click")


def pointer(x, y, click=False, seconds=10):
    fedora_vm("pointer", str(x), str(y), *(["click"] if click else []))
    if not wait_until(lambda: cursor() == (x, y), seconds):
        raise RuntimeError(f"the pointer did not reach {(x, y)}; it is at {cursor()}")


def tablet_value(position, extent):
    return (position * TABLET_STEPS + extent - 1) // extent


def push_edge(edge, inside):
    found = outputs()
    width = max(o["x"] + o["width"] for o in found) - min(o["x"] for o in found)
    height = max(o["y"] + o["height"] for o in found) - min(o["y"] for o in found)

    def move(point):
        events = [{"type": "abs", "data": {"axis": axis, "value": tablet_value(position, extent)}}
                  for axis, position, extent in (("x", point[0], width), ("y", point[1], height))]
        return "".join(json.dumps({"execute": "input-send-event", "arguments": {"events": [event]}}) + "\n" for event in events)

    with socket.socket(socket.AF_UNIX) as qmp:
        qmp.connect(str(QMP_SOCKET))
        qmp.sendall(b'{"execute":"qmp_capabilities"}\n')
        for point in (edge, inside, edge, inside, edge):
            qmp.sendall(move(point).encode())
            time.sleep(EDGE_PUSH_GAP)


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


def is_locked():
    return in_session(f"{SCREEN_SAVER} GetActive") == "b true"


def lock():
    in_session(f"{SCREEN_SAVER} Lock")
    locked = lambda: is_locked() and ssh(f"pgrep -x {LOCKER_COMM}", check=False).returncode == 0
    if not wait_until(locked, 60):
        raise RuntimeError("the session did not lock")
    time.sleep(2)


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


def kwin_eval(expression, seconds=10):
    marker = f"ICHOR-{time.time_ns()} "
    kwin_script(f'console.warn("{marker}" + JSON.stringify({expression}));', "ichor-eval")
    line = ""

    def printed():
        nonlocal line
        line = in_session(f"journalctl --user -b -o cat --since=-2min | grep -F '{marker}' | tail -n 1")
        return bool(line)

    if not wait_until(printed, seconds):
        raise RuntimeError(f"KWin printed nothing for {expression}")
    return line.split(marker, 1)[1]


def plasma_eval(js):
    reply = in_session(f"busctl --user -j call org.kde.plasmashell /PlasmaShell org.kde.PlasmaShell evaluateScript s {shlex.quote(js)}",
                       check=True)
    return json.loads(reply)["data"][0]


def cursor():
    position = json.loads(kwin_eval("({x: workspace.cursorPos.x, y: workspace.cursorPos.y})"))
    return position["x"], position["y"]


def kscreen(arguments):
    return in_session(f"WAYLAND_DISPLAY=${{WAYLAND_DISPLAY:-wayland-0}} QT_QPA_PLATFORM=wayland kscreen-doctor {arguments}", check=True)


def outputs():
    found = json.loads(kscreen("-j"))["outputs"]
    return [{"name": o["name"], "x": o["pos"]["x"], "y": o["pos"]["y"], "width": round(o["size"]["width"] / o["scale"]),
             "height": round(o["size"]["height"] / o["scale"]), "primary": o["priority"] == 1}
            for o in found if o["connected"] and o["enabled"]]


def make_primary(name):
    kscreen(f"output.{name}.primary")


KGLOBALACCEL = "busctl --user -j call org.kde.kglobalaccel /component/kwin org.kde.kglobalaccel.Component"


def invoke_shortcut(name):
    in_session(f"{KGLOBALACCEL} invokeShortcut s {shlex.quote(name)}", check=True)


def combined_key(keys):
    *modifiers, name = keys.split("+")
    if name in NAMED_KEYS:
        code = NAMED_KEYS[name]
    elif len(name) == 1:
        code = ord(name.upper())
    else:
        raise ValueError(f"unknown key {name} in {keys}")
    return code | sum(MODIFIER_BITS[modifier] for modifier in modifiers)


def owner_of(keys):
    infos = json.loads(in_session(f"{KGLOBALACCEL} allShortcutInfos s default", check=True))["data"][0]
    code = combined_key(keys)
    return next((info[0] for info in infos if code in info[6]), "")
