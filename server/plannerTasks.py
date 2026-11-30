"""Read the newest daily planner page with Claude and list the tasks on it that are not done."""

import sys
from pathlib import Path

import anthropic
from dotenv import load_dotenv

from pageFeedback import ENV_PATH, feedback_text, print_feedback, request_feedback
from pageOrder import find_local_notebook_id, ordered_pages
from pageTracker import is_processed, mark_processed, open_database
from processingIndicator import processing_indicator
from renderPages import render_page
from sync import DATA_DIR, PLANNER_NOTEBOOK

PLANNER_DIR = DATA_DIR / "planner"

SYSTEM_PROMPT = """You are reading one handwritten page from someone's daily planner. The page is their to-do list for one day, usually with the date written at the top. They want to know which tasks are still not done, so they can copy those onto the next day's list.

A task is done if it has any of these marks: a line struck through its words, an X on it or on the bullet in front of it, or a check mark. The marks are hand-drawn and can be rough, so a bullet that has been crossed or scribbled over counts as an X. A task with none of these marks is not done. An empty circle in front of a task is only a bullet, not a mark.

Reply in exactly this layout, with nothing before or after it:

Not done from <the date as written on the page>:

- <task>
- <task>

List the not-done tasks in the order they appear, one per line, worded the way they wrote them. Keep a sub-task under its task, indented by two spaces. Leave out done tasks and anything that is not a task, such as notes or headings. If the page has no date, make the first line "Not done from the newest page:". If every task is done, write "Everything on this page is done." under the first line in place of the list.

Read the handwriting carefully, because a wrong word here becomes a wrong task tomorrow. If you cannot be sure of a word, give your best reading and put (?) after it instead of dropping the task. If the page is blank or has no tasks on it, say so in one sentence."""


# read the newest written planner page with Claude and show its unfinished tasks
def main() -> None:
    local_id = find_local_notebook_id(PLANNER_NOTEBOOK)
    written = [
        (page_number, page)
        for page_number, page in enumerate(ordered_pages(local_id), start=1)
        if (DATA_DIR / local_id / f"{page['id']}.rm").exists()
    ]
    if not written:
        sys.exit(f'No written pages found in "{PLANNER_NOTEBOOK}".')
    page_number, page = written[-1]
    PLANNER_DIR.mkdir(exist_ok=True)
    tasks_path = PLANNER_DIR / f"page-{page_number:03d}-{page['id'][:8]}.md"
    database = open_database()
    if is_processed(database, local_id, page["id"]) and tasks_path.exists():
        print("Planner page unchanged, showing the saved list.")
    else:
        png_path = render_page(local_id, page["id"])
        load_dotenv(ENV_PATH)
        with processing_indicator(f"Reading planner page {page_number}"):
            reply = request_feedback(
                anthropic.Anthropic(), png_path, SYSTEM_PROMPT, "This is the newest page of my daily planner."
            )
        tasks_path.write_text(f"# Daily planner, page {page_number}\n\n{feedback_text(reply)}\n")
        mark_processed(database, local_id, page["id"])
        print(f"Saved {tasks_path}  ({reply.usage.input_tokens} tokens in, {reply.usage.output_tokens} out)")
    database.close()
    print_feedback(tasks_path)


# return the most recently saved task list, if there is one
def newest_saved_tasks() -> Path | None:
    return max(PLANNER_DIR.glob("page-*.md"), key=lambda path: path.stat().st_mtime, default=None)


# show the last saved task list without sending a page
def show_saved_tasks() -> None:
    newest = newest_saved_tasks()
    if newest is None:
        print("No planner list saved yet.")
        return
    print("Showing the last saved planner list. It may be out of date.")
    print_feedback(newest)


if __name__ == "__main__":
    main()
