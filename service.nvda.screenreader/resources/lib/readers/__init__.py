"""Chooses the reader for a window. Ids: xbmc/guilib/WindowIDs.h in Kodi's sources."""
from . import worldlivetv
from ..kodi import info
from .base import FIRST_ADDON_WINDOW, Reader
from .dialogs import (BusyReader, ContextMenuReader, FileBrowserReader, FormReader, InfoReader, LoginReader,
                      MessageReader, PlayingInfoReader, ProgrammeInfoReader, ProgressReader, SliderReader, SubtitlesReader, SystemInfoReader,
                      TextViewerReader, VideoInfoReader, WeatherReader)
from .keyboard import KeyboardReader, NumericReader
from .media import ChannelManagerReader, FileManagerReader, GuideControlsReader, GuideReader, HomeReader, LiveTvReader, MediaReader
from .osd import OsdReader, PlayerControlsReader
from .settings import SettingsReader, SkinSettingsReader

_BY_READER = {
    HomeReader: (10000,),
    MediaReader: (10001, 10002, 10025, 10028, 10040, 10050, 10060, 10500, 10502, 10503, 10821),
    FileManagerReader: (10003,),
    LiveTvReader: (10700, 10701, 10703, 10704, 10705, 10706, 10708, 10709, 10710, 10711, 10608, 10609),
    GuideReader: (10702, 10707),  # TV and radio
    GuideControlsReader: (10613,),
    ChannelManagerReader: (10604,),
    SystemInfoReader: (10007,),
    LoginReader: (10029,),
    WeatherReader: (12600,),
    SettingsReader: (
        10016, 10018, 10021, 10030, 10031, 10032,  # Kodi's settings, by section
        10123, 10124, 10128, 10130, 10131, 10132, 10133, 10140, 10150, 10152, 10157, 10158, 10159,
        10602, 10611, 10612),
    SkinSettingsReader: (10035,),
    MessageReader: (10100, 12002),
    ProgressReader: (10101,),
    KeyboardReader: (10103,),
    ContextMenuReader: (10106,),
    NumericReader: (10109,),
    PlayerControlsReader: (10114,),
    OsdReader: (10120, 12901),
    InfoReader: (10135, 10139, 10146, 12001),
    ProgrammeInfoReader: (10600, 10601),
    PlayingInfoReader: (10142,),
    VideoInfoReader: (12003,),
    BusyReader: (10138, 10160),
    TextViewerReader: (10147, 11102),
    SubtitlesReader: (10153,),
    FileBrowserReader: (10126,),
    FormReader: (10136, 10137),
    SliderReader: (10145,),
}
_READERS = {window_id: reader for reader, window_ids in _BY_READER.items() for window_id in window_ids}


def get_reader(window_id):
    """A new reader for the window; the generic one copes with skins' and add-ons' own windows."""
    reader = _READERS.get(window_id)
    if reader is None and window_id >= FIRST_ADDON_WINDOW:
        reader = worldlivetv.reader_class(info('Window.Property(xmlfile)'))
    return (reader or Reader)(window_id)
