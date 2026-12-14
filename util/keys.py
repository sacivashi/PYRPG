"""Reading the keyboard directly (v1.1.5): passcodes typed as stars, and "was a key pressed?" for
skipping animations.

Both only work in a real Windows console (msvcrt). Anywhere else (tests, pipes, other systems)
read_secret() is a plain input() and key_pressed() is always False, so nothing waits on a key
that can't be read.
"""
import sys

try:
    import msvcrt
except ImportError:  # not Windows
    msvcrt = None


def _live():
    try:
        return msvcrt is not None and sys.stdin.isatty()
    except (AttributeError, ValueError):
        return False


def read_secret(prompt=""):
    """Like input(), but each typed character shows as a *. Backspace works; Enter finishes."""
    if not _live():
        return input(prompt)
    sys.stdout.write(prompt)
    sys.stdout.flush()
    typed = []
    while True:
        char = msvcrt.getwch()
        if char in ("\r", "\n"):
            sys.stdout.write("\n")
            sys.stdout.flush()
            return "".join(typed)
        if char == "\x03":  # Ctrl+C
            raise KeyboardInterrupt
        if char in ("\x00", "\xe0"):  # arrows and other special keys come as two characters
            msvcrt.getwch()
            continue
        if char == "\b":
            if typed:
                typed.pop()
                sys.stdout.write("\b \b")
        else:
            typed.append(char)
            sys.stdout.write("*")
        sys.stdout.flush()


def key_pressed():
    """True (and the key is used up) if a key was pressed since the last look"""
    if not _live() or not msvcrt.kbhit():
        return False
    while msvcrt.kbhit():
        msvcrt.getwch()
    return True
