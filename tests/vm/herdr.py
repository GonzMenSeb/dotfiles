import json
import shlex

from tests.vm import vm

APP = "~/.local/bin/herdr-app"
OVERLAY_ATTEMPTS = 6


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
