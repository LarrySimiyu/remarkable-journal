"""The unattended run for the scheduler: inside the morning window, if the tablet answers, run `journal` once a day and text the result."""

import os
import re
import socket
import subprocess
import sys
import time
from datetime import date, datetime
from pathlib import Path

import sync
import textMessage

USAGE = """scheduledRun.py           what the scheduler calls: runs `journal` once a day, inside the window
scheduledRun.py --force   run now, ignoring the window and whether today's run already happened"""

WINDOW_START_HOUR = 8
WINDOW_HOURS = 2
CHECK_EVERY_MINUTES = 5
TABLET_ADDRESS = sync.HOST.split("@")[1]
SSH_PORT = 22
CONNECT_SECONDS = 2
TABLET_WAIT_SECONDS = 30
PROBE_GAP_SECONDS = 3
MAX_FAILED_RUNS_PER_DAY = 3
RUNS_DIR = sync.DATA_DIR / "scheduledRuns"
# create this file to force the scheduler's next run
FORCE_NEXT_PATH = RUNS_DIR / "forceNext"
JOURNAL_SCRIPT = Path(__file__).resolve().parent / "journal.py"
# matches journal's "<step> failed: ..." lines
FAILED_STEP_LINE = re.compile(r"[\w ]+ failed[:,]")


# print a line with the time, for the log
def report(message: str) -> None:
    print(f"{datetime.now():%Y-%m-%d %H:%M:%S}  {message}", flush=True)


# return why this check should not run, or None if it should
def reason_to_skip(done_path: Path, failed_runs: int) -> str | None:
    window_end_hour = WINDOW_START_HOUR + WINDOW_HOURS
    if not WINDOW_START_HOUR <= datetime.now().hour < window_end_hour:
        return f"Outside the {WINDOW_START_HOUR}:00 to {window_end_hour}:00 window. Nothing was run."
    if done_path.exists():
        return f"Already ran today. Output is in {done_path}"
    if failed_runs >= MAX_FAILED_RUNS_PER_DAY:
        return f"Failed {failed_runs} times today, not trying again until tomorrow. Output is in {RUNS_DIR}"
    return None


# keep the Mac awake until this process ends
def keep_mac_awake() -> None:
    subprocess.Popen(["/usr/bin/caffeinate", "-i", "-w", str(os.getpid())])


# check whether the tablet answers on its ssh port
def tablet_is_reachable() -> bool:
    try:
        socket.create_connection((TABLET_ADDRESS, SSH_PORT), timeout=CONNECT_SECONDS).close()
        return True
    except OSError:
        return False


# retry reaching the tablet until the wait runs out
def wait_for_tablet() -> bool:
    deadline = time.monotonic() + TABLET_WAIT_SECONDS
    while not tablet_is_reachable():
        if time.monotonic() >= deadline:
            return False
        time.sleep(PROBE_GAP_SECONDS)
    return True


# build this run's texts, plus one naming any failed steps
def texts_with_failures(started_at: float, errors: str) -> list[str]:
    texts = textMessage.texts_for_run(started_at)
    failures = [line for line in errors.splitlines() if FAILED_STEP_LINE.match(line)]
    if failures:
        texts.append("\n".join(failures))
    return texts


# send the texts and log whether they went out
def send_and_report(texts: list[str]) -> None:
    try:
        textMessage.send_texts(texts)
        report(f"Sent {len(texts)} texts.")
    except SystemExit as stopped:
        report(f"Text not sent: {stopped.code}")


# run `journal` if the checks pass, save its output, and text the result
def main(force: bool) -> None:
    if FORCE_NEXT_PATH.exists():
        FORCE_NEXT_PATH.unlink()
        force = True
    today = date.today().isoformat()
    done_path = RUNS_DIR / f"{today}.txt"
    failed_runs = len(list(RUNS_DIR.glob(f"{today}-failed-*.txt")))
    skip_reason = None if force else reason_to_skip(done_path, failed_runs)
    if skip_reason:
        report(skip_reason)
        return
    keep_mac_awake()
    if not wait_for_tablet():
        report("Tablet not reachable (unplugged or asleep). Nothing was run.")
        return
    started_at = time.time()
    result = subprocess.run([sys.executable, str(JOURNAL_SCRIPT), "--no-text"], capture_output=True, text=True)
    output = result.stdout + result.stderr
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    output_path = done_path if result.returncode == 0 else RUNS_DIR / f"{today}-failed-{failed_runs + 1}.txt"
    output_path.write_text(output)
    # terminal only, so journal text stays out of the scheduler's log
    if sys.stdout.isatty():
        print(output, end="")
    outcome = "Run finished" if result.returncode == 0 else "Run failed"
    report(f"{outcome}. Output saved to {output_path}")
    last_try = force or result.returncode == 0 or failed_runs + 1 >= MAX_FAILED_RUNS_PER_DAY
    if last_try:
        send_and_report(texts_with_failures(started_at, result.stderr))


if __name__ == "__main__":
    match sys.argv[1:]:
        case []:
            main(force=False)
        case ["--force"]:
            main(force=True)
        case _:
            sys.exit(USAGE)
