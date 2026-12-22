import os
import re
import sys
import time
import signal
import traceback
import datetime as dt
import subprocess
from pathlib import Path

# ================== CONFIG ==================
TARGET = "8.8.8.8"
INTERVAL_SECONDS = 5
OK_LOG_LIMIT_AFTER_FAIL = 5
PING_TIMEOUT_MS = 1200
# ============================================

def app_dir() -> Path:
    # Działa poprawnie zarówno z .py jak i .exe (PyInstaller)
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent

BASE_DIR = app_dir()
LOG_DIR = BASE_DIR / "logs"
HEARTBEAT_FILE = BASE_DIR / "monitor.heartbeat"
CRASH_FILE = BASE_DIR / "monitor_crash.log"

LOG_DIR.mkdir(parents=True, exist_ok=True)

phase = "normal"  # normal | after_fail
ok_streak = 0
current_date = None
log_file = None


def now_ts() -> str:
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def today_str() -> str:
    return dt.datetime.now().strftime("%Y-%m-%d")


def set_log_file(day: str):
    global current_date, log_file
    current_date = day
    log_file = LOG_DIR / f"internet_monitor_{day}.log"


def write_log(msg: str):
    line = f"[{now_ts()}] {msg}\n"
    with open(log_file, "a", encoding="utf-8") as f:
        f.write(line)


def write_crash(msg: str):
    line = f"[{now_ts()}] {msg}\n"
    with open(CRASH_FILE, "a", encoding="utf-8") as f:
        f.write(line)


def touch_heartbeat():
    HEARTBEAT_FILE.write_text(now_ts(), encoding="utf-8")


def parse_ping_output(output: str):
    lines = [ln.strip() for ln in output.splitlines() if ln.strip()]
    joined = "\n".join(lines).lower()

    ok_patterns = [
        r"reply from",
        r"bytes=",
        r"time=",
        r"czas="
    ]
    fail_patterns = [
        r"request timed out",
        r"upłynął limit czasu żądania",
        r"destination host unreachable",
        r"host docelowy nieosiągalny",
        r"could not find host",
        r"general failure",
        r"błąd ogólny"
    ]

    interesting = None
    for ln in lines:
        l = ln.lower()
        if any(re.search(p, l) for p in ok_patterns + fail_patterns):
            interesting = ln
            break

    if any(re.search(p, joined) for p in ok_patterns):
        return "OK", (interesting or "Ping OK")
    if any(re.search(p, joined) for p in fail_patterns):
        return "FAIL", (interesting or "Ping FAIL")

    return "FAIL", (interesting or "No ping output matched")


def ping_once(target: str):
    cmd = ["ping", "-n", "1", "-w", str(PING_TIMEOUT_MS), target]
    try:
        cp = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="cp1250",   # fallback-friendly dla PL Windows
            errors="replace",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
        )
        output = (cp.stdout or "") + "\n" + (cp.stderr or "")
        return parse_ping_output(output)
    except Exception as e:
        return "FAIL", f"Ping exception: {e}"


def ignore_ctrl(signum, frame):
    pass


def main():
    global phase, ok_streak

    try:
        signal.signal(signal.SIGINT, ignore_ctrl)
    except Exception:
        pass

    set_log_file(today_str())
    write_log(f"START monitoring {TARGET}")
    touch_heartbeat()

    while True:
        # dzienna rotacja
        day_now = today_str()
        if day_now != current_date:
            prev = str(log_file)
            set_log_file(day_now)
            write_log(f'ROTATE from "{prev}"')
            write_log(f"CONTINUE monitoring {TARGET}")

        status, line = ping_once(TARGET)

        if status == "OK":
            if phase == "after_fail":
                ok_streak += 1
                if ok_streak <= OK_LOG_LIMIT_AFTER_FAIL:
                    write_log(f"[OK {ok_streak}/{OK_LOG_LIMIT_AFTER_FAIL}] {line}")
                if ok_streak >= OK_LOG_LIMIT_AFTER_FAIL:
                    phase = "normal"
            else:
                if ok_streak < OK_LOG_LIMIT_AFTER_FAIL:
                    ok_streak += 1
                    write_log(f"[OK {ok_streak}/{OK_LOG_LIMIT_AFTER_FAIL}] {line}")
        else:
            phase = "after_fail"
            ok_streak = 0
            write_log(f"[FAIL] {line}")

        touch_heartbeat()
        time.sleep(INTERVAL_SECONDS)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        write_crash(traceback.format_exc())
        raise