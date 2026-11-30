# reMarkable Journal

Reads a handwritten journal off a reMarkable tablet and gets feedback on each page from Claude, written like a caring friend. It also reads the newest page of a daily planner notebook and lists the tasks that are not done, ready to copy onto the next day.

## Use

Plug the tablet in by USB, wake it, and run:

```
journal
```

It copies your journal and planner to the Mac, sends any new or edited journal pages to Claude, and prints the feedback. Then it reads the newest planner page and lists every task that is not crossed out, X'd or checked. Pages that haven't changed are not sent again; for the planner, the saved list is shown instead. Each page sent costs a few cents. The journal and the planner run independently: if one fails, its error is shown and the other still runs. If the planner can't be copied off the tablet, the last saved list is shown with a note that it may be out of date.

It also texts the result to your phone through the Mac's Messages app: one message for each journal page read in that run, and one with the newest planner list, which is sent every time whether it changed or not. For this, Messages on the Mac must be signed in to iMessage, and `.env` needs your number:

```
JOURNAL_TEXT_TO=+15551234567
```

To skip the texts, run `journal --no-text`. To send a test text, run `server/.venv/bin/python server/textMessage.py`.

To reread saved feedback (no tablet needed):

```
journal read      # latest page
journal read 5    # page 5
```

## Run it by itself each morning

Leave the tablet plugged in and awake (turn off auto sleep in the tablet's settings). The Mac wakes itself at 8:00, and between 8:00 and 10:00 it looks for the tablet every 5 minutes. The first time the tablet answers, it runs `journal` once and saves what was printed to `data/scheduledRuns/`. A run that fails is tried again at the next check, up to 3 times a day.

It then texts the result the same way `journal` does. If part of the run still failed on the last try, a final message says which part.

Install the schedule once, and again after changing the window in `server/scheduledRun.py`:

```
server/.venv/bin/python server/installSchedule.py
```

To run it right now, ignoring the window and whether today's run already happened:

```
server/.venv/bin/python server/scheduledRun.py --force
```

macOS gives the schedule its own permissions (the Desktop folder, controlling Messages), separate from the terminal's. So after installing, force one run through the schedule itself while you are at the Mac, and allow anything macOS asks for:

```
touch data/scheduledRuns/forceNext
launchctl kickstart gui/$(id -u)/local.remarkableJournal.scheduledRun
```

Each check writes one line to `~/Library/Logs/remarkableJournal.log`. To remove the schedule:

```
launchctl bootout gui/$(id -u)/local.remarkableJournal.scheduledRun
rm ~/Library/LaunchAgents/local.remarkableJournal.scheduledRun.plist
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
