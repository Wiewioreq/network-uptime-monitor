import sys
import time
import traceback
import subprocess
import datetime as dt
from pathlib import Path
import psutil

# ================== CONFIG ==================
PROCESS_NAME = "internet_monitor.exe"
MAX_HEARTBEAT_AGE_SEC = 30
CHECK_EVERY_SEC = 10
# ============================================

def app_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent

BASE_DIR = app_dir()
MONITOR_EXE = BASE_DIR / PROCESS_NAME
HEARTBEAT_FILE = BASE_DIR / "monitor.heartbeat"
WD_LOG_FILE = BASE_DIR / "watchdog.log"
WD_CRASH_FILE = BASE_DIR / "watchdog_crash.log"


def now_ts() -> str:
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def wd_log(msg: str):
    with open(WD_LOG_FILE, "a", encoding="utf-8") as f:
        f.write(f"[{now_ts()}] {msg}\n")


def wd_crash(msg: str):
    with open(WD_CRASH_FILE, "a", encoding="utf-8") as f:
        f.write(f"[{now_ts()}] {msg}\n")


def is_process_running(name: str) -> bool:
    for p in psutil.process_iter(["name"]):
        n = (p.info.get("name") or "").lower()
        if n == name.lower():
            return True
    return False


def parse_hb(ts: str):
    # kompatybilne też ze starszym Python
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
        try:
            return dt.datetime.strptime(ts.strip(), fmt)
        except Exception:
            pass
    return None


def heartbeat_ok() -> bool:
    if not HEARTBEAT_FILE.exists():
        return False
    try:
        txt = HEARTBEAT_FILE.read_text(encoding="utf-8").strip()
        hb = parse_hb(txt)
        if not hb:
            return False
        age = (dt.datetime.now() - hb).total_seconds()
        return age <= MAX_HEARTBEAT_AGE_SEC
    except Exception:
        return False


def kill_monitor():
    for p in psutil.process_iter(["name"]):
        n = (p.info.get("name") or "").lower()
        if n == PROCESS_NAME.lower():
            try:
                p.kill()
            except Exception:
                pass


def start_monitor():
    if not MONITOR_EXE.exists():
        wd_log(f"ERROR: monitor exe not found: {MONITOR_EXE}")
        return
    subprocess.Popen(
        [str(MONITOR_EXE)],
        close_fds=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
    )
    wd_log(f"Started: {MONITOR_EXE}")


def main():
    wd_log("Watchdog START")
    while True:
        running = is_process_running(PROCESS_NAME)
        hb = heartbeat_ok()

        if (not running) or (not hb):
            wd_log(f"Restart condition: running={running}, heartbeat_ok={hb}")
            kill_monitor()
            time.sleep(1)
            start_monitor()

        time.sleep(CHECK_EVERY_SEC)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        wd_crash(traceback.format_exc())
        raise