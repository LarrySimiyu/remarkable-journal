"""Read the newest daily planner page with Claude and list the tasks on it that are not done."""

import sys

import anthropic
from dotenv import load_dotenv

from pageFeedback import ENV_PATH, feedback_text, print_feedback, request_feedback
from pageOrder import find_local_notebook_id, ordered_pages
from pageTracker import is_processed, mark_processed, open_database
from processingIndicator import processing_indicator
from renderPages import render_page
from sync import DATA_DIR, PLANNER_NOTEBOOK

# under data/ so the task lists are never committed
PLANNER_DIR = DATA_DIR / "planner"

SYSTEM_PROMPT = """You are reading one handwritten page from someone's daily planner. The page is their to-do list for one day, usually with the date written at the top. They want to know which tasks are still not done, so they can copy those onto the next day's list.

A task is done if it has any of these marks: a line struck through its words, an X on it or on the bullet in front of it, or a check mark. The marks are hand-drawn and can be rough, so a bullet that has been crossed or scribbled over counts as an X. A task with none of these marks is not done. An empty circle in front of a task is only a bullet, not a mark.

Reply in exactly this layout, with nothing before or after it:

Not done from <the date as written on the page>:

- <task>
- <task>

List the not-done tasks in the order they appear, one per line, worded the way they wrote them. Keep a sub-task under its task, indented by two spaces. Leave out done tasks and anything that is not a task, such as notes or headings. If the page has no date, make the first line "Not done from the newest page:". If every task is done, write "Everything on this page is done." under the first line in place of the list.

Read the handwriting carefully, because a wrong word here becomes a wrong task tomorrow. If you cannot be sure of a word, give your best reading and put (?) after it instead of dropping the task. If the page is blank or has no tasks on it, say so in one sentence."""


def main() -> None:
    local_id = find_local_notebook_id(PLANNER_NOTEBOOK)
    # a page with no strokes file has nothing written on it, so the newest page that has one is the one to read
    written = [
        (page_number, page)
        for page_number, page in enumerate(ordered_pages(local_id), start=1)
        if (DATA_DIR / local_id / f"{page['id']}.rm").exists()
    ]
    if not written:
        sys.exit(f'No written pages found in "{PLANNER_NOTEBOOK}".')
    page_number, page = written[-1]
    PLANNER_DIR.mkdir(exist_ok=True)
    # the short id keeps files apart if page numbers shift, same as the feedback files
    tasks_path = PLANNER_DIR / f"page-{page_number:03d}-{page['id'][:8]}.md"
    database = open_database()
    # an unchanged page that already has a saved list is never sent again
    if is_processed(database, local_id, page["id"]) and tasks_path.exists():
        print("Planner page unchanged, showing the saved list.")
    else:
        # render before the indicator starts, so anything the renderer prints does not land on its line
        png_path = render_page(local_id, page["id"])
        load_dotenv(ENV_PATH)
        with processing_indicator(f"Reading planner page {page_number}"):
            reply = request_feedback(
                anthropic.Anthropic(), png_path, SYSTEM_PROMPT, "This is the newest page of my daily planner."
            )
        tasks_path.write_text(f"# Daily planner, page {page_number}\n\n{feedback_text(reply)}\n")
        # mark only once the list is on disk, so a failed read is retried next run
        mark_processed(database, local_id, page["id"])
        print(f"Saved {tasks_path}  ({reply.usage.input_tokens} tokens in, {reply.usage.output_tokens} out)")
    database.close()
    print_feedback(tasks_path)


# for when the tablet could not be read: no page is sent, the newest list on disk is shown as it is
def show_saved_tasks() -> None:
    saved = list(PLANNER_DIR.glob("page-*.md"))
    if not saved:
        print("No planner list saved yet.")
        return
    print("Showing the last saved planner list. It may be out of date.")
    # the file written most recently is the last list that was made
    print_feedback(max(saved, key=lambda path: path.stat().st_mtime))


if __name__ == "__main__":
    main()
