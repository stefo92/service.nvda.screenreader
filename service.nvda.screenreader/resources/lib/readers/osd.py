"""Controls shown over the video or the music, whose buttons have pictures instead of labels."""
from ..kodi import info, ktr, tr
from ..textutil import clean
from .base import Reader
from .controls import Control
from .media import own_string, play_or_pause
from .strings import FORWARD, NEXT, PREVIOUS, REWIND, SEEK_BAR, SLIDER, STOP

SEEK = 87


def seek_bar():
    return tr(SEEK_BAR)


class OsdReader(Reader):
    names = {
        600: own_string(PREVIOUS), 601: own_string(REWIND), 602: play_or_pause, 603: own_string(STOP),
        606: own_string(FORWARD), 607: own_string(NEXT), SEEK: seek_bar,
    }
    only_plain_buttons = True

    def heading(self):
        return ''

    def missing_label(self, control):
        # Estuary shows the name of the focused button elsewhere, through this variable.
        name = self.skin.resolve('$VAR[OSDHelpTextVar]') if self.skin else ''
        return name.replace(' : ', ': ') or super().missing_label(control)

    def element(self, control_id):
        element = super().element(control_id)
        if isinstance(element, Control):
            element.key = (control_id, element.label)
            if control_id == SEEK:
                element.kind, element.value = SLIDER, ''  # it moves by itself, so its value is not repeated
        return element

    def description(self, element):
        if element.id != SEEK:
            return super().description(element)
        times = [clean(info(name)) for name in ('Player.Time', 'Player.Duration')]
        return ' / '.join(time for time in times if time)


class PlayerControlsReader(OsdReader):
    names = {
        600: own_string(PREVIOUS), 602: play_or_pause, 603: own_string(STOP), 605: own_string(NEXT),
        607: lambda: '{} {}'.format(ktr(590), ktr(16041 if _shuffled() else 16039)),
        704: lambda: '{} {}'.format(ktr(486), clean(info('Playlist.Repeat'))).strip(),
    }
