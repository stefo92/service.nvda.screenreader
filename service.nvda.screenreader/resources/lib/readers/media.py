"""Home, and the windows that browse media, add-ons, files and live TV."""
from ..kodi import cond, info, ktr, tr
from ..textutil import clean
from .base import Reader, control_text
from .items import LIVE_TV_PATH, ListItem
from .strings import FULLSCREEN, LEFT_PANE, MAIN_MENU, NEXT, OPTIONS, PAUSE, PLAY, RIGHT_PANE, STOP

SIDE_MENU = 9000
# Library folders have names such as 'Titles', which say little without the name of the section.
SECTIONS = (('videodb://movies/', 342), ('videodb://tvshows/', 20343), ('videodb://musicvideos/', 20389))


def play_or_pause():
    return tr(PLAY if cond('Player.Paused') else PAUSE)


def string(string_id):
    return lambda: ktr(string_id)


def own_string(string_id):
    return lambda: tr(string_id)


class HomeReader(Reader):
    MENU = 9000
    redirectors = frozenset((20000, 20001))
    only_plain_buttons = True

    def place(self, element):
        if not isinstance(element, ListItem):
            return 'buttons', ''
        if element.id == self.MENU:
            return element.id, '' if self._place is None else tr(MAIN_MENU)
        # Estuary gives this id to the heading of each list.
        return element.id, control_text('{}666'.format(element.id))


class MediaReader(Reader):
    names = {
        14101: play_or_pause, 14102: own_string(STOP), 14104: own_string(NEXT), 14105: own_string(FULLSCREEN),
    }
    plain_buttons = frozenset((14101,))

    def folder(self):
        return info('Container.FolderPath')

    def place(self, element):
        if isinstance(element, ListItem):
            return self.folder(), self.folder_name()
        if cond('ControlGroup({}).HasFocus(0)'.format(SIDE_MENU)):
            return SIDE_MENU, tr(OPTIONS)
        return 'buttons', ''

    def folder_name(self):
        name = clean(info('Container.FolderName') or info('Container.PluginName'))
        section = next((ktr(string_id) for path, string_id in SECTIONS if self.folder().startswith(path)), '')
        return ', '.join(text for text in (section if section != name else '', name) if text)


class FileManagerReader(Reader):
    LISTS = {20: LEFT_PANE, 21: RIGHT_PANE}

    def folder(self):
        return ' '.join(info('Container({}).FolderPath'.format(container)) for container in self.LISTS)

    def place(self, element):
        if element.id not in self.LISTS:
            return 'buttons', ''
        return element.id, tr(self.LISTS[element.id])


class LiveTvReader(MediaReader):
    names = dict(MediaReader.names)
    names.update({
        100: string(19019), 101: string(19069), 102: string(19017), 103: string(19040), 104: string(19138),
        105: string(137),
    })
    plain_buttons = MediaReader.plain_buttons | frozenset(range(100, 106))

    # Dialogs over the video: Container.FolderPath is that of the window below.
    dialogs = {10608: 'pvr://channels/', 10609: 'pvr://guide/'}

    def folder(self):
        path = self.dialogs.get(self.window_id) or super().folder()
        return path if path.startswith(LIVE_TV_PATH) else LIVE_TV_PATH + path

    def folder_name(self):
        return '' if self.window_id in self.dialogs else super().folder_name()


class GuideControlsReader(Reader):
    """Buttons that move around the guide; they have no label."""
    names = {
        600: string(19063), 601: string(19317), 602: string(19070), 603: string(19318), 604: string(19064),
        605: string(19288), 70040: string(19322), 70041: string(19323), 70042: string(19324), 70043: string(19319),
        70044: string(19320), 70045: string(19321),
    }
    plain_buttons = frozenset(names)
