"""read_secret() as it runs in a real console, with the keyboard scripted"""
import types

import pytest

from util import keys


@pytest.fixture
def typing(monkeypatch):
    def type_in(text):
        pressed = iter(text)
        monkeypatch.setattr(keys, "msvcrt", types.SimpleNamespace(getwch=lambda: next(pressed)))
        monkeypatch.setattr(keys, "_live", lambda: True)
        return keys.read_secret("> ")
    return type_in


@pytest.mark.parametrize("pressed", [
    "Cat 12\r",
    "Catx\b 12\r",          # backspace
    "\bCat 12\r",           # backspace with nothing typed
    "Cat\xe0K 12\r",        # an arrow key
    "Cat\x00; 12\r",        # F1
    "wrong\x7fCat 12\r",    # Ctrl+Backspace clears it all
    "\x1bCat\t 12\x16\r",  # Esc, Tab, Ctrl+V
])
def test_only_what_was_typed_counts(typing, pressed):
    assert typing(pressed) == "Cat 12"


def test_shows_one_star_per_character(typing, capsys):
    typing("\x1bCat\t\r")
    assert capsys.readouterr().out == "> ***\n"


def test_other_alphabets_work(typing):
    assert typing("\u05d1\u05e9\u05d0\r") == "\u05d1\u05e9\u05d0"


def test_ctrl_c_still_quits(typing):
    with pytest.raises(KeyboardInterrupt):
        typing("Ca\x03")
