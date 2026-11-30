# reMarkable Journal

Reads a handwritten journal off a reMarkable tablet and gets feedback on each page from Claude, written like a caring friend. It also reads the newest page of a daily planner notebook and lists the tasks that are not done, ready to copy onto the next day.

## Use

Plug the tablet in by USB, wake it, and run:

```
journal
```

It copies your journal and planner to the Mac, sends any new or edited journal pages to Claude, and prints the feedback. Then it reads the newest planner page and lists every task that is not crossed out, X'd or checked. Pages that haven't changed are not sent again; for the planner, the saved list is shown instead. Each page sent costs a few cents. The journal and the planner run independently: if one fails, its error is shown and the other still runs. If the planner can't be copied off the tablet, the last saved list is shown with a note that it may be out of date.

To reread saved feedback (no tablet needed):

```
journal read      # latest page
journal read 5    # page 5
```

## How it works

1. **Sync** (`sync.py`): copies the notebook off the tablet over SSH. The tablet is only ever read.
2. **Order** (`pageOrder.py`): works out the real page order.
3. **Track** (`pageTracker.py`): finds pages that are new or changed since last time.
4. **Render** (`renderPages.py`, `convert.py`): turns each of those pages into an image.
5. **Feedback** (`pageFeedback.py`): sends the image to Claude and saves the reply.
6. **Planner** (`plannerTasks.py`): sends the newest planner page to Claude and saves the list of tasks that are not done.

Everything private (pages, images, feedback, the database) stays in `data/`, which git ignores. Feedback files are in `data/feedback/`, planner lists in `data/planner/`.

## Setup (once)

Needs Python 3.12 or newer. Run these from the project folder.

1. Install packages:
   ```
   python3 -m venv server/.venv
   server/.venv/bin/pip install rmscene rmc pymupdf anthropic python-dotenv
   ```
2. Put your SSH key on the tablet:
   ```
   ssh-copy-id root@10.11.99.1
   ```
3. Create `.env` with your Anthropic API key:
   ```
   ANTHROPIC_API_KEY=your-key-here
   ```
4. Set `JOURNAL_NOTEBOOK` and `PLANNER_NOTEBOOK` in `server/sync.py` to your notebooks' names.
5. Create the `journal` command:
   ```
   cat > ~/.local/bin/journal <<EOF
   #!/bin/sh
   exec "$PWD/server/.venv/bin/python" "$PWD/server/journal.py" "\$@"
   EOF
   chmod +x ~/.local/bin/journal
   ```
