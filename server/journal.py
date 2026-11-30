"""The short `journal` command: sync the tablet, get feedback on new pages, list unfinished planner tasks."""

import logging
import sys
import traceback
from collections.abc import Callable

import pageFeedback
import plannerTasks
import sync

USAGE = """journal           copy the journal and planner off the tablet, get feedback on new or edited
                  journal pages, then list the planner tasks that are not done
journal read      show the latest page's feedback
journal read 5    show page 5's feedback"""


def show_saved_feedback(page_number: int | None) -> None:
    # file names start with the zero-padded page number, so sorting by name gives page order
    saved = sorted(pageFeedback.FEEDBACK_DIR.glob("page-*.md"))
    if not saved:
        sys.exit("No feedback saved yet. Run `journal` first.")
    if page_number is None:
        pageFeedback.print_feedback(saved[-1])
        return
    matches = [path for path in saved if path.name.startswith(f"page-{page_number:02d}-")]
    if not matches:
        sys.exit(f"No feedback saved for page {page_number}.")
    for path in matches:
        pageFeedback.print_feedback(path)


def run_step(name: str, step: Callable[[], None]) -> bool:
    # each step runs on its own, so one failing does not stop the steps after it
    try:
        step()
        return True
    except SystemExit as stopped:
        # the steps report a failure through sys.exit, which would otherwise end the whole command here
        print(f"{name} failed: {stopped.code}", file=sys.stderr)
    except Exception:
        # an unexpected error still gets shown in full, then the command carries on
        traceback.print_exc()
        print(f"{name} failed, error above.", file=sys.stderr)
    return False


def sync_and_process() -> None:
    # both notebooks are copied first, so a tablet problem shows up before any page is sent
    journal_synced = run_step("Journal sync", lambda: sync.main(sync.JOURNAL_NOTEBOOK))
    planner_synced = run_step("Planner sync", lambda: sync.main(sync.PLANNER_NOTEBOOK))
    # a journal that did not sync has nothing new to read, so its feedback step is skipped
    journal_done = journal_synced and run_step("Journal feedback", pageFeedback.main)
    if planner_synced:
        planner_done = run_step("Planner tasks", plannerTasks.main)
    else:
        # without a fresh copy the last saved list is still shown, marked as possibly out of date
        planner_done = False
        run_step("Saved planner list", plannerTasks.show_saved_tasks)
    if not (journal_done and planner_done):
        # a non-zero exit code tells the shell that part of the run failed
        sys.exit(1)


if __name__ == "__main__":
    # the renderer warns once per page about a settings block it does not know, which would bury the output
    logging.getLogger("rmscene").setLevel(logging.ERROR)
    match sys.argv[1:]:
        case []:
            sync_and_process()
        case ["read"]:
            show_saved_feedback(None)
        case ["read", page_argument] if page_argument.isdigit():
            show_saved_feedback(int(page_argument))
        case _:
            sys.exit(USAGE)
