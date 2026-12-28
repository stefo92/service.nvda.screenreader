import os
import tempfile
import unittest
from xml.etree import ElementTree

from tests import base  # first: it sets the import path
import xbmc
import xbmcaddon
import xbmcvfs

from resources.lib import keymap

RELOAD = 'Action(reloadkeymaps)'
KODI_KEYMAP = r'C:\Program Files\Kodi\system\keymaps\keyboard.xml'


class KeymapTest(base.TestCase):
    def setUp(self):
        super().setUp()
        xbmcaddon.strings.update({32300: 'Control', 32301: 'Shift', 32310: 'help', 32311: 'repeat',
                                  32320: '{}, not installed'})
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = os.path.join(folder.name, 'keymaps', 'ours.xml')
        xbmcvfs.paths.update({keymap.KEYMAP_PATH: self.path,
                              keymap.MARKER_PATH: os.path.join(folder.name, 'data', 'marker')})
        self.addCleanup(xbmcvfs.paths.clear)

    def read(self, suffix=''):
        with open(self.path + suffix, encoding='utf-8') as f:
            return f.read()

    def write(self, text, path=None):
        with open(path or self.path, 'w', encoding='utf-8') as f:
            f.write(text)

    def older_version(self):
        """A file as an older version of the add-on would have written it."""
        current, keymap.SHORTCUTS = keymap.SHORTCUTS, keymap.SHORTCUTS[:2]
        try:
            return keymap._content()
        finally:
            keymap.SHORTCUTS = current

    def test_first_run_installs_and_reloads(self):
        self.assertTrue(keymap.ensure_installed())
        self.assertEqual(keymap._content(), self.read())
        self.assertEqual([RELOAD], xbmc.builtins)

    def test_later_runs_do_nothing(self):
        keymap.ensure_installed()
        del xbmc.builtins[:]
        self.assertFalse(keymap.ensure_installed())
        self.assertEqual([], xbmc.builtins)

    def test_not_reinstalled_after_deletion_by_hand(self):
        keymap.ensure_installed()
        os.remove(self.path)
        self.assertFalse(keymap.ensure_installed())
        self.assertFalse(os.path.exists(self.path))

    def test_not_reinstalled_after_remove(self):
        keymap.ensure_installed()
        self.assertTrue(keymap.remove())
        self.assertFalse(keymap.ensure_installed())
        self.assertFalse(os.path.exists(self.path))

    def test_edited_file_is_left_alone(self):
        keymap.ensure_installed()
        edited = self.read().replace('f2', 'f12')
        self.write(edited)
        keymap.ensure_installed()
        self.assertEqual(edited, self.read())

    def test_unmodified_older_file_is_updated(self):
        keymap.ensure_installed()
        self.write(self.older_version())
        del xbmc.builtins[:]
        self.assertFalse(keymap.ensure_installed())
        self.assertEqual(keymap._content(), self.read())
        self.assertEqual([RELOAD], xbmc.builtins)
        self.assertFalse(os.path.exists(self.path + '.bak'))

    def test_edited_older_file_is_left_alone(self):
        keymap.ensure_installed()
        edited = self.older_version().replace('ctrl', 'alt')
        self.write(edited)
        keymap.ensure_installed()
        self.assertEqual(edited, self.read())

    def test_install_and_remove_back_up_an_edited_file(self):
        for action in (keymap.install, keymap.remove):
            keymap.install()
            self.write('<keymap/>')
            self.assertTrue(action())
            self.assertEqual('<keymap/>', self.read('.bak'))
            os.remove(self.path + '.bak')

    def test_remove_leaves_other_files(self):
        keymap.ensure_installed()
        self.write('<keymap/>', os.path.join(os.path.dirname(self.path), 'gen.xml'))
        keymap.remove()
        self.assertEqual(['gen.xml'], os.listdir(os.path.dirname(self.path)))

    def test_remove_when_already_absent(self):
        self.assertTrue(keymap.remove())

    def test_failure_is_logged_not_raised(self):
        os.makedirs(os.path.dirname(self.path))
        self.write('')
        xbmcvfs.paths[keymap.KEYMAP_PATH] = os.path.join(self.path, 'folder', 'file.xml')  # below a file: impossible
        self.assertFalse(keymap.install())
        self.assertFalse(keymap.ensure_installed())
        self.assertEqual(xbmc.LOGERROR, xbmc.logs[-1][0])
        self.assertFalse(os.path.exists(keymap._path(keymap.MARKER_PATH)))

    def test_shortcuts_start_with_help(self):
        keymap.install()
        self.assertEqual(len(keymap.SHORTCUTS), len(keymap.shortcuts()))
        self.assertEqual(('Control F1', 'help'), keymap.shortcuts()[0])

    def test_shortcuts_follow_the_users_changes(self):
        keymap.install()
        text = self.read().replace('<f2 mod="ctrl">', '<r mod="shift, CTRL">').replace('</f2>', '</r>')
        self.write(text)
        self.assertEqual(('Control Shift R', 'repeat'), keymap.shortcuts()[1])

    def test_shortcuts_without_a_usable_file_are_not_installed(self):
        self.assertEqual(('Control F1', 'help, not installed'), keymap.shortcuts()[0])
        keymap.install()
        self.write('<keymap>')
        self.assertEqual(('Control F1', 'help, not installed'), keymap.shortcuts()[0])

    def test_every_command_is_bound_once(self):
        commands = [s[0] for s in keymap.SHORTCUTS]
        self.assertEqual({'REPEAT', 'ITEM_DETAILS', 'WINDOW_DETAILS', 'PLAYBACK_STATUS', 'STOP_SPEECH',
                          'TOGGLE_SPEECH', 'HELP', keymap.OPEN_SETTINGS}, set(commands))
        self.assertEqual(len(commands), len(set(commands)))
        self.assertEqual(len(commands), len({s[1:3] for s in keymap.SHORTCUTS}))

    @unittest.skipUnless(os.path.exists(KODI_KEYMAP), 'Kodi is not installed here')
    def test_no_conflict_with_kodi_in_any_window(self):
        used = {(element.tag.lower(), element.get('mod', ''))
                for keyboard in ElementTree.parse(KODI_KEYMAP).getroot().iter('keyboard')
                for element in keyboard}
        self.assertIn(('s', 'ctrl'), used)
        for _, key, mod, _ in keymap.SHORTCUTS:
            self.assertNotIn((key, mod), used)


if __name__ == '__main__':
    unittest.main()
