"""Describes the focused control when it is not a list: button, check box, edit field, slider..."""
import re

import xbmc
import xbmcgui

from ..kodi import info, tr
from ..textutil import clean
from . import secrets
from .strings import (BUTTON, CATEGORY, CHECKBOX, CHECKED, EDIT, EMPTY, HIDDEN, NOT_CHECKED, SCROLLBAR, SLIDER,
                      SPINNER)

# Kodi creates the controls of settings windows on the fly, with these negative ids.
FIRST_CATEGORY, FIRST_SETTING = -200, -180
SETTLING_TIME = 40  # ms

_KINDS = {'ControlButton': BUTTON, 'ControlRadioButton': CHECKBOX, 'ControlEdit': EDIT, 'ControlSlider': SLIDER}
_SKIN_KINDS = {
    'button': BUTTON, 'togglebutton': BUTTON, 'colorbutton': BUTTON, 'radiobutton': CHECKBOX, 'edit': EDIT,
    'slider': SLIDER, 'sliderex': SLIDER, 'spincontrol': SPINNER, 'spincontrolex': SPINNER, 'scrollbar': SCROLLBAR,
}
_CHECK_MARK = re.compile(r'\s*\((\*| )\)$')
_IN_PARENTHESES = re.compile(r'^(.*\S)\s*\(([^()]*)\)$')
_IN_BRACKETS = re.compile(r'^(.*\S)\s*\[(\d+)\]$')
_AMOUNT = r'-?\d[\d.,:]*(?:\s?[^\d\s]{1,6}){0,2}'
_WITH_AMOUNT = re.compile(r'^(.*?\S)\s+(%s(?:\s\S+\s%s)?)$' % (_AMOUNT, _AMOUNT))
_ONLY_AMOUNT = re.compile(r'^%s$' % _AMOUNT)
_PAGES = re.compile(r'^\d+/\d+$')


def strip_brackets(text):
    """Kodi writes folders as '[Name]' and types as '[Type] Name'."""
    text = clean(text)
    if text.startswith('[') and text.endswith(']') and text.count('[') == 1:
        return text[1:-1].strip()
    return re.sub(r'^\[([^\[\]]+)\]\s*(?=\S)', r'\1: ', text)


class Control:
    """A snapshot of the focused control. `name` replaces the label; with `plain_button`, a radio button
    is only a button with two pictures, whose state means nothing. `last` is the previous snapshot.

    Careful: the object returned by getControl() crashes Kodi if it is used after its Window object is gone, or
    while the window closes. It is therefore used once when the focus moves, and only in settings windows
    or with `asks_value`, where nothing else gives the value."""

    def __init__(self, window_id, control_id, skin=None, name='', plain_button=False, asks_value=False, last=None):
        self.window_id, self.id, self._skin = window_id, control_id, skin
        self.text = clean(info('System.CurrentControl'))
        self.label, self.value = self.text, ''
        self.was_read = True
        self._asks_value = asks_value or control_id < 0
        self.is_setting = FIRST_SETTING <= control_id < 0
        self.is_category = FIRST_CATEGORY <= control_id < FIRST_SETTING
        self._last = last if isinstance(last, Control) and last.id == control_id else None
        self.kind = self._find_kind()
        self._read(plain_button)
        self.label = name or self._tidy(self.label)
        self.key = (control_id, self.label)
        self._last = None

    def role(self):
        return tr(self.kind) if self.kind else ''

    def _find_kind(self):
        if self.is_category:
            return CATEGORY
        if _PAGES.match(self.text):
            return SCROLLBAR
        kind = _SKIN_KINDS.get(self._skin.control_type(self.id)) if self._skin and self.id > 0 else None
        if kind:
            return kind
        if _CHECK_MARK.search(self.text):
            return CHECKBOX
        if self._last and (self._last.text == self.text or self._last.kind in (SPINNER, SLIDER)):
            return self._last.kind
        kind = self._kodi_kind()
        if kind is None:
            kind = SPINNER if _IN_PARENTHESES.match(self.text) else SLIDER if _WITH_AMOUNT.match(self.text) else None
        return kind

    def _kodi_kind(self):
        """Kind according to Kodi, which supports only some types."""
        try:
            window = xbmcgui.Window(self.window_id)
            return _KINDS.get(type(window.getControl(self.id)).__name__)
        except (RuntimeError, TypeError, AttributeError):
            return None

    def _read(self, plain_button):
        if self.kind == SCROLLBAR:
            self.label, self.value = '', self.text.replace('/', ' / ')
        elif self.kind == CHECKBOX:
            self._read_checkbox(plain_button)
        elif self.kind == BUTTON:
            self._read_button()
        elif self.kind == EDIT:
            self._read_edit()
        elif self.kind == SPINNER:
            match = _IN_PARENTHESES.match(self.text)
            if match:
                self.label, self.value = match.groups()
        elif self.kind == SLIDER:
            self._split_amount()

    def _read_checkbox(self, plain_button):
        mark = _CHECK_MARK.search(self.text)
        self.label = _CHECK_MARK.sub('', self.text)
        if plain_button:
            self.kind = BUTTON
        elif mark:
            self.value = tr(CHECKED if mark.group(1) == '*' else NOT_CHECKED)

    def _read_button(self):
        if self._asks_value:
            self.value = self._ask_once('getLabel2')
        elif self._skin:
            self.value = self._skin.control_value(self.id)
        self._split_brackets()

    def _read_edit(self):
        if self.id > 0:
            text = info('Control.GetLabel({}).index(1)'.format(self.id))
        else:
            text = self._ask_once('getText')
        if self._last and text == self._last.value or not self.was_read:
            self.value = text
        elif not text:
            self.value = tr(EMPTY)
        else:
            self.value = tr(HIDDEN) if secrets.is_secret(self.label) else clean(text)

    def _ask_once(self, method):
        """A choice made in a dialog reopens the window for the service, so the value cannot get old here."""
        if self._last and self._last.was_read:
            return self._last.value
        self.was_read = False
        # While a window opens or closes, ids and texts disagree for a moment: touch nothing until they settle.
        if not self._is_settled():
            return ''
        xbmc.sleep(SETTLING_TIME)
        if not self._is_settled():
            return ''
        try:
            window = xbmcgui.Window(self.window_id)  # must outlive the control, or Kodi crashes
            control = window.getControl(self.id)
            text = clean(getattr(control, method)())
        except (RuntimeError, TypeError, AttributeError):
            return ''
        self.was_read = True
        return text

    def _is_settled(self):
        return (self.window_id in (xbmcgui.getCurrentWindowDialogId(), xbmcgui.getCurrentWindowId())
                and info('System.CurrentControlID') == str(self.id)
                and clean(info('System.CurrentControl')) == self.text)

    def _split_amount(self):
        match = _WITH_AMOUNT.match(self.text)
        if match:
            self.label, self.value = match.groups()
        elif _ONLY_AMOUNT.match(self.text):
            self.label, self.value = '', self.text

    def _split_brackets(self):
        """'Genre [3]' in the filter dialog: three choices are available."""
        match = _IN_BRACKETS.match(self.text)
        if match and self.value in ('', match.group(2)):
            self.label, self.value = match.groups()

    def _tidy(self, label):
        label = strip_brackets(label)
        if self.id < 0:
            label = re.sub(r'^-\s+', '', label)  # Kodi marks dependent settings this way
        return label.rstrip(':').rstrip()
