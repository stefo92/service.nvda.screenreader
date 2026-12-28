"""Describes the focused item of a list."""
from ..kodi import cond, info, tr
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
