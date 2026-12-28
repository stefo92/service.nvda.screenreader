"""Tells which edit fields hold passwords: their text must never be spoken.

Kodi gives add-ons the real text of every edit field and no hint that it is hidden, so this looks the
setting up in its definition and, as a second line of defence, at the words of its label."""
import json
import os
import re
from xml.etree import ElementTree

import xbmc
import xbmcaddon
import xbmcvfs

from ..kodi import info, ktr, log_exception
from ..textutil import clean

PASSWORD = 733
_WORDS = re.compile(r'pass(word|code|phrase|wort)|\bpass\b|\bpin\b|\btoken\b|\bsecret\b|\bapi[ _-]?key\b|\bcodice\b|'
                    r'parola|contrase|mot de passe|kennwort|senha|wachtwoord|has[lł]o', re.I)
_hidden_labels = {}


def looks_secret(label):
    label = _normal(label)
    return bool(_WORDS.search(label)) or _normal(ktr(PASSWORD)) in label


def is_secret(label):
    if looks_secret(label):
        return True
    label = _normal(label)
    hidden = _hidden(info('Window.Property(addon.id)'))
    return hidden is None or label in hidden  # when in doubt, keep quiet


def _hidden(addon_id):
    """Labels of the hidden settings of an add-on, or of Kodi itself when addon_id is empty; None if unreadable."""
    if addon_id not in _hidden_labels:
        try:
            labels = _hidden_in_addon(addon_id) if addon_id else _hidden_in_kodi()
            _hidden_labels[addon_id] = {_normal(label) for label in labels if label}
        except Exception:  # whatever an add-on has put in its settings, reading goes on
            log_exception('Cannot read the settings definition of {}'.format(addon_id or 'Kodi'))
            _hidden_labels[addon_id] = None
    return _hidden_labels[addon_id]


def _hidden_in_kodi():
    request = {'jsonrpc': '2.0', 'id': 1, 'method': 'Settings.GetSettings', 'params': {'level': 'expert'}}
    settings = json.loads(xbmc.executeJSONRPC(json.dumps(request))).get('result', {}).get('settings', [])
    return [setting.get('label') for setting in settings if setting.get('control', {}).get('hidden')]


def _hidden_in_addon(addon_id):
    addon = xbmcaddon.Addon(addon_id)
    path = os.path.join(xbmcvfs.translatePath(addon.getAddonInfo('path')), 'resources', 'settings.xml')
    if not os.path.exists(path):
        return []
    labels = []
    for setting in ElementTree.parse(path).getroot().iter('setting'):
        if setting.findtext('control/hidden') == 'true' or 'hidden' in setting.get('option', ''):
            label = setting.get('label', '')
            labels.append(_localized(addon, int(label)) if label.isdigit() else label)
    return labels


def _localized(addon, string_id):
    return addon.getLocalizedString(string_id) or ktr(string_id)


def _normal(text):
    return re.sub(r'^-\s+', '', clean(text)).rstrip(':').strip().lower()
