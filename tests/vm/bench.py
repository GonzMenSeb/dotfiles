import atexit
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
    if _first is None:
        vm.reset()
        atexit.register(_release)
        vm.boot()
        vm.session()
        vm.push(vm.REPO, "dotfiles")
        vm.push_cache()
        _first = run_install()
    return _first


def _release():
    try:
        vm.pull_cache()
    finally:
        vm.halt()
