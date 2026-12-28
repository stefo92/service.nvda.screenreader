"""Announces what happens to playback, volume, subtitles and audio track."""
import re

from .kodi import cond, info, ktr, setting_bool, tr

STOPPED_SPEEDS = ('', '0.00')
PAUSED, SUBTITLES, AUDIO, VOLUME, OFF = 112, 287, 460, 13376, 351
SILENCE_DB = 60.0
SEEK_SETTLE_POLLS = 4


def volume_percent(label):
    """Kodi reports the volume in dB, from -60 (0%) to 0 (100%)."""
    match = re.match(r'-?\d+(?:[.,]\d+)?', label)
    if not match:
        return ''
    decibel = float(match.group().replace(',', '.'))
    return '{}%'.format(max(0, min(100, round((decibel + SILENCE_DB) / SILENCE_DB * 100))))


def spoken_time(label):
    """'1:02:03' becomes '1 h 2 min 3 s'."""
    parts = label.split(':')
    if not all(p.isdigit() for p in parts) or len(parts) > 3:
        return label
    pairs = [(int(p), unit) for p, unit in zip(reversed(parts), ('s', 'min', 'h'))]
    return ' '.join('{} {}'.format(n, unit) for n, unit in reversed(pairs) if n) or '0 s'


def title():
    show, name = info('VideoPlayer.TVShowTitle'), info('Player.Title')
    artist, channel = info('MusicPlayer.Artist'), info('VideoPlayer.ChannelName')
    return [t for t in (channel, show, name, artist) if t]


class PlaybackWatcher:
    """poll() returns the texts to speak about what changed since the previous call."""

    def __init__(self):
        self._previous = self._snapshot()
        self._seek_time = ''
        self._settled = 0

    @staticmethod
    def _snapshot():
        playing = cond('Player.HasMedia')
        video = playing and cond('Player.HasVideo')
        subtitles = ''
        if video and cond('VideoPlayer.HasSubtitles'):
            subtitles = info('VideoPlayer.SubtitlesLanguage') if cond('VideoPlayer.SubtitlesEnabled') else ktr(OFF)
        return {
            'playing': playing,
            'title': title() if playing else [],
            'paused': playing and cond('Player.Paused'),
            'speed': info('Player.PlaySpeed') if playing else '',
            'audio': info('VideoPlayer.AudioLanguage') if video else '',
            'subtitles': subtitles,
            'volume': volume_percent(info('Player.Volume')),
            'muted': cond('Player.Muted'),
        }

    def poll(self):
        old, new = self._previous, self._snapshot()
        if new['playing'] and not new['title']:
            return []  # the title arrives a moment after the start: wait for it
        self._previous = new
        texts = self._volume(old, new)
        if setting_bool('speak_playback'):
            texts += self._playback(old, new)
        if setting_bool('speak_seek') and new['playing']:
            texts += self._seek()
        return texts

    @staticmethod
    def _volume(old, new):
        if new['muted'] != old['muted']:
            return [tr(32000) if new['muted'] else tr(32001)]
        if new['volume'] != old['volume'] and old['volume']:
            return [ktr(VOLUME), new['volume']]
        return []

    @staticmethod
    def _playback(old, new):
        if not new['playing']:
            return [tr(32002)] if old['playing'] else []
        if not old['playing'] or new['title'] != old['title']:
            return [tr(32003)] + new['title']
        texts = []
        if new['paused'] != old['paused']:
            texts.append(ktr(PAUSED) if new['paused'] else tr(32004))
        elif new['speed'] != old['speed'] and not {old['speed'], new['speed']} & set(STOPPED_SPEEDS):
            texts.append(tr(32005).format(new['speed'].replace('.00', '')))
        # The tracks become known some time after the start: only real changes are news.
        if old['audio'] and new['audio'] != old['audio']:
            texts += [ktr(AUDIO), new['audio']]
        if old['subtitles'] and new['subtitles'] != old['subtitles']:
            texts += [ktr(SUBTITLES), new['subtitles']]
        return texts

    def _seek(self):
        """Speaks the position once, when a series of jumps has ended."""
        if cond('Player.Seeking') or cond('Player.DisplayAfterSeek'):
            target = info('Player.SeekTime') or info('Player.Time')
            if target != self._seek_time and cond('Player.Seeking'):
                self._settled = 0
            self._seek_time = target
            self._settled += 1
            return [spoken_time(target)] if self._settled == SEEK_SETTLE_POLLS else []
        self._seek_time, self._settled = '', 0
        return []


def status():
    """Everything about the current playback, on request."""
    if not cond('Player.HasMedia'):
        return [tr(32006)]
    texts = title()
    texts.append(ktr(PAUSED) if cond('Player.Paused') else tr(32003))
    now, total = info('Player.Time'), info('Player.Duration')
    if total:
        texts.append(tr(32007).format(spoken_time(now), spoken_time(total)))
        texts.append(tr(32008).format(info('Player.FinishTime')))
    else:
        texts.append(spoken_time(now))
    texts += [ktr(VOLUME), tr(32000) if cond('Player.Muted') else volume_percent(info('Player.Volume'))]
    return texts
