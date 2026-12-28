"""The virtual keyboard and the numeric dialogs: keys under the focus, and an echo of what is typed."""
import re
import time

from ..kodi import cond, info, ktr, setting_bool, tr
from .base import Reader, control_text
from .controls import Control
from .secrets import looks_secret
from .strings import (CAPITAL, CAPS_LOCK, CHARACTER_DELETED, CHARACTER_TYPED, CURSOR_LEFT, CURSOR_RIGHT, DELETED,
                      EMPTY, HIDDEN, SUGGESTIONS, SYMBOL_NAMES)

SHIFT, SYMBOLS, BACKSPACE, SPACE = 20178, 20180, 20181, 20182
PAUSE = 1.0  # seconds without typing before the whole text is repeated


def character_name(character):
    """How to say one character, so that it is never silent or ambiguous."""
    if character in SYMBOL_NAMES:
        return tr(SYMBOL_NAMES[character])
    if character.isalpha() and character != character.lower():
        return tr(CAPITAL).format(character)
    return character


def difference(old, new):
    """(deleted, typed): the smallest piece of text that changed."""
    start = 0
    while start < min(len(old), len(new)) and old[start] == new[start]:
        start += 1
    end = 0
    while end < min(len(old), len(new)) - start and old[-1 - end] == new[-1 - end]:
        end += 1
    return old[start:len(old) - end], new[start:len(new) - end]


class TypingReader(Reader):
    """Announces the changes of the text returned by `text()`."""

    def __init__(self, window_id):
        super().__init__(window_id)
        self._text = None
        self._changed = 0  # time of a change after which the text has not been repeated yet

    def text(self):
        raise NotImplementedError

    def is_hidden(self):
        raise NotImplementedError

    def intro(self):
        self._text = self.text()
        if not self._text:
            return []
        return [tr(HIDDEN) if self.is_hidden() else self._text]

    def poll(self):
        text = self.text()
        if self._text is None:
            self._text = text
        if text != self._text:
            old, self._text, self._changed = self._text, text, time.time()
            return self.echo(old, text) if setting_bool('echo_characters') else []
        if self._changed and time.time() - self._changed >= PAUSE:
            self._changed = 0
            return [] if self.is_hidden() else [text or tr(EMPTY)]
        return []

    def echo(self, old, new):
        if self.is_hidden():
            return [tr(CHARACTER_TYPED if len(new) >= len(old) else CHARACTER_DELETED)]
        deleted, typed = difference(old, new)
        if typed:
            return [character_name(typed) if len(typed) == 1 else typed]
        return [tr(DELETED).format(character_name(deleted) if len(deleted) == 1 else deleted)]

    def item_details(self, control_id):
        return self.window_details()

    def window_details(self):
        text = self.text()
        return [self.title(), tr(EMPTY) if not text else tr(HIDDEN) if self.is_hidden() else text]


class KeyboardReader(TypingReader):
    EDIT, SHOW_PASSWORD, WORDS = 312, 310, 9010
    heading_ids = (311, 1)
    names = {
        302: lambda: ktr(SHIFT), 303: lambda: tr(CAPS_LOCK), 304: lambda: ktr(SYMBOLS), 32: lambda: ktr(SPACE),
        305: lambda: tr(CURSOR_LEFT), 306: lambda: tr(CURSOR_RIGHT), 8: lambda: ktr(BACKSPACE),
    }
    plain_buttons = frozenset((8, 32, 305, 306))

    def text(self):
        return info('Control.GetLabel({}).index(1)'.format(self.EDIT))

    def is_hidden(self):
        # Kodi shows this button only for hidden texts; skins without it leave only the heading to go by.
        return cond('Control.IsVisible({})'.format(self.SHOW_PASSWORD)) or looks_secret(self.heading())

    def element(self, control_id):
        if control_id == self.EDIT:
            return None
        element = super().element(control_id)
        if isinstance(element, Control) and len(element.text) == 1:
            element.label, element.kind = character_name(element.text), None
            element.key = (control_id, element.text)
        return element

    def place(self, element):
        return element.id == self.WORDS, tr(SUGGESTIONS) if element.id == self.WORDS else ''


class NumericReader(TypingReader):
    """Numbers, dates, times, addresses and PIN codes."""
    VALUE = 4
    heading_ids = (1,)
    names = {20: lambda: tr(CURSOR_LEFT), 22: lambda: tr(CURSOR_RIGHT), 23: lambda: ktr(BACKSPACE)}
    plain_buttons = frozenset((20, 22))
    DIGITS = range(10, 20)

    def text(self):
        return re.sub(r'\s+', '', control_text(self.VALUE)) or info('Control.GetLabel(4)').strip()

    def is_hidden(self):
        return '*' in self.text()

    def echo(self, old, new):
        """In dates and times the digits replace each other: say the whole value."""
        plain = (old + new).isdigit() or not new
        return super().echo(old, new) if plain or self.is_hidden() or '*' in old else [new]

    def element(self, control_id):
        element = super().element(control_id)
        if isinstance(element, Control) and control_id in self.DIGITS:
            element.kind = None
        return element
