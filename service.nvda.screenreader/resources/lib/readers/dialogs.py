"""Dialogs: confirmations, progress, texts, information about a title, subtitles, weather..."""
import time

from ..kodi import cond, info, ktr, setting_bool, tr
from ..textutil import clean, unique
from . import details
from .base import Reader, control_text
from .controls import Control
from .items import ListItem, position
from .strings import IMPAIRED, INFORMATION, LOADING, PERCENT, SLIDER, STARS, SWITCH_PROFILE, SYNCED, TIMES


class MessageReader(Reader):
    """OK and yes/no dialogs: heading, message, buttons."""
    MESSAGE = 9
    LINES = (2, 3, 4)  # where older skins put it

    def intro(self):
        message = control_text(self.MESSAGE)
        return [message] if message else unique(control_text(line) for line in self.LINES)


class ProgressReader(MessageReader):
    STEP = 10  # percent
    INTERVAL = 2.0  # seconds between two messages, which can change many times a second

    def __init__(self, window_id):
        super().__init__(window_id)
        self._message = ''
        self._step = 0
        self._time = time.time()

    def intro(self):
        texts = super().intro()
        self._message = texts[0] if texts else ''
        return texts

    def poll(self):
        if not setting_bool('speak_progress') or time.time() - self._time < self.INTERVAL:
            return []
        texts = []
        message = control_text(self.MESSAGE)
        if message and message != self._message:
            self._message = message
            texts.append(message)
        percent = info('System.Progressbar')
        step = int(percent) // self.STEP if percent.isdigit() else 0
        if step != self._step and cond('Control.IsVisible(20)'):
            self._step = step
            if step:
                texts.append(tr(PERCENT).format(percent))
        if texts:
            self._time = time.time()
        return texts


class BusyReader(Reader):
    """Shown for a moment by most actions: worth mentioning only when it lasts."""
    DELAY, REPEAT = 1.5, 10

    def __init__(self, window_id):
        super().__init__(window_id)
        self._next = time.time() + self.DELAY

    def title(self):
        return ''

    def element(self, control_id):
        return None

    def poll(self):
        if time.time() < self._next or not setting_bool('speak_progress'):
            return []
        self._next = time.time() + self.REPEAT
        return [tr(LOADING)]


class TextViewerReader(Reader):
    """The text is spoken at once; the only control just scrolls it."""
    TEXT = 5

    def __init__(self, window_id):
        super().__init__(window_id)
        self._text = ''

    def intro(self):
        self._text = control_text(self.TEXT)
        return [self._text] if self._text else self.window_texts()

    def element(self, control_id):
        element = super().element(control_id)
        return element if isinstance(element, ListItem) or getattr(element, 'text', '') else None

    def poll(self):
        """Some add-ons fill the text in after opening the window."""
        text = control_text(self.TEXT)
        if not text or text == self._text:
            return []
        self._text = text
        return [text]

    def missing_label(self, control):
        return ''

    def window_details(self):
        return unique([self.title(), control_text(self.TEXT)] + self.window_texts())


class ContextMenuReader(Reader):
    BUTTONS = 996

    def heading(self):
        return ''

    def element(self, control_id):
        element = super().element(control_id)
        if isinstance(element, Control):
            element.kind = None  # obviously a list of commands
        return element

    def position(self, element):
        return position(self.BUTTONS)


class InfoReader(Reader):
    """Information about a film, a song, an add-on... : the facts come first, then the buttons."""
    AUTO_UPDATE = 13  # in the information about an add-on
    only_plain_buttons = True
    check_boxes = frozenset((AUTO_UPDATE,))

    def title(self):
        name = clean(info('ListItem.Title') or info('ListItem.Label'))
        return tr(INFORMATION).format(name) if name else super().title()

    def intro(self):
        return self.facts()

    def facts(self):
        name = clean(info('ListItem.Title') or info('ListItem.Label'))
        return [text for text in details.item_texts() if text != name]

    def window_details(self):
        return unique([self.title()] + self.facts() + self.window_texts())


class PlayingInfoReader(Reader):
    """The information shown over the video: what is playing and, on live TV, what comes next."""
    NEXT = 19031

    def intro(self):
        def get(name):
            return clean(info('VideoPlayer.' + name))

        texts = [get('ChannelName'), get('TVShowTitle'), get('Title'), get('EpisodeName'), get('Year')]
        if get('ChannelName'):
            texts.append(self.hours(get('StartTime'), get('EndTime')))
        texts.append(get('Plot'))
        if get('NextTitle'):
            following = [get('NextTitle'), self.hours(get('NextStartTime'), get('NextEndTime'))]
            texts.append('{}: {}'.format(ktr(self.NEXT), ', '.join(text for text in following if text)))
        return unique(texts)

    @staticmethod
    def hours(start, end):
        return tr(TIMES).format(start, end) if start and end else start

    def focus(self, control_id):
        return None  # only an invisible button

    def item_details(self, control_id):
        return self.intro()

    def window_details(self):
        return unique([self.title()] + self.intro())


class ProgrammeInfoReader(InfoReader):
    """A programme of the TV guide, or a recording."""
    names = {61: lambda: ktr(207)}  # button without label over the plot


class VideoInfoReader(InfoReader):
    CAST = 50
    PLOTS = (138, 139)  # buttons without label over the plot
    check_boxes = frozenset()
    names = {plot: lambda: ktr(207) for plot in PLOTS}

    def place(self, element):
        if element.id == self.CAST:
            return self.CAST, ktr(206) if cond('Container(50).ListItem.IsFolder') is False else ''
        return None, ''

    def description(self, element):
        if element.id in self.PLOTS:
            return clean(info('ListItem.Plot'))
        return super().description(element)


class SubtitlesReader(Reader):
    SERVICES, RESULTS, STATUS = 150, 120, 110
    STATUS_IDS = (130, 140)

    def heading(self):
        return ktr(24012)

    def description(self, element):
        if not isinstance(element, ListItem) or element.id != self.RESULTS:
            return super().description(element)
        rating = element.get('Icon')
        facts = [element.get('Label2'),
                 tr(SYNCED) if element.prop('sync') == 'true' else '',
                 tr(IMPAIRED) if element.prop('hearing_imp') == 'true' else '',
                 tr(STARS).format(rating) if rating.isdigit() else '']
        return ', '.join(unique(facts))


class SystemInfoReader(Reader):
    """Every button shows its own page of texts."""
    LINES = tuple(range(2, 14))
    LONG_TEXT = 30

    def title(self):
        return ktr(10007)

    def lines(self):
        return unique([control_text(line) for line in self.LINES] + [control_text(self.LONG_TEXT)])

    def description(self, element):
        return '\n'.join(self.lines()) if isinstance(element, Control) else super().description(element)

    def item_details(self, control_id):
        return self.lines()


class WeatherReader(Reader):
    redirectors = frozenset((10000, 20000, 20001))
    CURRENT = (('FeelsLike', 402), ('Wind', 404), ('Humidity', 406))

    def current(self):
        texts = [info('Weather.Location'), info('Weather.Conditions'), info('Weather.Temperature')]
        if not clean(texts[0]):  # weather is not configured
            return []
        for name, heading in self.CURRENT:
            value = clean(info('Window.Property(Current.{})'.format(name)))
            if value:
                texts.append('{}: {}'.format(ktr(heading), value))
        return unique(texts)

    def intro(self):
        return self.current()

    def description(self, element):
        if isinstance(element, ListItem) and self.skin:
            label = element.label().lower()
            return ', '.join(text for text in self.skin.item_texts(element.id) if text.lower() != label)
        return super().description(element)

    def window_details(self):
        return unique([self.title()] + self.current() + self.window_texts())


class FormReader(Reader):
    """Smart playlists: buttons that show what has been chosen."""
    heading_ids = (2,)
    asks_values = True


class SliderReader(Reader):
    """Subtitle and audio delay, volume amplification..."""
    HEADING = 10

    def heading(self):
        return control_text(self.HEADING)

    def element(self, control_id):
        element = super().element(control_id)
        if isinstance(element, Control) and element.kind == SLIDER:
            element.label, element.value, element.key = '', element.text, control_id
        return element


class FileBrowserReader(Reader):
    heading_ids = (411,)


class LoginReader(Reader):
    def title(self):
        return tr(SWITCH_PROFILE)
