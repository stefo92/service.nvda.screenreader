import glob
import os
import shutil
import tempfile
import unittest
from unittest import mock

if __package__:
    from . import base
else:
    import base
import xbmc
import xbmcaddon
import xbmcvfs

from resources.lib import skinxml

ESTUARY = r'C:\Program Files\Kodi\addons\skin.estuary'

ADDON_XML = '''<addon id="skin.test"><extension point="xbmc.gui.skin">
<res width="1280" height="720" default="false" folder="720p"/>
<res width="1920" height="1080" default="true" folder="xml"/></extension></addon>'''


class SkinTestCase(base.TestCase):
    def setUp(self):
        super().setUp()
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root)
        self.addCleanup(xbmcvfs.paths.clear)
        xbmcvfs.paths['special://skin/'] = self.root + os.sep
        skinxml._skin = None
        self.write('addon.xml', ADDON_XML)
        self.includes('')

    def write(self, name, text):
        path = os.path.join(self.root, *name.split('/'))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as stream:
            stream.write(text)
        return path

    def includes(self, body, name='Includes.xml'):
        self.write('xml/' + name, '<?xml version="1.0" encoding="UTF-8"?><includes>%s</includes>' % body)

    def window(self, controls, name='Test.xml'):
        self.write('xml/' + name, '<window><controls>%s</controls></window>' % controls)
        return skinxml.get_window(name)

    def texts(self, controls):
        return self.window(controls).texts()


def label(text, extra='', kind='label'):
    return '<control type="%s"><label>%s</label>%s</control>' % (kind, text, extra)


class WindowTest(SkinTestCase):
    def test_missing_or_empty_name(self):
        self.assertIsNone(skinxml.get_window(''))
        self.assertIsNone(skinxml.get_window(None))
        self.assertIsNone(skinxml.get_window('Nothing.xml'))
        self.assertFalse(xbmc.logs)

    def test_window_is_cached_until_a_file_changes(self):
        window = self.window(label('One'))
        self.assertIs(window, skinxml.get_window('Test.xml'))
        path = self.write('xml/Test.xml', '<window><controls>%s</controls></window>' % label('Two'))
        os.utime(path, (1, 1))
        skinxml._skin._checked = 0
        self.assertEqual(['Two'], skinxml.get_window('Test.xml').texts())

    def test_window_appearing_later_is_found(self):
        self.assertIsNone(skinxml.get_window('Test.xml'))
        self.write('xml/Test.xml', '<window><controls>%s</controls></window>' % label('One'))
        skinxml._skin._checked = 0
        self.assertEqual(['One'], skinxml.get_window('Test.xml').texts())

    def test_default_resolution_folder_wins_and_others_are_fallbacks(self):
        self.write('720p/Test.xml', '<window><controls>%s</controls></window>' % label('Low'))
        self.write('720p/Only.xml', '<window><controls>%s</controls></window>' % label('Only low'))
        self.assertEqual(['High'], self.texts(label('High')))
        self.assertEqual(['Only low'], skinxml.get_window('Only.xml').texts())

    def test_addon_window_uses_the_includes_of_the_skin(self):
        self.includes('<include name="Title">%s</include>' % label('$PARAM[t]'))
        path = self.write('plugin/resources/skins/Default/1080i/Mine.xml', '<window><controls><include content="Title">'
                          '<param name="t" value="Hello"/></include></controls></window>')
        self.assertEqual(['Hello'], skinxml.get_window(path).texts())

    def test_broken_window_returns_none_and_logs_once(self):
        self.write('xml/Bad.xml', '<window><controls>')
        self.assertIsNone(skinxml.get_window('Bad.xml'))
        self.assertIsNone(skinxml.get_window('Bad.xml'))
        self.assertEqual(1, len([m for level, m in xbmc.logs if level == xbmc.LOGERROR]))

    def test_mistakes_forgiven_by_kodi(self):
        self.assertEqual(['Rock & Roll'], self.texts('<!-- a -- b -->' + label('Rock & Roll')))

    def test_methods_never_raise(self):
        window = self.window(label('One') + '<control type="button" id="3"/>')
        with mock.patch.object(skinxml, '_Evaluation', side_effect=ValueError):
            self.assertEqual([], window.texts())
            self.assertEqual([], window.item_texts(3))
            self.assertEqual('', window.control_label(3))
            self.assertEqual('', window.resolve('x'))
        self.assertTrue(xbmc.logs)


class ValueTest(SkinTestCase):
    def test_second_label_of_a_button(self):
        self.window('<control type="button" id="1"><label>View</label><label2>$INFO[Container.Viewmode]</label2></control>'
                    '<control type="button" id="2"><label>Plain</label></control>')
        xbmc.labels['Container.Viewmode'] = '[B]List[/B]'
        window = skinxml.get_window('Test.xml')
        self.assertEqual(['List', '', ''], [window.control_value(i) for i in (1, 2, 9)])
        self.assertEqual('View', window.control_label(1))


class IncludeTest(SkinTestCase):
    def test_nested_files_and_includes(self):
        self.includes('<include file="More.xml"/><include name="A"><include>B</include></include>')
        self.includes('<include name="B">%s</include>' % label('From B'), 'More.xml')
        self.assertEqual(['From B'], self.texts('<control type="group"><include>A</include></control>'))

    def test_parameters_defaults_and_definition(self):
        self.includes('<include name="A"><param name="x">default x</param><param name="y" default="default y"/>'
                      '<definition>%s%s</definition></include>' % (label('$PARAM[x]'), label('$PARAM[y] $PARAM[no]!')))
        self.assertEqual(['default x', 'default y !'], self.texts('<include content="A"/>'))
        self.assertEqual(['one', '2 !'], self.texts2('<include content="A"><param name="x" value="one"/>'
                                                   '<param name="y">2</param></include>'))

    def texts2(self, controls):
        return self.window(controls, 'Other.xml').texts()

    def test_undefined_parameter_passed_on_keeps_the_default(self):
        self.includes('<include name="In"><param name="x">default</param><definition>%s</definition></include>'
                      '<include name="Out"><include content="In"><param name="x" value="$PARAM[z]"/></include></include>'
                      % label('$PARAM[x]'))
        self.assertEqual(['default'], self.texts('<include content="Out"/>'))
        self.assertEqual(['given'], self.texts2('<include content="Out"><param name="z" value="given"/></include>'))

    def test_nested_content_keeps_the_parameters_of_the_caller(self):
        self.includes('<include name="Frame"><definition><control type="group"><nested/>%s</control></definition>'
                      '</include><include name="Out"><include content="Frame"><param name="p" value="inner"/>%s</include>'
                      '</include>' % (label('$PARAM[p]'), label('$PARAM[p]')))
        self.assertEqual(['outer', 'inner'],
                         self.texts('<include content="Out"><param name="p" value="outer"/></include>'))

    def test_conditional_includes_follow_the_condition(self):
        self.includes('<include name="A">%s</include><expression name="e">Cond.A</expression>' % label('A'))
        controls = '<include condition="$EXP[e]">A</include>' + label('B')
        window = self.window(controls)
        self.assertEqual(['B'], window.texts())
        xbmc.conds['[Cond.A]'] = True
        self.assertEqual(['A', 'B'], skinxml.get_window('Test.xml').texts())
        xbmc.conds.clear()
        self.assertIs(window, skinxml.get_window('Test.xml'))

    def test_recursive_and_unknown_includes(self):
        self.includes('<include name="A">%s<include>A</include></include>' % label('A'))
        self.assertEqual(['A'], self.texts('<include>A</include><include>Nothing</include>'))

    def test_defaults_come_last(self):
        self.includes('<default type="button"><label>Default</label></default>')
        window = self.window('<control type="button" id="1"/><control type="button" id="2"><label>Own</label></control>')
        self.assertEqual(['Default', 'Own'], [window.control_label(1), window.control_label(2)])

    def test_first_definition_wins(self):
        self.includes('<include name="A">%s</include><include name="A">%s</include>' % (label('1st'), label('2nd')))
        self.assertEqual(['1st'], self.texts('<include>A</include>'))


class ResolveTest(SkinTestCase):
    def check(self, expected, text, container=None, includes=''):
        self.includes(includes)
        skinxml._skin = None
        self.assertEqual(expected, self.window('').resolve(text, container))

    def test_info_with_prefix_and_suffix(self):
        xbmc.labels['A.B'] = 'x'
        self.check('(x), z', '$INFO[A.B,(,)]$COMMA $INFO[A.C,no,no]z')
        self.check('[x]', '$ESCINFO[A.B,$LBRACKET,$RBRACKET]')
        self.check('x y', '$INFO[A.B, [I],[/I]] y')

    def test_numbers_and_strings(self):
        xbmc.strings.update({5: 'Settings', 7: 'Name, first'})
        xbmcaddon.strings[32001] = 'Mine'
        xbmc.labels['A.B'] = '5'
        self.check('Settings', '5')
        self.check('5', '$INFO[A.B]')
        self.check('5', '$NUMBER[5]')
        self.check('Name, first: 5', '$INFO[A.B,$LOCALIZE[7]: ]')
        self.check('Mine', '$ADDON[plugin.video.x 32001]')

    def test_variable_values_are_tried_in_order(self):
        includes = ('<variable name="V"><value condition="C.1">one</value><value condition="$EXP[e]">two</value>'
                    '<value>5</value></variable><expression name="e">C.2 | $EXP[f]</expression>'
                    '<expression name="f">C.3</expression>')
        xbmc.strings[5] = 'five'
        self.check('<five>', '$VAR[V,<,>]', includes=includes)
        xbmc.conds['[C.2 | [C.3]]'] = True
        self.check('two', '$ESCVAR[V]', includes=includes)
        xbmc.conds['C.1'] = True
        self.check('one', '$VAR[V]', includes=includes)

    def test_recursive_or_unknown_variable(self):
        self.check('', '$VAR[V]$VAR[W]', includes='<variable name="V"><value>$VAR[V]</value></variable>')

    def test_list_item_belongs_to_the_container(self):
        xbmc.labels.update({'Container(50).ListItem.Label': 'in', 'ListItem.Label': 'out',
                            'Container(9).ListItem.Label': 'other', 'Container(50).ListItem(1).Label': 'next'})
        xbmc.conds['!String.IsEmpty(Container(50).ListItem.Label)'] = True
        text = '$INFO[ListItem.Label] $INFO[Container(9).ListItem.Label] $INFO[ListItem(1).Label]'
        self.check('in other next', text, 50)
        self.check('out other', text)
        self.check('yes', '$VAR[V]', 50, '<variable name="V"><value condition="!String.IsEmpty(ListItem.Label)">yes'
                                         '</value></variable>')

    def test_unclosed_token(self):
        self.check('$INFO[A.B', '$INFO[A.B')

    def test_expression(self):
        self.check('[C.1]', '$EXP[e]', includes='<expression name="e">C.1</expression>')


class ControlTest(SkinTestCase):
    def test_visibility_of_the_control_and_its_ancestors(self):
        controls = ('<control type="group"><visible>C.1</visible><control type="group">%s%s</control></control>' % (
            label('A', '<visible>C.2</visible><visible>C.3</visible>'), label('B')))
        window = self.window(controls)
        self.assertEqual([], window.texts())
        xbmc.conds.update({'C.1': True, 'C.2': True})
        self.assertEqual(['B'], window.texts())
        xbmc.conds['C.3'] = True
        self.assertEqual(['A', 'B'], window.texts())

    def test_controls_hidden_by_code(self):
        window = self.window('<control type="group" id="7">%s</control>' % label('A'))
        self.assertEqual(['A'], window.texts())
        xbmc.conds['!Control.IsVisible(7)'] = True
        self.assertEqual([], window.texts())

    def test_condition_is_evaluated_once_per_call(self):
        window = self.window(label('A', '<visible>C.1</visible>') + label('B', '<visible>C.1</visible>'))
        with mock.patch.object(skinxml, 'cond', return_value=True) as cond:
            self.assertEqual(['A', 'B'], window.texts())
        self.assertEqual(1, cond.call_count)

    def test_programmatic_label_wins(self):
        window = self.window('<control type="label" id="1"><label>Skin</label></control>'
                             '<control type="textbox" id="2"/>')
        self.assertEqual(['Skin'], window.texts())
        xbmc.labels.update({'Control.GetLabel(1)': 'Heading', 'Control.GetLabel(2)': 'Message'})
        self.assertEqual(['Heading', 'Message'], window.texts())
        self.assertEqual(['Message'], window.texts(exclude_ids=[1]))

    def test_texts_skips_decoration_lists_and_buttons(self):
        controls = ''.join([label('\u2022'), label('\ue001'), label('[B]Title[/B]'), label('Title'),
                            label('hidden', '<textcolor>00FFFFFF</textcolor>'), label('no font', '<font/>'),
                            label('Ok', kind='button'), label('Box', kind='textbox'),
                            '<control type="fadelabel"><label>One</label><label>Two</label></control>',
                            '<control type="list" id="5"><focusedlayout>%s</focusedlayout></control>' % label('item')])
        self.assertEqual(['Title', 'Box', 'One', 'Two'], self.texts(controls))

    def test_type_and_label(self):
        xbmc.labels['Control.GetLabel(5)'] = 'focused item'
        window = self.window(
            '<control type="group"><control type="radiobutton" id="1"><label>Shuffle</label></control></control>'
            '<control type="edit" id="2"><hinttext>Search</hinttext></control>'
            '<control type="togglebutton" id="3"><label>Play</label><altlabel>Pause</altlabel>'
            '<usealttexture>P.1</usealttexture></control><control type="list" id="5"/>')
        self.assertEqual(['radiobutton', 'edit', 'togglebutton', None],
                         [window.control_type(i) for i in (1, 2, 3, 99)])
        self.assertEqual(['Shuffle', 'Search', 'Play', '', ''], [window.control_label(i) for i in (1, 2, 3, 5, 99)])
        xbmc.conds['P.1'] = True
        self.assertEqual('Pause', window.control_label(3))

    def test_state_added_by_kodi_to_radiobuttons_is_removed(self):
        window = self.window('<control type="radiobutton" id="1"/>')
        for state in ' *':
            xbmc.labels['Control.GetLabel(1)'] = 'Shuffle (%s)' % state
            self.assertEqual('Shuffle', window.control_label(1))

    def test_symbols_are_kept_when_they_are_all_there_is(self):
        window = self.window('<control type="button" id="1"><label>;</label></control><control type="list" id="5">'
                             '<focusedlayout>%s</focusedlayout></control>' % label('$INFO[ListItem.Label]'))
        xbmc.labels['Container(5).ListItem.Label'] = '..'
        self.assertEqual((';', ['..']), (window.control_label(1), window.item_texts(5)))

    def test_repeated_id_means_the_visible_control(self):
        window = self.window(label('A', '<visible>C.1</visible>').replace('">', '" id="4">', 1)
                             + '<control type="edit" id="4"><label>B</label></control>')
        self.assertEqual(('edit', 'B'), (window.control_type(4), window.control_label(4)))
        xbmc.conds['C.1'] = True
        self.assertEqual(('label', 'A'), (window.control_type(4), window.control_label(4)))

    def test_fallback(self):
        self.assertEqual(['k9'], self.texts('<control type="label"><label fallback="9">$INFO[A.B]</label></control>'))

    def test_item_texts(self):
        window = self.window(
            '<control type="panel" id="50"><itemlayout>%s</itemlayout><focusedlayout condition="C.1">%s</focusedlayout>'
            '<focusedlayout>%s<control type="group"><visible>!String.IsEmpty(ListItem.Label2)</visible>%s</control>%s'
            '</focusedlayout></control>' % (
                label('unfocused'), label('special'), label('$INFO[ListItem.Label]'), label('$INFO[ListItem.Label2]'),
                label('$INFO[ListItem.Label]')))
        xbmc.labels.update({'Container(50).ListItem.Label': 'Film', 'Container(50).ListItem.Label2': '2020'})
        self.assertEqual(['Film'], window.item_texts(50))
        xbmc.conds['!String.IsEmpty(Container(50).ListItem.Label2)'] = True
        self.assertEqual(['Film', '2020'], window.item_texts(50))
        xbmc.conds['C.1'] = True
        self.assertEqual(['special'], window.item_texts(50))
        self.assertEqual([], window.item_texts(51))


@unittest.skipUnless(os.path.isdir(ESTUARY), 'Estuary not installed')
class EstuaryTest(base.TestCase):
    def setUp(self):
        super().setUp()
        self.addCleanup(xbmcvfs.paths.clear)
        xbmcvfs.paths['special://skin/'] = ESTUARY + os.sep
        skinxml._skin = None

    def windows(self):
        for path in sorted(glob.glob(os.path.join(ESTUARY, 'xml', '*.xml'))):
            with open(path, encoding='utf-8') as stream:
                if '<window' in stream.read():
                    yield os.path.basename(path)

    def strings(self, controls):
        for control in skinxml._walk(controls):
            for text, fallback in control.labels + control.alt_labels:
                yield text
                yield fallback
            for condition in control.conditions + control.use_alt:
                yield condition
            for layout in control.layouts:
                for text in self.strings(layout.children):
                    yield text

    def check_all(self, truth):
        names = list(self.windows())
        self.assertGreater(len(names), 60)
        with mock.patch.object(skinxml, 'cond', return_value=truth), \
                mock.patch.object(skinxml, 'info', side_effect=lambda name: 'x ' + name):
            for name in names:
                window = skinxml.get_window(name)
                self.assertIsNotNone(window, name)
                for text in self.strings(window._controls):
                    self.assertNotIn('$PARAM[', text, name)
                    self.assertNotIn('$EXP[', text, name)
                texts = window.texts()
                for control_id, found in window._by_id.items():
                    window.control_type(control_id)
                    texts.append(window.control_label(control_id))
                    texts.extend(window.item_texts(control_id))
                # Estuary itself has one typo: $[COLOR button_focus]LOCALIZE[19602]
                self.assertFalse([t for t in texts if '$' in t.replace('$LOCALIZE[19602]', '')], name)
        self.assertEqual([], [m for level, m in xbmc.logs if level == xbmc.LOGERROR])

    def test_every_window_with_true_conditions(self):
        self.check_all(True)

    def test_every_window_with_false_conditions(self):
        self.check_all(False)

    def test_known_controls(self):
        self.assertEqual('button', skinxml.get_window('DialogConfirm.xml').control_type(10))
        self.assertEqual('edit', skinxml.get_window('DialogKeyboard.xml').control_type(312))
        self.assertIn('list', skinxml.get_window('Home.xml').control_type(9000))


if __name__ == '__main__':
    unittest.main()
