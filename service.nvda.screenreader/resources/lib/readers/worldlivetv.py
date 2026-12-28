"""The windows of the add-on World Live TV (plugin.video.wltvhelper), whose buttons are pictures without a label."""
import xbmcaddon

from ..kodi import info, ktr, tr
from ..textutil import clean
from .base import Reader
from .items import ListItem, position
from .strings import (ADD_LIST, ALL_GROUPS, CHOOSE_CONTENT, CHOOSE_GROUPS, MOVE_DOWN, MOVE_UP, PARTLY_SELECTED,
                      REFRESH_LIST, SELECTED)

ADDON = 'plugin.video.wltvhelper'
OK, CANCEL, DELETE, CLOSE = 186, 222, 117, 15067  # strings of Kodi
SELECT_LIST, SELECT_EPG, CUSTOMIZE = 30002, 30135, 30140  # strings of World Live TV


def addon_string(string_id):
    try:
        return clean(xbmcaddon.Addon(ADDON).getLocalizedString(string_id))
    except RuntimeError:
        return ''


class ListOrGroup(ListItem):
    """A row that says with a picture whether it is selected."""

    def _states(self):
        picture = self.get('Art(icon)').replace('\\', '/').rsplit('/', 1)[-1]
        selected = self.prop('selected') or picture.split('.')[0]
        return {'selected': [SELECTED], 'partial': [PARTLY_SELECTED]}.get(selected, [])

    def label(self):
        return super().label() if self.raw_label else tr(ADD_LIST)


class WorldLiveTvReader(Reader):
    def title(self):
        return 'World Live TV'

    def element(self, control_id):
        element = super().element(control_id)
        return ListOrGroup(control_id, self.folder(), self.skin) if isinstance(element, ListItem) else element


class ListMakerReader(WorldLiveTvReader):
    """Up and down on the buttons of a row change row, while the focus stays on the button."""
    LISTS, CONTENT, GROUPS = 100, 200, 300
    names = {
        99: lambda: ktr(CLOSE), 101: lambda: tr(MOVE_UP), 102: lambda: tr(MOVE_DOWN), 103: lambda: tr(CHOOSE_CONTENT),
        104: lambda: tr(ALL_GROUPS), 105: lambda: ktr(DELETE), 106: lambda: tr(REFRESH_LIST),
        201: lambda: tr(CHOOSE_GROUPS),
    }

    def element(self, control_id):
        element = super().element(control_id)
        row = self.CONTENT if control_id == 201 else self.LISTS if 101 <= control_id <= 106 else None
        if element and row:
            texts = clean(info('Container({}).ListItem.Label'.format(row))), position(row)
            element.value = ', '.join(text for text in texts if text)
        return element

    def place(self, element):
        if not isinstance(element, ListItem):
            return self._place, ''
        names = {self.LISTS: lambda: addon_string(CUSTOMIZE), self.CONTENT: lambda: addon_string(SELECT_LIST),
                 self.GROUPS: lambda: tr(CHOOSE_GROUPS)}
        return element.id, names[element.id]() if element.id in names else ''


class ListFormReader(WorldLiveTvReader):
    """Name and addresses of a list."""
    names = {22: lambda: addon_string(SELECT_LIST), 32: lambda: addon_string(SELECT_EPG),
             41: lambda: ktr(OK), 42: lambda: ktr(CANCEL)}


class ListModeReader(WorldLiveTvReader):
    names = {99: lambda: ktr(CLOSE)}


class ListSwitchReader(WorldLiveTvReader):
    def title(self):
        return addon_string(SELECT_LIST) or super().title()


READERS = {'listmaker.xml': ListMakerReader, 'compiledialog.xml': ListFormReader,
           'listmodeselection.xml': ListModeReader, 'listselection.xml': ListSwitchReader}


def reader_class(xmlfile):
    """The reader for a window of World Live TV, or None."""
    path = xmlfile.replace('\\', '/').lower()
    return READERS.get(path.rsplit('/', 1)[-1]) if ADDON in path else None
