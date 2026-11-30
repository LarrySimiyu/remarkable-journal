"""Send a text to the phone as an iMessage, through the Messages app on this Mac."""

import os
import subprocess
import sys
from pathlib import Path

from dotenv import load_dotenv

import plannerTasks
from pageFeedback import ENV_PATH, FEEDBACK_DIR

RECIPIENT_VARIABLE = "JOURNAL_TEXT_TO"

SEND_SCRIPT = """
on run {recipient, messageText}
    tell application "Messages"
        send messageText to participant recipient of (1st account whose service type = iMessage)
    end tell
end run
"""


# send one iMessage to the number saved in .env
def send_text(message: str) -> None:
    load_dotenv(ENV_PATH)
    recipient = os.environ.get(RECIPIENT_VARIABLE)
    if not recipient:
        sys.exit(f"No number to text. Add a line like {RECIPIENT_VARIABLE}=+15551234567 to {ENV_PATH}")
    result = subprocess.run(
        ["/usr/bin/osascript", "-e", SEND_SCRIPT, recipient, message],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        sys.exit(f"Messages could not send the text: {result.stderr.strip()}")


# read a saved file as plain text, without the markdown heading mark
def as_text(saved_path: Path) -> str:
    return saved_path.read_text().removeprefix("# ").strip()


# collect a run's texts: its new feedback pages plus the latest task list
def texts_for_run(started_at: float) -> list[str]:
    texts = [as_text(path) for path in sorted(FEEDBACK_DIR.glob("page-*.md")) if path.stat().st_mtime >= started_at]
    planner_list = plannerTasks.newest_saved_tasks()
    if planner_list:
        texts.append(as_text(planner_list))
    return texts


# send each text as its own message
def send_texts(texts: list[str]) -> None:
    for text in texts:
        send_text(text)


if __name__ == "__main__":
    send_text(" ".join(sys.argv[1:]) or "Test from the journal project.")
    print("Handed to Messages.")
