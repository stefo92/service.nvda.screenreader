"""Keyboard shortcuts: a Kodi keymap file of our own, which the user may edit or remove.

Why Ctrl with function keys: Kodi binds none of them in any window, NVDA and Windows do not use them, they are
the same on every keyboard layout, and they type nothing if pressed in a text field. Ctrl+F4 is left out because
it is too close to Alt+F4, which closes Kodi.

Kodi's limits, whatever the key: in the numeric input dialog no command is executed, and in the shutdown menu
any assigned key just closes the menu."""
import hashlib
import os
import re
from xml.etree import ElementTree

import xbmc
import xbmcvfs

from .kodi import ADDON_ID, log, log_exception, tr

KEYMAP_PATH = 'special://userdata/keymaps/{}.xml'.format(ADDON_ID)
# Remembers that the shortcuts were installed once, so that removing the file by hand is respected.
MARKER_PATH = 'special://userdata/addon_data/{}/keymap_installed'.format(ADDON_ID)

OPEN_SETTINGS = 'OPEN_SETTINGS'
# (command, key, modifiers, string id of the description). HELP stays first: the welcome message relies on it.
SHORTCUTS = (
    ('HELP', 'f1', 'ctrl', 32310),
    ('REPEAT', 'f2', 'ctrl', 32311),
    ('ITEM_DETAILS', 'f3', 'ctrl', 32312),
    ('WINDOW_DETAILS', 'f5', 'ctrl', 32313),
    ('PLAYBACK_STATUS', 'f6', 'ctrl', 32314),
    ('STOP_SPEECH', 'f7', 'ctrl', 32315),
    ('TOGGLE_SPEECH', 'f8', 'ctrl', 32316),
    (OPEN_SETTINGS, 'f9', 'ctrl', 32317),
)
MODIFIER_NAMES = (('ctrl', 32300), ('shift', 32301), ('alt', 32302), ('longpress', 32303))
NOT_INSTALLED = 32320

HEADER = '''<?xml version="1.0" encoding="UTF-8"?>
<!-- Keyboard shortcuts of the add-on {}.
     You can edit this file: the add-on does not update it any more once it has been changed. -->
'''
CHECKSUM = re.compile(r'<!-- checksum ([0-9a-f]{40}) -->\n')


def ensure_installed():
    """Install the shortcuts on the first run, or update our own unmodified file.
    Returns True only when they were installed for the first time."""
    try:
        text = _read(KEYMAP_PATH)
        if text is None:
            return not os.path.exists(_path(MARKER_PATH)) and install()
        if text != _content() and _is_unmodified(text):
            install()
        _write_marker()
    except Exception:
        log_exception('keymap: cannot check the shortcuts')
    return False


def install():
    """Write the default shortcuts and load them; an edited file is kept as .bak. Returns success."""
    try:
        _back_up_if_edited()
        _write(KEYMAP_PATH, _content())
        _write_marker()
    except Exception:
        log_exception('keymap: cannot install the shortcuts')
        return False
    _reload()
    log('keymap: shortcuts installed')
    return True


def remove():
    """Delete our keymap file (never another one); an edited file is kept as .bak. Returns success."""
    try:
        _write_marker()
        _back_up_if_edited()
        if os.path.exists(_path(KEYMAP_PATH)):
            os.remove(_path(KEYMAP_PATH))
    except Exception:
        log_exception('keymap: cannot remove the shortcuts')
        return False
    _reload()
    log('keymap: shortcuts removed')
    return True


def shortcuts():
    """[(spoken key name, spoken description)] of every command, HELP first, never empty.
    The keys are the ones in the file now; a command without a key there is described as not installed."""
    try:
        text = _read(KEYMAP_PATH)
        keys = _keys_by_action(text) if text else {}
    except Exception:
        log_exception('keymap: cannot read the shortcuts')
        keys = {}
    result = []
    for command, key, modifiers, string_id in SHORTCUTS:
        names = keys.get(_normalized(_action(command)))
        if names:
            result += [(name, tr(string_id)) for name in names]
        else:
            result.append((_key_name(key, modifiers), tr(NOT_INSTALLED).format(tr(string_id))))
    return result


def _action(command):
    if command == OPEN_SETTINGS:
        return 'Addon.OpenSettings({})'.format(ADDON_ID)
    return 'NotifyAll({},{})'.format(ADDON_ID, command)


def _content():
    lines = ['<keymap>', '  <global>', '    <keyboard>']
    lines += ['      <{0} mod="{1}">{2}</{0}>'.format(key, modifiers, _action(command))
              for command, key, modifiers, _ in SHORTCUTS]
    lines += ['    </keyboard>', '  </global>', '</keymap>', '']
    text = HEADER.format(ADDON_ID) + '\n'.join(lines)
    return text.replace('<keymap>', '<!-- checksum {} -->\n<keymap>'.format(_checksum(text)), 1)


def _checksum(text):
    return hashlib.sha1(text.encode('utf-8')).hexdigest()


def _is_unmodified(text):
    """True if the file is exactly as some version of this add-on wrote it."""
    match = CHECKSUM.search(text)
    return bool(match) and _checksum(CHECKSUM.sub('', text, 1)) == match.group(1)


def _keys_by_action(text):
    found = {}
    # From bytes, because ElementTree refuses an encoding declaration in a str
    for keyboard in ElementTree.fromstring(text.encode('utf-8')).iter('keyboard'):
        for element in keyboard:
            names = found.setdefault(_normalized(element.text or ''), [])
            name = _key_name(element.tag, element.get('mod', ''))
            if name not in names:
                names.append(name)
    return found


def _key_name(key, modifiers):
    pressed = modifiers.lower().replace(' ', '').split(',')
    names = [tr(string_id) for name, string_id in MODIFIER_NAMES if name in pressed]
    return ' '.join(names + [key.upper() if len(key) <= 3 else key])


def _normalized(action):
    return action.replace(' ', '').lower()


def _path(special):
    return xbmcvfs.translatePath(special)


def _read(special):
    """Text of a file, or None when it does not exist."""
    path = _path(special)
    if not os.path.exists(path):
        return None
    with open(path, encoding='utf-8-sig', errors='replace') as f:
        return f.read()


def _write(special, text):
    path = _path(special)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)


def _write_marker():
    if not os.path.exists(_path(MARKER_PATH)):
        _write(MARKER_PATH, '')


def _back_up_if_edited():
    text = _read(KEYMAP_PATH)
    if text is not None and not _is_unmodified(text):
        os.replace(_path(KEYMAP_PATH), _path(KEYMAP_PATH) + '.bak')


def _reload():
    xbmc.executebuiltin('Action(reloadkeymaps)')
