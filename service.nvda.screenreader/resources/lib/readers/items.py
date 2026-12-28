"""Describes the focused item of a list."""
import calendar
import re
import time

from ..kodi import cond, info, ktr, tr
from ..textutil import clean, unique
from .controls import strip_brackets
from .strings import (DISABLED, EMPTY_LIST, EPISODE_NUMBER, EPISODES, EPISODES_LEFT, FOLDER, LOADING, NOT_SELECTED,
                      PARENT, PERCENT_WATCHED, PLAYING, RECORDING, SCHEDULED, SELECTED, TIMES, UNNAMED, UNWATCHED,
                      UPDATE, WATCHED)

POSITION = 32007  # '{} of {}'

# Said when a state goes away while the item keeps the focus.
OPPOSITES = {SELECTED: NOT_SELECTED, WATCHED: UNWATCHED}
LIVE_TV_PATH = 'pvr://'


def is_container(control_id):
    return control_id > 0 and info('Container({}).NumItems'.format(control_id)) != ''


def position(container_id):
    """'n of m'; Kodi leaves the '..' item out of both numbers."""
    current = info('Container({}).CurrentItem'.format(container_id))
    total = info('Container({}).NumItems'.format(container_id))
    if not current.isdigit() or not total.isdigit() or not 0 < int(current) <= int(total):
        return ''
    return tr(POSITION).format(current, total)


class ListItem:
    """`key` and `states` are cheap and read at every check; the rest only when the item changes."""
    kind = None

    def __init__(self, container_id, folder='', skin=None):
        self.id, self._folder, self._skin = container_id, folder, skin
        self._prefix = 'Container({}).ListItem.'.format(container_id)
        self.raw_label = self.get('Label')
        self.live_tv = folder.startswith(LIVE_TV_PATH)
        self.key = (container_id, folder, self.raw_label, info('Container({}).CurrentItem'.format(container_id)))
        if self.live_tv:  # neighbours in the guide can have the same title
            self.key += (self.get('ChannelName'), self.get('StartTime'), self.get('Date'))
        self.states = self._states()

    def get(self, name):
        return clean(info(self._prefix + name))

    def has(self, name):
        return cond(self._prefix + name)

    def prop(self, name):
        return self.get('Property({})'.format(name))

    def _states(self):
        states = []
        if self.has('IsSelected'):
            states.append(SELECTED)
        if self.has('IsPlaying'):
            states.append(PLAYING)
        if self.get('Overlay') == 'OverlayWatched.png':
            states.append(WATCHED)
        if self.live_tv:
            if self.has('IsRecording'):
                states.append(RECORDING)
            elif self.has('HasTimer'):
                states.append(SCHEDULED)
        return states

    @property
    def is_parent(self):
        return self.raw_label == '..' or self.has('IsParentFolder')

    def label(self):
        if self.is_parent:
            return tr(PARENT)
        media = self.get('DBType')
        name = self.get('Title') if media in ('episode', 'song', 'musicvideo') else ''
        if self.live_tv and self._is_channel():
            name = ' '.join(unique([self.get('ChannelNumberLabel'), self.raw_label]))
        name = name or strip_brackets(self.raw_label)
        return name or self._label_of_last_resort()

    def _label_of_last_resort(self):
        if info('Container({}).NumItems'.format(self.id)) == '0':
            return tr(LOADING if cond('Container({}).IsUpdating'.format(self.id)) else EMPTY_LIST)
        texts = [self.get('Title'), self.get('Label2'), self.prop('name')]
        texts = unique(texts) or (self._skin.item_texts(self.id) if self._skin else [])
        return ', '.join(texts) or strip_brackets(info('System.CurrentControl')) or tr(UNNAMED)

    def role(self):
        """Only plain folders say so: for a series or an album it is obvious."""
        return tr(FOLDER) if self.has('IsFolder') and not self.is_parent and not self.get('DBType') else ''

    def position(self):
        return position(self.id)

    def description(self):
        if self.is_parent:
            return ''
        if self.live_tv or not self.get('DBType') and self.get('ChannelName'):
            parts = self._live_tv_facts()
        else:
            facts = getattr(self, '_facts_' + self.get('DBType'), self._facts)
            parts = facts()
            percent = self.get('PercentPlayed')
            if percent not in ('', '0') and not self.has('IsFolder'):
                parts.append(tr(PERCENT_WATCHED).format(percent))
        label = self.label().lower()
        return ', '.join(text for text in unique(parts) if text.lower() != label)

    def _facts(self):
        if self._folder.startswith('addons://'):
            return self._facts_of_addon()
        return [strip_brackets(self.get('Label2'))]

    def _facts_of_addon(self):
        facts = []
        if self.prop('Addon.HasUpdate') == 'true':
            facts.append(tr(UPDATE))
        if self.prop('Addon.IsEnabled') == 'false':
            facts.append(tr(DISABLED))
        return facts + [self.get('AddonSummary')]

    def _facts_movie(self):
        return [self.get('Year')]

    def _facts_tvshow(self):
        return [self.get('Year')] + self._episodes()

    def _facts_season(self):
        return self._episodes()

    def _facts_episode(self):
        show = '' if self._folder.startswith('videodb://tvshows/titles/') else self.get('TVShowTitle')
        season, episode = self.get('Season'), self.get('Episode')
        return [show, tr(EPISODE_NUMBER).format(season, episode) if season and episode else '']

    def _facts_song(self):
        return [self.get('Artist'), self.get('Duration')]

    def _facts_album(self):
        return [self.get('Artist'), self.get('Year')]

    def _facts_musicvideo(self):
        return [self.get('Artist'), self.get('Year')]

    def _facts_artist(self):
        return []

    def _episodes(self):
        total, left = self.prop('TotalEpisodes'), self.prop('UnWatchedEpisodes')
        if not total.isdigit():
            return []
        if left in ('', '0', total):
            return [tr(EPISODES).format(total)]
        return [tr(EPISODES_LEFT).format(left, total)]

    def _is_channel(self):
        return self._folder.startswith('pvr://channels')

    def _live_tv_facts(self):
        facts = [] if self._is_channel() else [self.get('ChannelName')]
        facts += [self.get('EpgEventTitle') or self.get('Title'), self.get('EpisodeName')]
        if not self._folder.startswith(('pvr://channels', 'pvr://guide')):
            facts.append(self.get('Date'))
        start, end = self.get('StartTime'), self.get('EndTime')
        facts.append(tr(TIMES).format(start, end) if start and end else start)
        return facts


NO_INFORMATION, NOW = 19055, 19030
LONGEST_PROGRAMME = 12 * 3600  # Kodi fills a channel without a guide with one 'programme' of several days
_GUIDE_PATH = re.compile(r'pvr://guide/.*/(\d+)-(\d+)-(\d+) (\d+):(\d+):(\d+)\.epg$')


def is_guide_grid(control_id):
    """The grid of channels and hours. Its rows are the 'items' of the container, so it has no current item."""
    prefix = 'Container({}).'.format(control_id)
    return bool(info(prefix + 'NumItems')) and not info(prefix + 'CurrentItem') and info(
        'ListItem.FolderPath').startswith('pvr://guide/')


def seconds(duration):
    """'1:30:00' or '30:00' in seconds."""
    parts = duration.split(':')
    if not all(part.isdigit() for part in parts):
        return 0
    return sum(int(part) * 60 ** power for power, part in enumerate(reversed(parts)))


class GuideProgramme(ListItem):
    """The programme selected in the grid. Only the bare 'ListItem.' knows it: 'Container(id).ListItem.' is the
    channel of the row, with whatever is on air now."""

    def __init__(self, container_id):
        self.id, self._folder, self._skin, self._prefix = container_id, 'pvr://guide/', None, 'ListItem.'
        self.raw_label, self.live_tv = self.get('Title') or self.get('Label'), True
        self.channel = ' '.join(unique([self.get('ChannelNumberLabel'), self.get('ChannelName')]))
        self.day = self.get('StartDate')
        self._path = info('ListItem.FolderPath')  # channel, and start in UTC: '.../2026-12-28 16:00:00.epg'
        self.key = (container_id, self.channel, self._path)
        self.states = self._states()

    def label(self):
        return self.raw_label or ktr(NO_INFORMATION)

    def role(self):
        return ''

    def position(self):
        return ''

    def is_on_air(self):
        match = _GUIDE_PATH.match(self._path)
        if not match:
            return False
        start = calendar.timegm(tuple(int(number) for number in match.groups()))
        return start <= time.time() < start + seconds(self.get('Duration'))

    def description(self):
        if not self.raw_label and seconds(self.get('Duration')) > LONGEST_PROGRAMME:
            return ''
        facts = [ktr(NOW) if self.is_on_air() else '', self.get('EpisodeName')]
        start, end = self.get('StartTime'), self.get('EndTime')
        facts.append(tr(TIMES).format(start, end) if start and end else start)
        return ', '.join(unique(facts))
