"""Install the macOS schedule (a LaunchAgent) that calls scheduledRun.py through the morning window."""

import os
import plistlib
import subprocess
import sys
from pathlib import Path

import scheduledRun

LABEL = "local.remarkableJournal.scheduledRun"
PLIST_PATH = Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"
LOG_PATH = Path.home() / "Library" / "Logs" / "remarkableJournal.log"


# build the LaunchAgent settings that run scheduledRun.py through the window
def launch_agent() -> dict[str, object]:
    window_hours = range(scheduledRun.WINDOW_START_HOUR, scheduledRun.WINDOW_START_HOUR + scheduledRun.WINDOW_HOURS)
    return {
        "Label": LABEL,
        "ProgramArguments": [sys.executable, str(Path(scheduledRun.__file__).resolve())],
        "StartCalendarInterval": [
            {"Hour": hour, "Minute": minute}
            for hour in window_hours
            for minute in range(0, 60, scheduledRun.CHECK_EVERY_MINUTES)
        ],
        "StandardOutPath": str(LOG_PATH),
        "StandardErrorPath": str(LOG_PATH),
    }


# write the LaunchAgent file and load it into macOS
def main() -> None:
    PLIST_PATH.write_bytes(plistlib.dumps(launch_agent()))
    domain = f"gui/{os.getuid()}"
    subprocess.run(["launchctl", "bootout", f"{domain}/{LABEL}"], capture_output=True)
    loaded = subprocess.run(["launchctl", "bootstrap", domain, str(PLIST_PATH)], capture_output=True, text=True)
    if loaded.returncode != 0:
        sys.exit(f"Could not load the schedule: {loaded.stderr.strip()}")
    print(f"Schedule installed: {PLIST_PATH}")
    print(f"Its log: {LOG_PATH}")


if __name__ == "__main__":
    main()
