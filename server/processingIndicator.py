"""Blinking "processing" line shown in the terminal while a slow step runs."""

import sys
import threading
from collections.abc import Iterator
from contextlib import contextmanager

BLINK_SECONDS = 0.5


# show a blinking line in the terminal while the wrapped code runs
@contextmanager
def processing_indicator(message: str) -> Iterator[None]:
    if not sys.stdout.isatty():
        print(message)
        yield
        return

    finished = threading.Event()

    # redraw the line until the work is finished
    def blink() -> None:
        emoji_on = True
        while True:
            sys.stdout.write(f"\r{'📓' if emoji_on else '  '} {message}")
            sys.stdout.flush()
            emoji_on = not emoji_on
            if finished.wait(BLINK_SECONDS):
                return

    blinker = threading.Thread(target=blink, daemon=True)
    blinker.start()
    try:
        yield
    finally:
        finished.set()
        blinker.join()
        # erase the indicator line
        sys.stdout.write("\r\033[K")
        sys.stdout.flush()
