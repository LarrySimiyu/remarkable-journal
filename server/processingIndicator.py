"""Blinking "processing" line shown in the terminal while a slow step runs."""

import sys
import threading
from collections.abc import Iterator
from contextlib import contextmanager

BLINK_SECONDS = 0.5


@contextmanager
def processing_indicator(message: str) -> Iterator[None]:
    # piped or logged output has no line to redraw, so print the message once and skip the animation
    if not sys.stdout.isatty():
        print(message)
        yield
        return

    finished = threading.Event()

    def blink() -> None:
        emoji_on = True
        while True:
            # \r jumps back to the start of the line so each frame overwrites the one before
            sys.stdout.write(f"\r{'📓' if emoji_on else '  '} {message}")
            sys.stdout.flush()
            emoji_on = not emoji_on
            # wait() is the blink timer, and it returns True the moment the work is finished
            if finished.wait(BLINK_SECONDS):
                return

    # the animation needs its own thread because the main one is blocked waiting on the slow step
    blinker = threading.Thread(target=blink, daemon=True)
    blinker.start()
    try:
        yield
    finally:
        finished.set()
        blinker.join()
        # \033[K erases the line so the indicator leaves nothing behind
        sys.stdout.write("\r\033[K")
        sys.stdout.flush()
