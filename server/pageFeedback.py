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

MODEL = "claude-opus-5-5"
FEEDBACK_DIR = DATA_DIR / "feedback"
ENV_PATH = DATA_DIR.parent / ".env"

SYSTEM_PROMPT = """You are reading one handwritten page from someone's private journal and writing back to them about it.

Write the way a close friend who cares about them would after reading it: warm, honest, and on their side. Speak to them directly as "you".

Make it specific to this page and this person. Refer to the actual situations, people, worries and hopes they wrote about, and to how they put things. If a sentence could be sent to anyone, leave it out. Skip praise for journaling itself and skip stock advice.

Reflect before you advise. Say what you notice in what they wrote, including patterns or tensions they may not have named themselves, and ask one or two questions that would help them think further.

If the page shows anxiety, low mood, anger, overwhelm or another feeling that needs attention, name it gently and suggest two or three small, concrete things they could try, fitted to what they described. When the page does not call for suggestions, do not add any. Do not diagnose.

If they describe being in danger or thinking about harming themselves, say plainly that you are worried and encourage them to reach out today to someone they trust or to a crisis line.

They should finish reading with something worth thinking about or doing. Keep it under about 250 words, in plain paragraphs with no headings or bullet lists.

Do not transcribe the page. If part of it is unreadable, work from what you can read and say briefly which part you could not make out instead of guessing. If the whole page is blank or unreadable, say so in one sentence."""


# send one page image to Claude with the given prompt and return the reply
def request_feedback(client: anthropic.Anthropic, png_path: Path, system_prompt: str, user_text: str) -> BetaMessage:
    image_data = base64.standard_b64encode(png_path.read_bytes()).decode("utf-8")
    try:
        return client.beta.messages.create(
            model=MODEL,
            max_tokens=16000,
            output_config={"effort": "high"},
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


# return the reply's text, or stop if the reply was refused or cut off
def feedback_text(response: BetaMessage) -> str:
    if response.stop_reason != "end_turn":
        sys.exit(f"Claude stopped early ({response.stop_reason}). Page not saved, it will be retried next run.")
    return "".join(block.text for block in response.content if block.type == "text").strip()


# print a saved file wrapped to the terminal width
def print_feedback(feedback_path: Path) -> None:
    width = min(shutil.get_terminal_size().columns, 88)
    print()
    for line in feedback_path.read_text().splitlines():
        print(textwrap.fill(line, width))
    print()


# get and save feedback for each new or changed journal page, up to page_limit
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
        png_path = render_page(local_id, page["id"])
        with processing_indicator(f"Processing page {page_number}"):
            reply = request_feedback(api_client, png_path, SYSTEM_PROMPT, f"This is page {page_number} of my journal.")
        feedback_path = FEEDBACK_DIR / f"page-{page_number:02d}-{page['id'][:8]}.md"
        feedback_path.write_text(f"# Page {page_number}\n\n{feedback_text(reply)}\n")
        mark_processed(database, local_id, page["id"])
        print_feedback(feedback_path)
        print(f"Saved {feedback_path}  ({reply.usage.input_tokens} tokens in, {reply.usage.output_tokens} out)")
    database.close()


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else None)
