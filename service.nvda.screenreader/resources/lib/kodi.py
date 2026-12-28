"""Thin helpers around the Kodi API, shared by every module."""
import traceback

import xbmc
import xbmcaddon

ADDON_ID = 'service.nvda.screenreader'


def info(label):
    """Value of an infolabel such as 'ListItem.Label' ('' when empty)."""
    return xbmc.getInfoLabel(label) or ''


def cond(condition):
    """Truth of a Kodi boolean condition."""
    return bool(xbmc.getCondVisibility(condition))


def tr(string_id):
    """String of this add-on (ids 32000-32999)."""
    return xbmcaddon.Addon(ADDON_ID).getLocalizedString(string_id)


def ktr(string_id):
    """String of Kodi itself, or of the current skin (ids 31000-31999)."""
    return xbmc.getLocalizedString(string_id)


def setting_bool(key):
    return xbmcaddon.Addon(ADDON_ID).getSettingBool(key)


def setting_int(key):
    return xbmcaddon.Addon(ADDON_ID).getSettingInt(key)


def log(message, level=xbmc.LOGINFO):
    xbmc.log('[{}] {}'.format(ADDON_ID, message), level)


def debug(message):
    log(message, xbmc.LOGDEBUG)


def log_exception(where):
    log('{}\n{}'.format(where, traceback.format_exc()), xbmc.LOGERROR)
