"""Step 3: remember which pages are already processed, so later steps only handle new or changed ones."""

import hashlib
import sqlite3
from pathlib import Path

from pageOrder import Page, find_local_notebook_id, ordered_pages
from sync import DATA_DIR, JOURNAL_NOTEBOOK

DB_PATH = DATA_DIR / "journal.db"


# open the tracking database, creating its table if needed
def open_database(db_path: Path = DB_PATH) -> sqlite3.Connection:
    connection = sqlite3.connect(db_path)
    connection.execute(
        "CREATE TABLE IF NOT EXISTS processed_pages (page_id TEXT PRIMARY KEY, content_hash TEXT NOT NULL)"
    )
    return connection


# hash a page's strokes file, to tell when the page has changed
def page_hash(notebook_id: str, page_id: str) -> str:
    return hashlib.sha256((DATA_DIR / notebook_id / f"{page_id}.rm").read_bytes()).hexdigest()


# list the new or changed pages with their page numbers
def pages_to_process(connection: sqlite3.Connection, notebook_id: str) -> list[tuple[int, Page]]:
    processed: dict[str, str] = dict(connection.execute("SELECT page_id, content_hash FROM processed_pages"))
    return [
        (page_number, page)
        for page_number, page in enumerate(ordered_pages(notebook_id), start=1)
        if processed.get(page["id"]) != page_hash(notebook_id, page["id"])
    ]


# check whether one page is unchanged since it was processed
def is_processed(connection: sqlite3.Connection, notebook_id: str, page_id: str) -> bool:
    saved = connection.execute("SELECT content_hash FROM processed_pages WHERE page_id = ?", (page_id,)).fetchone()
    return saved is not None and saved[0] == page_hash(notebook_id, page_id)


# record the page's current hash as processed
def mark_processed(connection: sqlite3.Connection, notebook_id: str, page_id: str) -> None:
    connection.execute(
        "INSERT INTO processed_pages (page_id, content_hash) VALUES (?, ?) "
        "ON CONFLICT(page_id) DO UPDATE SET content_hash = excluded.content_hash",
        (page_id, page_hash(notebook_id, page_id)),
    )
    connection.commit()


if __name__ == "__main__":
    local_id = find_local_notebook_id(JOURNAL_NOTEBOOK)
    database = open_database()
    waiting = pages_to_process(database, local_id)
    database.close()
    print(f"{len(waiting)} of {len(ordered_pages(local_id))} pages are new or changed")
    for page_number, page in waiting:
        print(f"{page_number:>2}  {page['id']}")
