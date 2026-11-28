"""The short `journal` command: sync the tablet, get feedback on new pages, reread saved feedback."""

import logging
import sys

import pageFeedback
import sync

USAGE = """journal           copy pages off the tablet, then get feedback on new or edited pages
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


if __name__ == "__main__":
    # the renderer warns once per page about a settings block it does not know, which would bury the output
    logging.getLogger("rmscene").setLevel(logging.ERROR)
    match sys.argv[1:]:
        case []:
            sync.main()
            pageFeedback.main()
        case ["read"]:
            show_saved_feedback(None)
        case ["read", page_argument] if page_argument.isdigit():
            show_saved_feedback(int(page_argument))
        case _:
            sys.exit(USAGE)
