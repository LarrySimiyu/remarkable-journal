"""Step 2: work out the real page order from the notebook's .content file. Reads data/ only."""

import json
import sys
from datetime import datetime
from typing import TypedDict

from sync import DATA_DIR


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


def find_local_notebook_id() -> str:
    # the .content file is named after the notebook id, and data/ holds one synced notebook
    content_files = list(DATA_DIR.glob("*.content"))
    if len(content_files) != 1:
        sys.exit(f"Expected exactly one .content file in {DATA_DIR}, found {len(content_files)}")
    return content_files[0].stem


if __name__ == "__main__":
    for page_number, page in enumerate(ordered_pages(find_local_notebook_id()), start=1):
        # the tablet stores the time as milliseconds in a string
        modified = datetime.fromtimestamp(int(page["modifed"]) / 1000)
        print(f"{page_number:>2}  {page['id']}  {modified:%Y-%m-%d %H:%M}")
