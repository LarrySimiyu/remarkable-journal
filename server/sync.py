"""Step 1: copy the Journal notebook off the tablet into data/. Only reads from the tablet."""

import io
import json
import subprocess
import sys
import tarfile
import uuid
from pathlib import Path

HOST = "root@10.11.99.1"
REMOTE_DIR = "/home/root/.local/share/remarkable/xochitl"
NOTEBOOK_NAME = "Journal 31"
# anchored to this file so data/ lands in the repo root no matter where you run from
DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def read_remote_tar(remote_command: str) -> tarfile.TarFile:
    # tar on the tablet writes the archive to stdout, so nothing is created or changed there
    result = subprocess.run(
        ["ssh", "-o", "ConnectTimeout=10", HOST, remote_command],
        capture_output=True,
    )
    if result.returncode != 0:
        sys.exit(f"Could not read from tablet: {result.stderr.decode().strip()}")
    return tarfile.open(fileobj=io.BytesIO(result.stdout))


def find_notebook_id() -> str:
    # metadata files are tiny, so fetch them all and match the name here, not with grep on the tablet
    archive = read_remote_tar(f"cd {REMOTE_DIR} && tar -cf - *.metadata")
    matches: list[str] = []
    for member in archive.getmembers():
        metadata_file = archive.extractfile(member)
        if metadata_file is None:
            continue
        metadata = json.load(metadata_file)
        if metadata.get("visibleName") != NOTEBOOK_NAME:
            continue
        # a folder or a trashed notebook can share the name
        is_folder = metadata.get("type") == "CollectionType"
        in_trash = metadata.get("parent") == "trash" or metadata.get("deleted")
        if is_folder or in_trash:
            continue
        matches.append(Path(member.name).stem)
    if len(matches) != 1:
        sys.exit(f'Expected exactly one notebook named "{NOTEBOOK_NAME}", found {len(matches)}: {matches}')
    # the id goes into a shell command next, so insist it is a plain uuid
    uuid.UUID(matches[0])
    return matches[0]


def sync_notebook() -> str:
    notebook_id = find_notebook_id()
    archive = read_remote_tar(
        f"cd {REMOTE_DIR} && tar -cf - {notebook_id}.metadata {notebook_id}.content {notebook_id}"
    )
    DATA_DIR.mkdir(exist_ok=True)
    # the "data" filter rejects archive entries that would land outside data/
    archive.extractall(DATA_DIR, filter="data")
    return notebook_id


# a function, not bare code under __main__, so the journal command can run the same thing
def main() -> None:
    synced_id = sync_notebook()
    page_count = len(list((DATA_DIR / synced_id).glob("*.rm")))
    print(f"Synced notebook {synced_id} to {DATA_DIR}")
    print(f"{page_count} page files")


if __name__ == "__main__":
    main()
