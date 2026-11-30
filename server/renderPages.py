"""Step 4: render each new or changed page to a PNG, in notebook order."""

from pathlib import Path

from convert import convert_page, svg_to_png
from pageOrder import find_local_notebook_id
from pageTracker import open_database, pages_to_process
from sync import DATA_DIR, JOURNAL_NOTEBOOK


# render one page's .rm file to a png
def render_page(notebook_id: str, page_id: str) -> Path:
    return svg_to_png(convert_page(DATA_DIR / notebook_id / f"{page_id}.rm"))


if __name__ == "__main__":
    local_id = find_local_notebook_id(JOURNAL_NOTEBOOK)
    database = open_database()
    waiting = pages_to_process(database, local_id)
    database.close()
    for page_number, page in waiting:
        print(f"{page_number:>2}  {render_page(local_id, page['id'])}")
    print(f"Rendered {len(waiting)} pages")
