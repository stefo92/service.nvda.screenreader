import json
import os
import re
import tempfile
import unittest
from xml.etree import ElementTree

from tests import base  # first: it sets the import path
import make_strings
from resources.lib import keymap

SETTINGS = os.path.join(base.ADDON, 'resources', 'settings.xml')
BOOLEANS = {'enabled', 'braille', 'speak_roles', 'speak_position', 'speak_descriptions', 'echo_characters',
            'speak_playback', 'speak_seek', 'speak_notifications', 'speak_progress', 'log_speech'}
INTEGERS = {'auto_details_delay': (0, 0, 10), 'poll_interval': (100, 50, 500)}


class MakeStringsTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name

    def problems(self, **files):
        for name, content in files.items():
            text = content if isinstance(content, str) else json.dumps(content)
            with open(os.path.join(self.folder, name + '.json'), 'w', encoding='utf-8') as f:
                f.write(text)
        return make_strings.load(self.folder)[1]

    def test_valid_files_are_merged(self):
        self.assertEqual([], self.problems(core={'32000': {'en': '{} of {}', 'it': '{} di {}'}},
                                           keymap={'32300': {'en': 'a', 'it': 'b'}}))
        self.assertEqual([32000, 32300], sorted(make_strings.load(self.folder)[0]))

    def test_duplicate_id(self):
        entry = '"32000": {"en": "a", "it": "b"}'
        self.assertIn('duplicate', self.problems(core='{%s, %s}' % (entry, entry))[0])

    def test_id_outside_the_range(self):
        self.assertIn('outside', self.problems(core={'32100': {'en': 'a', 'it': 'b'}})[0])
        self.assertIn('outside', self.problems(core={'x': {'en': 'a', 'it': 'b'}})[0])

    def test_unknown_file(self):
        self.assertIn('no id range', self.problems(other={})[0])

    def test_invalid_json(self):
        self.assertEqual(1, len(self.problems(core='{')))

    def test_missing_translation(self):
        self.assertTrue(self.problems(core={'32000': {'en': 'a'}}))
        self.assertTrue(self.problems(core={'32000': {'en': 'a', 'it': ' '}}))
        self.assertTrue(self.problems(core={'32000': 'a'}))

    def test_placeholders(self):
        self.assertTrue(self.problems(core={'32000': {'en': '{} of {}', 'it': '{}'}}))
        self.assertTrue(self.problems(core={'32000': {'en': '{a}', 'it': '{b}'}}))
        self.assertTrue(self.problems(core={'32000': {'en': '{', 'it': '{'}}))
        self.assertFalse(self.problems(core={'32000': {'en': '{0} {1}', 'it': '{1} {0}'}}))

    def test_render(self):
        strings = {32001: {'en': 'Say "hi"\n\\', 'it': 'Perché'}}
        self.assertIn('msgctxt "#32001"\nmsgid "Say \\"hi\\"\\n\\\\"\nmsgstr ""\n', make_strings.render(strings, 'en'))
        self.assertIn('msgstr "Perché"\n', make_strings.render(strings, 'it'))

    def test_outdated(self):
        strings = {32001: {'en': 'a', 'it': 'à'}}
        self.assertEqual(2, len(make_strings.outdated(strings, self.folder)))
        make_strings.write(strings, self.folder)
        self.assertEqual([], make_strings.outdated(strings, self.folder))
        strings[32001]['it'] = 'b'
        self.assertEqual([make_strings.po_path('it', self.folder)], make_strings.outdated(strings, self.folder))


class ProjectStringsTest(unittest.TestCase):
    def test_sources_are_valid_and_po_files_up_to_date(self):
        strings, problems = make_strings.load()
        self.assertEqual([], problems)
        self.assertEqual([], make_strings.outdated(strings), 'run tools/make_strings.py')


class SettingsTest(unittest.TestCase):
    def setUp(self):
        self.root = ElementTree.parse(SETTINGS).getroot()
        self.settings = {s.get('id'): s for s in self.root.iter('setting')}
        self.strings = make_strings.load()[0]

    def of_type(self, kind):
        return {i: s for i, s in self.settings.items() if s.get('type') == kind}

    def test_booleans(self):
        booleans = self.of_type('boolean')
        self.assertEqual(BOOLEANS, set(booleans))
        off = {i for i, s in booleans.items() if s.findtext('default') != 'true'}
        self.assertEqual({'log_speech'}, off)

    def test_integers(self):
        integers = self.of_type('integer')
        self.assertEqual(set(INTEGERS), set(integers))
        for setting_id, (default, low, high) in INTEGERS.items():
            values = [int(o.text) for o in integers[setting_id].iter('option')]
            self.assertEqual(default, int(integers[setting_id].findtext('default')))
            self.assertIn(default, values)
            self.assertEqual((low, high), (min(values), max(values)))

    def test_buttons(self):
        self.assertEqual({'NotifyAll(service.nvda.screenreader,%s)' % command
                          for command in ('HELP', 'INSTALL_KEYMAP', 'REMOVE_KEYMAP')},
                         {s.findtext('data') for s in self.of_type('action').values()})

    def test_only_technical_settings_are_advanced(self):
        self.assertEqual({'log_speech', 'poll_interval'},
                         {i for i, s in self.settings.items() if s.findtext('level') == '2'})

    def test_labels_and_help_exist_and_labels_are_unique(self):
        labels = []
        for setting in self.settings.values():
            self.assertIn(int(setting.get('help')), self.strings)
            labels.append(self.strings[int(setting.get('label'))]['en'])
        self.assertEqual(len(labels), len(set(labels)))
        for element in self.root.iter():
            if element.tag in ('category', 'option'):
                self.assertIn(int(element.get('label')), self.strings)
            if element.tag == 'heading':
                self.assertIn(int(element.text), self.strings)

    def test_shortcuts_named_in_the_help_are_the_real_ones(self):
        keys = {command: key.upper() for command, key, _, _ in keymap.SHORTCUTS}
        for string_id, command in ((32211, 'TOGGLE_SPEECH'), (32223, 'ITEM_DETAILS')):
            for text in self.strings[string_id].values():
                self.assertEqual([keys[command]], re.findall(r'Control (F\d+)', text))


if __name__ == '__main__':
    unittest.main()
