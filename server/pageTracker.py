"""Step 3: remember which pages are already processed, so later steps only handle new or changed ones."""

import hashlib
import sqlite3
from pathlib import Path

from pageOrder import Page, find_local_notebook_id, ordered_pages
from sync import DATA_DIR, JOURNAL_NOTEBOOK

# lives under data/ so the database is never committed
DB_PATH = DATA_DIR / "journal.db"


def open_database(db_path: Path = DB_PATH) -> sqlite3.Connection:
    connection = sqlite3.connect(db_path)
    # IF NOT EXISTS makes this safe to run every time, so there is no separate setup step
    connection.execute(
        "CREATE TABLE IF NOT EXISTS processed_pages (page_id TEXT PRIMARY KEY, content_hash TEXT NOT NULL)"
    )
    return connection


def page_hash(notebook_id: str, page_id: str) -> str:
    # hash the strokes file itself, so a page counts as changed only when that file changed
    return hashlib.sha256((DATA_DIR / notebook_id / f"{page_id}.rm").read_bytes()).hexdigest()


def pages_to_process(connection: sqlite3.Connection, notebook_id: str) -> list[tuple[int, Page]]:
    processed: dict[str, str] = dict(connection.execute("SELECT page_id, content_hash FROM processed_pages"))
    # keep the page number with each page, because skipping pages would otherwise lose it
    return [
        (page_number, page)
        for page_number, page in enumerate(ordered_pages(notebook_id), start=1)
        if processed.get(page["id"]) != page_hash(notebook_id, page["id"])
    ]


def is_processed(connection: sqlite3.Connection, notebook_id: str, page_id: str) -> bool:
    # checks a single page, for when only that page matters and hashing the whole notebook would be wasted work
    saved = connection.execute("SELECT content_hash FROM processed_pages WHERE page_id = ?", (page_id,)).fetchone()
    return saved is not None and saved[0] == page_hash(notebook_id, page_id)


def mark_processed(connection: sqlite3.Connection, notebook_id: str, page_id: str) -> None:
    # upsert: a changed page replaces its old hash instead of failing on the duplicate id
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
