import atexit
import json
import os
import re
import shlex

from tests.vm import perf, vm

INSTALL = "~/dotfiles/install"
OUTPUTS = 2
LOCK_WAIT = 300
_first = None
_outputs = None
_halt_at_exit = False
_hooked = False
BASELINE = None


def wait_for_session_unit(seconds=300):
    vm.wait_until(lambda: vm.in_session("systemctl --user is-active ichor-session.service") != "activating", seconds)


def run_install(extra_env=""):
    wait_for_session_unit()
    return vm.ssh(f"ICHOR_LOCK_WAIT={LOCK_WAIT} {extra_env} {INSTALL} 2>&1; echo EXIT=$?", check=False).stdout


def exit_code(output):
    return int(re.search(r"EXIT=(\d+)\s*$", output).group(1))


def first_install(outputs=OUTPUTS):
    global _first
    if _first is not None and _outputs < outputs:
        _release()
        _first = None
    if _first is None:
        _first = _boot_and_install(outputs)
    return _first


def _boot_and_install(outputs):
    global _outputs, _halt_at_exit, _hooked
    vm.claim()
    running = os.environ.get("ICHOR_VM_REUSE") and vm.running() and len(vm.outputs())
    if not _hooked:
        atexit.register(_release)
        _hooked = True
    if running and running >= outputs:
        _outputs = running
        vm.push(vm.REPO, "dotfiles")
        vm.push_cache()
        return run_install()
    _outputs, _halt_at_exit = outputs, True
    vm.reset()
    vm.boot(outputs)
    vm.session()
    _update_and_baseline()
    vm.push(vm.REPO, "dotfiles")
    vm.push_cache()
    seed_user_state()
    return run_install()


def baseline():
    return BASELINE


def _update_and_baseline():
    global BASELINE
    update = os.environ.get("ICHOR_VM_UPDATE")
    record = os.environ.get("ICHOR_VM_BASELINE")
    if update:
        testing = " --enablerepo=updates-testing" if update == "testing" else ""
        vm.ssh(f"sudo dnf5 upgrade -y --refresh{testing}")
    if record:
        perf.install_dropin()
    if update or record:
        vm.reboot()
    if record:
        BASELINE = perf.measure()


NOON = ('sudo timedatectl set-ntp false && sudo timedatectl set-time '
        '"$(date -d "$([ $(date +%H) -ge 12 ] && echo tomorrow || echo today)" +%F) 12:00:00"')
USER_FONTCONFIG = '<?xml version="1.0"?>\n<fontconfig><!-- rules the user keeps --></fontconfig>\n'
USER_ACCENT = "0,170,255"
HERDR_SETTINGS = {"zoom": 1, "sounds": {"enabled": False}}
HERDR_PROGRAMS = {"programs": {"mytool": {"name": "My Tool"}}}
HERDR_SHARED = {"frame.welcomed": "skipped"}


def seed_user_state():
    vm.ssh(NOON)
    vm.ssh("rpm -q python3-pyqt6 >/dev/null || sudo dnf install -y -q python3-pyqt6")
    vm.ssh("rpm -q python3-pyte >/dev/null || sudo dnf install -y -q python3-pyte")
    vm.ssh("rpm -q python3-msgpack >/dev/null || sudo dnf install -y -q python3-msgpack")
    vm.ssh(f"mkdir -p ~/.config/fontconfig && printf '%s' '{USER_FONTCONFIG}' > ~/.config/fontconfig/fonts.conf")
    vm.ssh(f"kwriteconfig6 --file kdeglobals --group General --key AccentColor {USER_ACCENT}")
    vm.ssh(f"mkdir -p ~/.config/herdr-app && printf '%s' {shlex.quote(json.dumps(HERDR_SETTINGS))} > ~/.config/herdr-app/settings.json"
           f" && printf '%s' {shlex.quote(json.dumps(HERDR_PROGRAMS))} > ~/.config/herdr-app/programs.json"
           f" && printf '%s' {shlex.quote(json.dumps(HERDR_SHARED))} > ~/.config/herdr-app/shared.json")
    vm.in_session("(nohup python3 ~/dotfiles/tests/vm/probe.py >/tmp/probe.log 2>&1 &)")


def _release():
    if vm.running():
        try:
            vm.pull_cache()
        finally:
            if _halt_at_exit:
                vm.halt()
