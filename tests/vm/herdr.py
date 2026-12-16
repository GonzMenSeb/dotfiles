import json
import shlex
import subprocess
import tempfile
import time
from pathlib import Path

from tests.vm import vm
from tests.vm.pictures import Picture, channels, close_to

APP = "~/.local/bin/herdr-app"
HOME = "~/.config/herdr-app"
OVERLAY_ATTEMPTS = 6
SETTLE = 1.5
WORK = "/tmp/ichor-herdr"
AGENTS = (("proxy-pool", "blocked"), ("judicabot", "working"), ("dotfiles", "done"), ("infrastructure", "idle"))
REPORT = r'printf "\033]7501;state=%s:app=claude-code\033\\"'


def run(*args):
    return vm.ssh(f"{vm.SESSION_ENV} {APP} {shlex.join(args)}", check=False)


def cli(*args):
    return run(*args).stdout.strip()


def status():
    try:
        report = json.loads(cli("status"))
    except ValueError:
        return None
    return report if isinstance(report, dict) else None


def drawn(report):
    return bool(report and report.get("layout"))


def pid():
    return vm.in_session("pgrep -u $(id -u) -x herdr-app | head -n 1")


def launch():
    vm.ssh(f"test -e {HOME}/seen.json || echo '[\"frame-welcome\"]' > {HOME}/seen.json")
    vm.in_session(f"(nohup {APP} >/tmp/herdr-app.log 2>&1 </dev/null &)")
    if not vm.wait_until(lambda: drawn(status()), 90):
        raise RuntimeError(f"herdr-app drew no frame in 90 s: {vm.in_session('tail -n 20 /tmp/herdr-app.log')}")
    for _ in range(OVERLAY_ATTEMPTS):
        if not (status() or {}).get("overlays"):
            return
        cli("do", "overlay.close")
    raise RuntimeError(f"an overlay stayed open: {status()}")


def quit_app():
    cli("do", "window.close")
    if not vm.wait_until(lambda: not pid(), 20):
        vm.in_session("pkill -u $(id -u) -x herdr-app")
        vm.wait_until(lambda: not pid(), 20)


def mod_names(members):
    parts = (member.split("/") for member in members)
    return sorted({part[2] for part in parts if len(part) > 2 and part[1] == "mods" and part[2].startswith("ichor-")})


def agent_script(state):
    steps = [REPORT % "working", "sleep 1"] if state == "done" else []
    return "; ".join([*steps, REPORT % state, "sleep 3600"])


def seed_agents():
    for name, state in AGENTS:
        vm.ssh(f"mkdir -p {WORK}/{name}")
        cli("do", "space.new", json.dumps({"name": name, "folder": f"{WORK}/{name}", "focus": False, "argv": ["sh", "-c", agent_script(state)]}))
    reported = lambda: [t["status"] for s in spaces() for tab in s["tabs"] for t in tab["terminals"]] == [state for _, state in AGENTS]
    if not vm.wait_until(reported, 60):
        raise RuntimeError(f"the agents did not report their states: {cli('ls')}")


def spaces():
    return json.loads(cli("ls"))["spaces"]


def select_space(name):
    cli("do", "space.select", json.dumps({"id": next(s["id"] for s in spaces() if s["name"] == name)}))
    time.sleep(SETTLE)


def shot(name="herdr"):
    path = f"/tmp/ichor-{name}.png"
    vm.ssh(f"rm -f {path}")
    run("shot", path)
    data = subprocess.run([str(vm.FEDORA_VM), "ssh", f"cat {path}"], check=True, capture_output=True).stdout
    local = Path(tempfile.mkdtemp()) / f"{name}.png"
    local.write_bytes(data)
    return Picture(local)


def runs(picture, x, y, dx, dy, count, tolerance=2):
    found = []
    for step in range(count):
        colour = picture.pixel(x + step * dx, y + step * dy)
        if found and close_to(found[-1][0], colour, tolerance):
            found[-1] = (found[-1][0], found[-1][1] + 1)
        else:
            found.append((colour, 1))
    return found


def blend(top, alpha, under):
    return "#" + "".join(f"{int(below + (above - below) * alpha + 0.5):02x}" for above, below in zip(channels(top), channels(under)))


def box_of_ink(picture, region, background, tolerance):
    left, top, right, bottom = region
    points = [(x, y) for y in range(top, bottom) for x in range(left, right) if not close_to(picture.pixel(x, y), background, tolerance)]
    if not points:
        return None
    xs, ys = [x for x, _ in points], [y for _, y in points]
    return min(xs), min(ys), max(xs) + 1, max(ys) + 1
