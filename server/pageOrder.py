"""Step 2: work out the real page order from the notebook's .content file. Reads data/ only."""

import json
import sys
from datetime import datetime
from typing import TypedDict

from sync import DATA_DIR, JOURNAL_NOTEBOOK


class SortKey(TypedDict):
    value: str


class Page(TypedDict):
    id: str
    idx: SortKey
    # "modifed" is the tablet's own spelling of the key
    modifed: str


def ordered_pages(notebook_id: str) -> list[Page]:
    content = json.loads((DATA_DIR / f"{notebook_id}.content").read_text())
    pages: list[Page] = content["cPages"]["pages"]
    # the tablet keeps deleted pages in this list with a "deleted" flag, so drop them
    live_pages = [page for page in pages if "deleted" not in page]
    # idx.value is a text sort key ("ba", "bb"), not a number, so compare it as a plain string
    return sorted(live_pages, key=lambda page: page["idx"]["value"])


def find_local_notebook_id(notebook_name: str) -> str:
    # data/ holds more than one notebook now, so match the name saved in each synced .metadata file
    matches = [
        metadata_path.stem
        for metadata_path in DATA_DIR.glob("*.metadata")
        if json.loads(metadata_path.read_text()).get("visibleName") == notebook_name
    ]
    if len(matches) != 1:
        sys.exit(f'Expected exactly one synced notebook named "{notebook_name}" in {DATA_DIR}, found {len(matches)}')
    return matches[0]


if __name__ == "__main__":
    # a name on the command line lists that notebook, with no name it lists the journal
    chosen_name = sys.argv[1] if len(sys.argv) > 1 else JOURNAL_NOTEBOOK
    for page_number, page in enumerate(ordered_pages(find_local_notebook_id(chosen_name)), start=1):
        # the tablet stores the time as milliseconds in a string
        modified = datetime.fromtimestamp(int(page["modifed"]) / 1000)
        print(f"{page_number:>2}  {page['id']}  {modified:%Y-%m-%d %H:%M}")
