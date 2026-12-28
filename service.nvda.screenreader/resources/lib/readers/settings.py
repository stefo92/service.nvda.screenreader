"""Settings windows and every dialog that Kodi builds with the same machinery, add-on settings included."""
import xbmc

from ..kodi import tr
from ..textutil import clean
from .base import Reader, control_text
from .controls import Control
from .items import position
from .strings import SETTINGS_LEVEL

CATEGORIES, SETTINGS, HELP, LEVEL = 3, 5, 6, 20
HELP_DELAY = 40  # ms: the help text follows the focus one frame later


class SettingsReader(Reader):
    names = {LEVEL: lambda: tr(SETTINGS_LEVEL)}
    plain_buttons = frozenset((LEVEL,))
    heading_ids = (2,)
    _help = None

    def element(self, control_id):
        element = super().element(control_id)
        if control_id == LEVEL and isinstance(element, Control):
            element.value = clean(element.text).replace('( )', '').replace('(*)', '').strip()
        return element

    def description(self, element):
        if not isinstance(element, Control) or element.id > 0:
            return super().description(element)
        text = control_text(HELP)
        if text and text == self._help:
            xbmc.sleep(HELP_DELAY)
            text = control_text(HELP)
        self._help = text
        return text if text.lower() != element.label.lower() else ''

    def position(self, element):
        if isinstance(element, Control) and element.id < 0:
            return position(CATEGORIES if element.is_category else SETTINGS)
        return super().position(element)


class SkinSettingsReader(SettingsReader):
    """Settings of the skin: ordinary controls, but the same help text."""

    def heading(self):
        return ''

    def description(self, element):
        return control_text(HELP) if isinstance(element, Control) else super().description(element)
