import atexit
import os
import re

from tests.vm import vm

INSTALL = "~/dotfiles/install"
_first = None


def run_install(extra_env=""):
    return vm.ssh(f"{extra_env} {INSTALL} 2>&1; echo EXIT=$?", check=False).stdout


def exit_code(output):
    return int(re.search(r"EXIT=(\d+)\s*$", output).group(1))


def first_install():
    global _first
    if _first is None and os.environ.get("ICHOR_VM_REUSE") and vm.running():
        atexit.register(vm.pull_cache)
        vm.push(vm.REPO, "dotfiles")
        vm.push_cache()
        _first = run_install()
    if _first is None:
        vm.reset()
        atexit.register(_release)
        vm.boot()
        vm.session()
        vm.push(vm.REPO, "dotfiles")
        vm.push_cache()
        seed_user_state()
        _first = run_install()
    return _first


USER_FONTCONFIG = '<?xml version="1.0"?>\n<fontconfig><!-- rules the user keeps --></fontconfig>\n'
USER_ACCENT = "0,170,255"


def seed_user_state():
    vm.ssh("rpm -q python3-pyqt6 >/dev/null || sudo dnf install -y -q python3-pyqt6")
    vm.ssh(f"mkdir -p ~/.config/fontconfig && printf '%s' '{USER_FONTCONFIG}' > ~/.config/fontconfig/fonts.conf")
    vm.ssh(f"kwriteconfig6 --file kdeglobals --group General --key AccentColor {USER_ACCENT}")
    vm.in_session("(nohup python3 ~/dotfiles/tests/vm/probe.py >/tmp/probe.log 2>&1 &)")


def _release():
    try:
        vm.pull_cache()
    finally:
        vm.halt()
