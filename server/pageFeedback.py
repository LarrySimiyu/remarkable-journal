"""Step 5: send each new or changed page to Claude and save its feedback under data/feedback/."""

import base64
import shutil
import sys
import textwrap
from pathlib import Path

import anthropic
from anthropic.types.beta import BetaMessage
from dotenv import load_dotenv

from pageOrder import find_local_notebook_id
from pageTracker import mark_processed, open_database, pages_to_process
from processingIndicator import processing_indicator
from renderPages import render_page
from sync import DATA_DIR, JOURNAL_NOTEBOOK

# one place to swap the model
MODEL = "claude-opus-5-5"
# under data/ so feedback is never committed
FEEDBACK_DIR = DATA_DIR / "feedback"
# the API key lives in .env at the repo root, which git ignores
ENV_PATH = DATA_DIR.parent / ".env"

SYSTEM_PROMPT = """You are reading one handwritten page from someone's private journal and writing back to them about it.

Write the way a close friend who cares about them would after reading it: warm, honest, and on their side. Speak to them directly as "you".

Make it specific to this page and this person. Refer to the actual situations, people, worries and hopes they wrote about, and to how they put things. If a sentence could be sent to anyone, leave it out. Skip praise for journaling itself and skip stock advice.

Reflect before you advise. Say what you notice in what they wrote, including patterns or tensions they may not have named themselves, and ask one or two questions that would help them think further.

If the page shows anxiety, low mood, anger, overwhelm or another feeling that needs attention, name it gently and suggest two or three small, concrete things they could try, fitted to what they described. When the page does not call for suggestions, do not add any. Do not diagnose.

If they describe being in danger or thinking about harming themselves, say plainly that you are worried and encourage them to reach out today to someone they trust or to a crisis line.

They should finish reading with something worth thinking about or doing. Keep it under about 250 words, in plain paragraphs with no headings or bullet lists.

Do not transcribe the page. If part of it is unreadable, work from what you can read and say briefly which part you could not make out instead of guessing. If the whole page is blank or unreadable, say so in one sentence."""


# the prompt and the message are passed in, so the planner sends its page through this same call
def request_feedback(client: anthropic.Anthropic, png_path: Path, system_prompt: str, user_text: str) -> BetaMessage:
    image_data = base64.standard_b64encode(png_path.read_bytes()).decode("utf-8")
    try:
        return client.beta.messages.create(
            model=MODEL,
            # leaves room for the model's thinking as well as the short reply
            max_tokens=16000,
            # reading handwriting well matters more here than speed
            output_config={"effort": "high"},
            # if a safety filter declines the page, the API retries it on a fallback model
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            system=system_prompt,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": image_data}},
                        {"type": "text", "text": user_text},
                    ],
                }
            ],
        )
    except anthropic.AuthenticationError:
        sys.exit(f"Claude rejected the API key. Check ANTHROPIC_API_KEY in {ENV_PATH}")
    except anthropic.RateLimitError:
        sys.exit("Rate limited by the API. Run again in a minute, finished pages are skipped.")
    except anthropic.APIStatusError as error:
        sys.exit(f"API error {error.status_code}: {error.message}")
    except anthropic.APIConnectionError:
        sys.exit("Could not reach the API. Check the internet connection and run again.")


def feedback_text(response: BetaMessage) -> str:
    # anything other than end_turn means the reply was refused or cut off, so it must not be saved
    if response.stop_reason != "end_turn":
        sys.exit(f"Claude stopped early ({response.stop_reason}). Page not saved, it will be retried next run.")
    # the reply also holds thinking blocks, only the text blocks are the feedback
    return "".join(block.text for block in response.content if block.type == "text").strip()


def print_feedback(feedback_path: Path) -> None:
    # wrap to the terminal width so long paragraphs do not break in the middle of a word
    width = min(shutil.get_terminal_size().columns, 88)
    print()
    for line in feedback_path.read_text().splitlines():
        print(textwrap.fill(line, width))
    print()


# page_limit caps how many pages are sent this run, for a cheap first test
def main(page_limit: int | None = None) -> None:
    load_dotenv(ENV_PATH)
    api_client = anthropic.Anthropic()
    local_id = find_local_notebook_id(JOURNAL_NOTEBOOK)
    database = open_database()
    FEEDBACK_DIR.mkdir(exist_ok=True)
    waiting = pages_to_process(database, local_id)[:page_limit]
    if not waiting:
        print("No new or changed journal pages.")
    for page_number, page in waiting:
        # render before the indicator starts, so anything the renderer prints does not land on its line
        png_path = render_page(local_id, page["id"])
        with processing_indicator(f"Processing page {page_number}"):
            reply = request_feedback(api_client, png_path, SYSTEM_PROMPT, f"This is page {page_number} of my journal.")
        # the short id keeps files apart if page numbers shift after a page is inserted
        feedback_path = FEEDBACK_DIR / f"page-{page_number:02d}-{page['id'][:8]}.md"
        feedback_path.write_text(f"# Page {page_number}\n\n{feedback_text(reply)}\n")
        # mark only once the feedback is on disk, so a failed page is retried next run
        mark_processed(database, local_id, page["id"])
        print_feedback(feedback_path)
        print(f"Saved {feedback_path}  ({reply.usage.input_tokens} tokens in, {reply.usage.output_tokens} out)")
    database.close()


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else None)
