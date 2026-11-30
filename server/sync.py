"""Step 1: copy a notebook off the tablet into data/. Only reads from the tablet."""

import io
import json
import subprocess
import sys
import tarfile
import uuid
from pathlib import Path

HOST = "root@10.11.99.1"
REMOTE_DIR = "/home/root/.local/share/remarkable/xochitl"
JOURNAL_NOTEBOOK = "Journal 31"
PLANNER_NOTEBOOK = "Daily planner"
DATA_DIR = Path(__file__).resolve().parent.parent / "data"


# run a tar command on the tablet over ssh and return the archive
def read_remote_tar(remote_command: str) -> tarfile.TarFile:
    result = subprocess.run(
        ["ssh", "-o", "ConnectTimeout=10", HOST, remote_command],
        capture_output=True,
    )
    if result.returncode != 0:
        sys.exit(f"Could not read from tablet: {result.stderr.decode().strip()}")
    return tarfile.open(fileobj=io.BytesIO(result.stdout))


# find a notebook's id on the tablet by its name
def find_notebook_id(notebook_name: str) -> str:
    archive = read_remote_tar(f"cd {REMOTE_DIR} && tar -cf - *.metadata")
    matches: list[str] = []
    for member in archive.getmembers():
        metadata_file = archive.extractfile(member)
        if metadata_file is None:
            continue
        metadata = json.load(metadata_file)
        if metadata.get("visibleName") != notebook_name:
            continue
        is_document = metadata.get("type") == "DocumentType"
        in_trash = metadata.get("parent") == "trash" or metadata.get("deleted")
        if not is_document or in_trash:
            continue
        matches.append(Path(member.name).stem)
    if len(matches) != 1:
        sys.exit(f'Expected exactly one notebook named "{notebook_name}", found {len(matches)}: {matches}')
    # the id goes into a shell command, so it must be a plain uuid
    uuid.UUID(matches[0])
    return matches[0]


# copy the notebook's files from the tablet into data/
def sync_notebook(notebook_name: str) -> str:
    notebook_id = find_notebook_id(notebook_name)
    archive = read_remote_tar(
        f"cd {REMOTE_DIR} && tar -cf - {notebook_id}.metadata {notebook_id}.content {notebook_id}"
    )
    DATA_DIR.mkdir(exist_ok=True)
    archive.extractall(DATA_DIR, filter="data")
    return notebook_id


# sync one notebook and print what was copied
def main(notebook_name: str) -> None:
    synced_id = sync_notebook(notebook_name)
    page_count = len(list((DATA_DIR / synced_id).glob("*.rm")))
    print(f'Synced "{notebook_name}" ({synced_id}) to {DATA_DIR}')
    print(f"{page_count} page files")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else JOURNAL_NOTEBOOK)
