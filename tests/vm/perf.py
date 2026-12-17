import csv
import io
import math
import shlex
import time

from tests.vm import vm

DROPIN = "~/.config/systemd/user/plasma-kwin_wayland.service.d/ichor-perf.conf"
DROPIN_BODY = "[Service]\nEnvironment=KWIN_LOG_PERFORMANCE_DATA=1\n"
CSV_GLOB = "kwin perf statistics *.csv"
STEP_SECONDS = 3
IDLE_SECONDS = 30


def frame_times(csv_text, since_ns):
    times = []
    for row in csv.DictReader(io.StringIO(csv_text)):
        try:
            start, end = int(row["render start"]), int(row["render end"])
        except (KeyError, TypeError, ValueError):
            continue
        if start >= since_ns and end > start:
            times.append((end - start) / 1e6)
    return times


def p95(values):
    if not values:
        raise ValueError("no values")
    ordered = sorted(values)
    return ordered[math.ceil(0.95 * len(ordered)) - 1]


def cpu_ticks(stat):
    fields = stat.rsplit(")", 1)[1].split()
    return int(fields[11]) + int(fields[12])


def cpu_share(stat_before, stat_after, ticks, seconds):
    return (cpu_ticks(stat_after) - cpu_ticks(stat_before)) / ticks / seconds


def install_dropin():
    vm.ssh(f"mkdir -p \"$(dirname {DROPIN})\" && printf '%s' {shlex.quote(DROPIN_BODY)} > {DROPIN}")


def workload():
    vm.chord("alt", "f1")
    time.sleep(STEP_SECONDS)
    vm.key("tap", "esc")
    vm.chord("meta_l", "w")
    time.sleep(STEP_SECONDS)
    vm.key("tap", "esc")
    vm.key("down", "alt")
    vm.key("tap", "tab")
    time.sleep(STEP_SECONDS)
    vm.key("up", "alt")
    time.sleep(1)


def frames_p95_ms():
    first = vm.outputs()[0]
    vm.pointer(first["x"] + first["width"] // 2, first["y"] + first["height"] // 2)
    since = int(vm.in_session("python3 -c 'import time; print(time.monotonic_ns())'"))
    workload()
    vm.ssh("systemctl --user stop plasma-kwin_wayland.service", check=False)
    files = vm.ssh(f"find ~ -maxdepth 1 -name {shlex.quote(CSV_GLOB)}").stdout.splitlines()
    if not files:
        raise RuntimeError(f"KWin wrote no '{CSV_GLOB}' in the home directory: is {DROPIN} in place before the login?")
    times = [t for path in files for t in frame_times(vm.ssh(f"cat {shlex.quote(path)}").stdout, since)]
    return p95(times)


def shell_idle():
    script = (f"pid=$(pgrep -x plasmashell | head -n 1); cat /proc/$pid/stat; sleep {IDLE_SECONDS}; cat /proc/$pid/stat; "
              "getconf CLK_TCK; awk '/^VmRSS:/ { print $2 }' /proc/$pid/status")
    before, after, ticks, rss = vm.ssh(script).stdout.splitlines()
    return cpu_share(before, after, int(ticks), IDLE_SECONDS), int(rss)


def login_seconds():
    script = ("uid=$(id -u); "
              "systemctl --user show plasma-plasmashell.service -p ActiveEnterTimestampMonotonic --value; "
              "systemctl show \"user@$uid.service\" -p ExecMainStartTimestampMonotonic --value")
    shell_up, session_up = (int(line) for line in vm.ssh(script).stdout.split())
    return (shell_up - session_up) / 1e6


def measure():
    cpu, rss = shell_idle()
    login = login_seconds()
    frames = frames_p95_ms()
    vm.reboot()
    return {"frames_p95_ms": frames, "shell_cpu": cpu, "shell_rss_kb": rss, "login_s": login}
