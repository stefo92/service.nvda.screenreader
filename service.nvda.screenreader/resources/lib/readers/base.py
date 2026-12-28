"""The generic reader: enough for any window made of ordinary buttons and lists, of any skin or add-on."""
import xbmcgui

from .. import skinxml
from ..kodi import info, setting_bool, tr
from ..textutil import clean, unique
from . import details
from .controls import Control
from .focus import Focus
from .items import OPPOSITES, ListItem, is_container
from .strings import UNNAMED

FIRST_DIALOG, FIRST_ADDON_WINDOW = 10099, 13000
FIRST_ADDON_CONTROL = 3000  # ids that Kodi gives to controls created by an add-on
ADDON_LABELS = ('ControlLabel', 'ControlFadeLabel', 'ControlTextBox')
MAX_WAITS = 5
HEADING_TYPES = (None, 'label', 'fadelabel', 'textbox')


def control_text(control_id):
    """Text of a label or text box of the active window."""
    return clean(info('Control.GetLabel({})'.format(control_id)))


class Reader:
    # Controls whose text is the heading of the window; the first one that has a text wins.
    heading_ids = (1, 2)
    # Names for controls that have only a picture: {control id: function returning the name}.
    names = {}
    # Invisible buttons that pass the focus on to something else.
    redirectors = frozenset()
    # Buttons whose value is set by Kodi's code, not by the skin (see Control before using it).
    asks_values = False
    # Radio buttons that only use their two states to change picture (or all those of the window).
    plain_buttons = frozenset()
    only_plain_buttons = False
    check_boxes = frozenset()  # the exceptions, when only_plain_buttons is set

    def __init__(self, window_id):
        self.window_id = window_id
        self._skin = None
        self._focus = None
        self._control = None  # the last one read
        self._waits = 0
        self._place = None
        self._seen_states = []

    @property
    def skin(self):
        """The window as defined by the skin, or None."""
        if self._skin is None:
            self._skin = skinxml.get_window(info('Window.Property(xmlfile)')) or False
        return self._skin or None

    # The interface used by the service -----------------------------------------------------------

    def title(self):
        # For the windows of add-ons Kodi gives a meaningless name.
        name = clean(info('System.CurrentWindow')) if self.window_id < FIRST_ADDON_WINDOW else ''
        texts = (text for text in self.window_texts() if any(c.isalpha() for c in text))
        return self.heading() or name or next(texts, '')

    def intro(self):
        return []

    def focus(self, control_id):
        element = self.element(control_id) if control_id else None
        if element is None or self._has_moved(control_id):
            return None
        if self._focus and self._focus.key == element.key:
            value = self._value(element)
            if value == self._focus.value:
                return self._focus
            # The focus can move while its texts are being read: make sure that the change is real.
            element = self.element(control_id)
            if element is None or self._has_moved(control_id):
                return None
        if self._focus is None or self._focus.key != element.key:
            before = self._focus, self._place
            self._focus = self._describe(element)
            now = self.element(control_id) if isinstance(element, ListItem) else element
            if now is None or now.key != element.key:
                # A mixture of two items, or a list being refilled: forget it, the next check reads the new one.
                self._focus, self._place = before
                return None
        last = self._focus
        self._focus = Focus(last.label, last.role, self._value(element), last.description, last.position, last.key)
        return self._focus

    def poll(self):
        return []

    def item_details(self, control_id):
        if is_container(control_id):
            prefix = 'Container({}).ListItem.'.format(control_id)
            texts = details.item_texts(prefix)
            return texts if len(texts) > 1 or not self.skin else unique(texts + self.skin.item_texts(control_id))
        element = self.element(control_id) if control_id else None
        return [self.description(element)] if element and self.description(element) else []

    def window_details(self):
        return unique([self.title()] + self.window_texts())

    # What the readers of specific windows change ---------------------------------------------------

    def heading(self):
        if self.window_id < FIRST_DIALOG:  # in full windows the same ids can be anything
            return ''
        for control_id in self.heading_ids:
            if not self.skin or self.skin.control_type(control_id) in HEADING_TYPES:
                text = control_text(control_id)
                if text:
                    return text
        return ''

    def element(self, control_id):
        """The Control or ListItem that has the focus, or None to stay silent."""
        if control_id in self.redirectors:
            return None
        if is_container(control_id):
            return ListItem(control_id, self.folder(), self.skin)
        name = self.names[control_id]() if control_id in self.names else ''
        control = Control(self.window_id, control_id, self.skin, name,
                          self.is_plain_button(control_id), self.asks_values, self._control)
        self._control = control
        if not control.label:
            control.label = self.missing_label(control)
        return control if control.label or control.value else None

    def is_plain_button(self, control_id):
        return control_id in self.plain_buttons or self.only_plain_buttons and control_id not in self.check_boxes

    def folder(self):
        """Path shown by the lists of the window: lists of different folders are different places."""
        return ''

    def missing_label(self, control):
        label = self.skin.control_label(control.id) if self.skin else ''
        return label or ('' if control.value or not control.kind else tr(UNNAMED))

    def place(self, element):
        """(identity, name) of the part of the window where the element is; the name is spoken on entering it."""
        return None, ''

    def description(self, element):
        return element.description() if isinstance(element, ListItem) else ''

    def position(self, element):
        return element.position() if isinstance(element, ListItem) else ''

    def window_texts(self):
        if self.skin:
            return self.skin.texts()
        return self._addon_texts() if self.window_id >= FIRST_ADDON_WINDOW else []

    def _addon_texts(self):
        """Labels of a window that an add-on has built by itself."""
        window = xbmcgui.Window(self.window_id)
        texts = []
        for control_id in range(FIRST_ADDON_CONTROL, FIRST_ADDON_CONTROL + 100):
            text = control_text(control_id)
            try:
                if text and type(window.getControl(control_id)).__name__ in ADDON_LABELS:
                    texts.append(text)
            except RuntimeError:
                continue
        return unique(texts)

    # -----------------------------------------------------------------------------------------------

    def _has_moved(self, control_id):
        """The focus has left control_id since the service asked for it: the texts just read may be those of
        another control, so wait for the next check. Not for ever, should some window always disagree."""
        moved = info('System.CurrentControlID') not in ('', str(control_id))
        self._waits = self._waits + 1 if moved else 0
        return 0 < self._waits <= MAX_WAITS

    def _describe(self, element):
        self._seen_states = []
        label = element.label() if isinstance(element, ListItem) else element.label
        place, name = self.place(element)
        if place != self._place:
            self._place = place
            if name and name.lower() != label.lower():
                label = '{}, {}'.format(name, label)
        return Focus(
            label=label,
            role=element.role() if setting_bool('speak_roles') else '',
            description=self.description(element) if setting_bool('speak_descriptions') else '',
            position=self.position(element) if setting_bool('speak_position') else '',
            key=element.key)

    def _value(self, element):
        if not isinstance(element, ListItem):
            return element.value
        seen = self._seen_states + [state for state in element.states if state not in self._seen_states]
        if self._focus.key == element.key:
            self._seen_states = seen
        gone = [OPPOSITES[state] for state in seen if state in OPPOSITES and state not in element.states]
        return ', '.join(tr(state) for state in element.states + gone)
