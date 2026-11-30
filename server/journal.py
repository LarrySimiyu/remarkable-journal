"""The short `journal` command: sync the tablet, get feedback on new pages, list unfinished planner tasks."""

import logging
import sys
import time
import traceback
from collections.abc import Callable

import pageFeedback
import plannerTasks
import sync
import textMessage

USAGE = """journal            copy the journal and planner off the tablet, get feedback on new or edited
                   journal pages, list the planner tasks that are not done, and text both to your phone
journal --no-text  the same, without the texts
journal read       show the latest page's feedback
journal read 5     show page 5's feedback"""


# print the saved feedback for one page, or for the latest page
def show_saved_feedback(page_number: int | None) -> None:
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


# run one step, and report a failure without stopping the rest
def run_step(name: str, step: Callable[[], None]) -> bool:
    try:
        step()
        return True
    except SystemExit as stopped:
        print(f"{name} failed: {stopped.code}", file=sys.stderr)
    except Exception:
        traceback.print_exc()
        print(f"{name} failed, error above.", file=sys.stderr)
    return False


# text this run's feedback and task list to the phone
def text_result(started_at: float) -> None:
    texts = textMessage.texts_for_run(started_at)
    textMessage.send_texts(texts)
    print(f"Texted {len(texts)} messages to your phone.")


# sync both notebooks, get journal feedback, list planner tasks, then text the results
def sync_and_process(send_texts: bool) -> None:
    started_at = time.time()
    journal_synced = run_step("Journal sync", lambda: sync.main(sync.JOURNAL_NOTEBOOK))
    planner_synced = run_step("Planner sync", lambda: sync.main(sync.PLANNER_NOTEBOOK))
    journal_done = journal_synced and run_step("Journal feedback", pageFeedback.main)
    if planner_synced:
        planner_done = run_step("Planner tasks", plannerTasks.main)
    else:
        planner_done = False
        run_step("Saved planner list", plannerTasks.show_saved_tasks)
    texted = not send_texts or run_step("Texting", lambda: text_result(started_at))
    if not (journal_done and planner_done and texted):
        sys.exit(1)


if __name__ == "__main__":
    # hide rmscene's per-page warnings
    logging.getLogger("rmscene").setLevel(logging.ERROR)
    match sys.argv[1:]:
        case []:
            sync_and_process(send_texts=True)
        case ["--no-text"]:
            sync_and_process(send_texts=False)
        case ["read"]:
            show_saved_feedback(None)
        case ["read", page_argument] if page_argument.isdigit():
            show_saved_feedback(int(page_argument))
        case _:
            sys.exit(USAGE)
