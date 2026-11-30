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


# return the notebook's live pages in their real order
def ordered_pages(notebook_id: str) -> list[Page]:
    content = json.loads((DATA_DIR / f"{notebook_id}.content").read_text())
    pages: list[Page] = content["cPages"]["pages"]
    live_pages = [page for page in pages if "deleted" not in page]
    return sorted(live_pages, key=lambda page: page["idx"]["value"])


# find a synced notebook's id in data/ by its name
def find_local_notebook_id(notebook_name: str) -> str:
    matches = [
        metadata_path.stem
        for metadata_path in DATA_DIR.glob("*.metadata")
        if json.loads(metadata_path.read_text()).get("visibleName") == notebook_name
    ]
    if len(matches) != 1:
        sys.exit(f'Expected exactly one synced notebook named "{notebook_name}" in {DATA_DIR}, found {len(matches)}')
    return matches[0]


if __name__ == "__main__":
    chosen_name = sys.argv[1] if len(sys.argv) > 1 else JOURNAL_NOTEBOOK
    for page_number, page in enumerate(ordered_pages(find_local_notebook_id(chosen_name)), start=1):
        modified = datetime.fromtimestamp(int(page["modifed"]) / 1000)
        print(f"{page_number:>2}  {page['id']}  {modified:%Y-%m-%d %H:%M}")
