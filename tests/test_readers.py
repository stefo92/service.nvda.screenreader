import re
import time
from unittest import mock

from tests import base  # first: it sets the import path
import xbmc
import xbmcaddon
import xbmcgui

from resources.lib import readers, skinxml
from resources.lib.readers import controls, dialogs, get_reader, items, keyboard, secrets, strings
from resources.lib.readers.dialogs import ProgressReader
from resources.lib.readers.settings import SettingsReader


class FakeControl:
    def __init__(self, label2='', text=''):
        self._label2, self._text = label2, text

    def getLabel2(self):
        return self._label2

    def getText(self):
        return self._text


class ControlButton(FakeControl):
    pass


class ControlEdit(FakeControl):
    pass


class FakeSkin:
    def __init__(self, types=None, labels=None, values=None, variables=None, texts=()):
        self.types, self.labels, self.values = types or {}, labels or {}, values or {}
        self.variables, self._texts = variables or {}, list(texts)

    def control_type(self, control_id):
        return self.types.get(control_id)

    def control_label(self, control_id):
        return self.labels.get(control_id, '')

    def control_value(self, control_id):
        return self.values.get(control_id, '')

    def item_texts(self, container_id):
        return []

    def texts(self, exclude_ids=()):
        return self._texts

    def resolve(self, text, container_id=None):
        return self.variables.get(text, '')


class ReaderTestCase(base.TestCase):
    def setUp(self):
        super().setUp()
        self.skin = FakeSkin()
        self.controls = {}
        test = self

        class Window:
            def __init__(self, window_id=0):
                pass

            def getControl(self, control_id):
                if control_id not in test.controls:
                    raise RuntimeError('Unknown control type for python')
                return test.controls[control_id]

        for patch in (mock.patch.object(skinxml, 'get_window', lambda xmlfile: self.skin),
                      mock.patch.object(xbmcgui, 'Window', Window)):
            patch.start()
            self.addCleanup(patch.stop)
        secrets._hidden_labels.clear()
        xbmc.strings[733] = 'Password'
        xbmcaddon.settings.update(speak_roles=True, speak_position=True, speak_descriptions=True,
                                  echo_characters=True, speak_progress=True)
        xbmcaddon.strings.update({
            items.POSITION: '{} of {}', strings.BUTTON: 'button', strings.CHECKBOX: 'check box', strings.EDIT: 'edit',
            strings.SLIDER: 'slider', strings.SPINNER: 'spin button', strings.FOLDER: 'folder',
            strings.CHECKED: 'checked', strings.NOT_CHECKED: 'not checked', strings.SELECTED: 'selected',
            strings.NOT_SELECTED: 'not selected', strings.WATCHED: 'watched', strings.PARENT: 'Parent folder',
            strings.HIDDEN: 'hidden', strings.EMPTY: 'empty', strings.EPISODE_NUMBER: 'season {} episode {}',
            strings.PERCENT_WATCHED: '{}% watched', strings.TIMES: '{} to {}', strings.UNNAMED: 'No name',
            strings.CHARACTER_TYPED: 'character typed', strings.CHARACTER_DELETED: 'character deleted',
            strings.DELETED: '{} deleted', strings.CAPITAL: 'capital {}', strings.PERCENT: '{}%',
            strings.RECORDING: 'recording', strings.MAIN_MENU: 'Main menu', strings.CATEGORY: 'category',
            strings.EMPTY_LIST: 'Empty list', strings.EPISODES_LEFT: '{} of {} episodes to watch',
            strings.SYMBOL_NAMES['.']: 'period', strings.SEEK_BAR: 'Seek bar', strings.LOADING: 'Loading',
        })

    def show(self, control_id, text, window_id=None):
        xbmc.labels.update({'System.CurrentControl': text, 'System.CurrentControlID': str(control_id)})
        if window_id:
            xbmcgui.window_id = window_id

    def show_item(self, control_id, current, total, **fields):
        self.show(control_id, fields.get('Label', ''))
        prefix = 'Container({}).'.format(control_id)
        for key in [k for k in xbmc.labels if k.startswith(prefix)]:
            del xbmc.labels[key]
        xbmc.labels.update({prefix + 'CurrentItem': str(current), prefix + 'NumItems': str(total)})
        for name, value in fields.items():
            xbmc.labels['{}ListItem.{}'.format(prefix, name)] = value


class ListTest(ReaderTestCase):
    def test_media_items(self):
        reader = get_reader(10025)
        xbmc.labels.update({'Container.FolderPath': 'videodb://recentlyaddedepisodes/', 'Container.FolderName': 'New'})
        self.show_item(50, 0, 3, Label='..')
        self.assertEqual(['New, Parent folder'], reader.focus(50).texts())
        self.show_item(50, 1, 3, Label='Show - 1x02. [B]Two[/B]', Title='Two', DBType='episode', Season='1', Episode='2',
                       TVShowTitle='Show', Overlay='OverlayWatched.png')
        self.assertEqual(['Two', 'watched', 'Show, season 1 episode 2', '1 of 3'], reader.focus(50).texts())
        self.show_item(50, 2, 3, Label='Film', DBType='movie', Year='2001', PercentPlayed='33')
        self.assertEqual(['Film', '2001, 33% watched', '2 of 3'], reader.focus(50).texts())
        self.show_item(50, 3, 3, Label='A series', DBType='tvshow', **{
            'Property(TotalEpisodes)': '5', 'Property(UnWatchedEpisodes)': '2'})
        self.assertEqual(['A series', '2 of 5 episodes to watch', '3 of 3'], reader.focus(50).texts())

    def test_the_same_item_of_another_folder_is_another_item(self):
        reader = get_reader(10025)
        self.show_item(50, 0, 3, Label='..')
        xbmc.labels['Container.FolderPath'] = 'a'
        first = reader.focus(50)
        self.assertEqual(first.key, reader.focus(50).key)
        xbmc.labels['Container.FolderPath'] = 'b'
        self.assertNotEqual(first.key, reader.focus(50).key)

    def test_selection_changes_only_the_value(self):
        reader = get_reader(12000)
        self.show_item(3, 1, 2, Label='a')
        first = reader.focus(3)
        self.assertEqual('', first.value)
        xbmc.conds['Container(3).ListItem.IsSelected'] = True
        second = reader.focus(3)
        xbmc.conds.clear()
        third = reader.focus(3)
        self.assertEqual(['selected', 'not selected'], [second.value, third.value])
        self.assertEqual([first.key] * 2, [second.key, third.key])
        self.show_item(3, 2, 2, Label='b')
        self.assertEqual('', reader.focus(3).value)

    def test_item_that_changes_while_being_described_is_skipped(self):
        reader = get_reader(12000)
        self.show_item(3, 1, 2, Label='a')

        def move(element):
            self.show_item(3, 2, 2, Label='b')
            return 'details of b'
        with mock.patch.object(reader, 'description', move):
            self.assertIsNone(reader.focus(3))
        self.assertEqual(['b', '2 of 2'], reader.focus(3).texts())

    def test_list_that_empties_while_being_described_is_skipped(self):
        reader = get_reader(10040)
        self.show_item(50, 1, 2, Label='a')

        def empty(element):
            xbmc.labels.clear()
            xbmc.conds.clear()
            return ''
        with mock.patch.object(reader, 'description', empty):
            self.assertIsNone(reader.focus(50))
        self.show_item(50, 1, 1, Label='b')
        self.assertIn('b', reader.focus(50).label)

    def test_widget_name_when_the_list_changes(self):
        reader = get_reader(10000)
        self.show_item(9000, 1, 12, Label='Movies')
        self.assertEqual('Movies', reader.focus(9000).label)
        xbmc.labels['Control.GetLabel(5100666)'] = 'In progress'
        self.show_item(5100, 1, 2, Label='Film')
        self.assertEqual('In progress, Film', reader.focus(5100).label)
        self.assertEqual('In progress, Film', reader.focus(5100).label)  # stable while the focus stays
        self.show_item(5100, 2, 2, Label='Other')
        self.assertEqual('Other', reader.focus(5100).label)
        self.show_item(9000, 1, 12, Label='Movies')
        self.assertEqual('Main menu, Movies', reader.focus(9000).label)

    def test_live_tv(self):
        reader = get_reader(10700)
        xbmc.labels['Container.FolderPath'] = 'pvr://channels/tv/All/'
        xbmc.conds['Container(50).ListItem.IsRecording'] = True
        self.show_item(50, 1, 9, Label='Rai 1', ChannelName='Rai 1', ChannelNumberLabel='1', Title='News',
                       StartTime='20:00', EndTime='20:30')
        self.assertEqual(['1 Rai 1', 'recording', 'News, 20:00 to 20:30', '1 of 9'], reader.focus(50).texts())

    def test_guide_programmes_with_the_same_title_differ(self):
        reader = get_reader(10702)
        xbmc.labels['Container.FolderPath'] = 'pvr://guide/tv/'
        self.show_item(10, 1, 9, Label='News', ChannelName='Rai 1', StartTime='20:00', EndTime='20:30')
        first = reader.focus(10)
        self.assertEqual('Rai 1, 20:00 to 20:30', first.description)
        xbmc.labels['Container(10).ListItem.StartTime'] = '21:00'
        self.assertNotEqual(first.key, reader.focus(10).key)

    def show_programme(self, channel, title, start, hours=1, day='Monday', **fields):
        """What Kodi 21 really answers in the grid of the guide; `start` is relative to now, in hours."""
        self.show_item(50, '', 5, Label=channel, Title='On air')
        self.show(50, title)
        for key in [k for k in xbmc.labels if k.startswith('ListItem.')]:
            del xbmc.labels[key]
        utc = time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime(time.time() + start * 3600))
        fields.update(Title=title, Label=title, ChannelName=channel, ChannelNumberLabel='2', StartDate=day,
                      StartTime='s%s' % start, EndTime='e%s' % start, Duration='%02d:00:00' % hours,
                      FolderPath='pvr://guide/0002/%s.epg' % utc)
        xbmc.labels.update({'ListItem.' + name: value for name, value in fields.items()})

    def test_guide_grid(self):
        xbmc.labels['System.Date'] = 'Monday'
        xbmc.strings.update({items.NOW: 'Now', items.NO_INFORMATION: 'No information available'})
        for window in (10702, 10707):
            reader = get_reader(window)
            self.show_programme('Rai 2', 'Quiz', -.5)
            self.assertEqual(['2 Rai 2, Quiz', 'Now, s-0.5 to e-0.5'], reader.focus(50).texts())
            # Right: same title and channel, another programme.
            self.show_programme('Rai 2', 'Quiz', .5, EpisodeName='Part 2')
            self.assertEqual(['Quiz', 'Part 2, s0.5 to e0.5'], reader.focus(50).texts())
            self.assertIs(reader.focus(50), reader.focus(50))
            # Another day, spoken once.
            self.show_programme('Rai 2', 'News', 9, day='Tuesday', Plot='The plot')
            self.assertEqual(['News', 'Tuesday, s9 to e9'], reader.focus(50).texts())
            self.assertIn('The plot', reader.item_details(50))
            self.show_programme('Rai 2', 'Film', 10, day='Tuesday')
            self.assertEqual(['Film', 's10 to e10'], reader.focus(50).texts())
            # Down: another channel, which has no guide.
            self.show_programme('Local', '', -5, hours=42, day='Tuesday')
            self.assertEqual(['2 Local, No information available'], reader.focus(50).texts())

    def world_live_tv(self, name, window=13000):
        xbmc.labels['Window.Property(xmlfile)'] = r'C:\addons\plugin.video.wltvhelper\resources\%s' % name
        return get_reader(window)

    def test_buttons_of_world_live_tv(self):
        xbmcaddon.strings.update({strings.MOVE_UP: 'Move up', strings.ADD_LIST: 'Add a list'})
        reader = self.world_live_tv('ListMaker.xml')
        self.skin.types.update({control: 'button' for control in (22, 32, 41, 42, 99, 101, 102, 103, 104, 105, 106, 201)})
        self.show_item(100, 2, 3, Label='Two')
        self.assertEqual('Two', reader.focus(100).label.split(', ')[-1])
        self.show(101, '')
        focus = reader.focus(101)
        self.assertEqual(('Move up', 'Two, 2 of 3'), (focus.label, focus.value))
        xbmc.labels.update({'Container(100).ListItem.Label': 'One', 'Container(100).CurrentItem': '1'})
        now = reader.focus(101)
        self.assertEqual((focus.key, 'One, 1 of 3'), (now.key, now.value))
        self.show_item(100, 3, 3, Label='')
        self.assertEqual('Add a list', reader.focus(100).label.split(', ')[-1])
        for name, buttons in (('ListMaker.xml', (99, 101, 102, 103, 104, 105, 106, 201)),
                              ('CompileDialog.xml', (22, 32, 41, 42)), ('ListModeSelection.xml', (99,))):
            self.assertEqual(set(buttons), set(self.world_live_tv(name).names))

    def test_selected_lists_of_world_live_tv(self):
        xbmcaddon.strings[strings.PARTLY_SELECTED] = 'partly selected'
        reader = self.world_live_tv('ListMaker.xml')
        for selected, spoken in (('selected', 'selected'), ('partial', 'partly selected'), ('unselected', '')):
            self.show_item(200, len(selected), 20, **{'Label': 'Italy', 'Property(selected)': selected})
            self.assertEqual(spoken, reader.focus(200).value)
        reader = self.world_live_tv('ListSelection.xml')
        self.show_item(1, 1, 2, **{'Label': 'Italy', 'Art(icon)': 'selected.png'})
        self.assertEqual('selected', reader.focus(1).value)
        self.show_item(1, 2, 2, **{'Label': 'France', 'Art(icon)': 'unselected.png'})
        self.assertEqual('', reader.focus(1).value)
        self.assertIsInstance(get_reader(13000), type(reader))
        xbmc.labels['Window.Property(xmlfile)'] = 'other.xml'
        self.assertNotIsInstance(get_reader(13000), type(reader))

    def test_channel_manager(self):
        reader = get_reader(10604)
        self.show_item(20, 2, 5, **{'Label': 'Rai 2', 'Title': 'Quiz', 'ChannelName': 'Rai 2', 'Property(Name)': 'Rai 2',
                                    'Property(ActiveChannel)': 'false'})
        xbmcaddon.strings[strings.DISABLED] = 'disabled'
        self.assertEqual(['Rai 2', 'disabled', '2 of 5'], reader.focus(20).texts())

    def test_names_of_live_tv_folders(self):
        reader = get_reader(10700)
        for name, spoken in (('All channels@-1', 'All channels'), ('tv', ''), ('Sport', 'Sport')):
            xbmc.labels['Container.FolderName'] = name
            self.assertEqual(spoken, reader.folder_name())

    def test_information_over_the_video(self):
        xbmc.strings[19031] = 'Next'
        xbmc.labels.update({'VideoPlayer.' + name: value for name, value in {
            'ChannelName': 'Rai 2', 'Title': 'Quiz', 'StartTime': '17:00', 'EndTime': '18:00', 'Plot': 'The plot',
            'NextTitle': 'News', 'NextStartTime': '18:00', 'NextEndTime': '18:30'}.items()})
        reader = get_reader(10142)
        self.assertEqual(['Rai 2', 'Quiz', '17:00 to 18:00', 'The plot', 'Next: News, 18:00 to 18:30'], reader.intro())
        self.show(1, '')
        self.assertIsNone(reader.focus(1))

    def test_plot_button_of_a_programme(self):
        self.skin.types[61] = 'button'
        xbmc.strings[207] = 'Plot'
        self.show(61, '')
        self.assertEqual('Plot', get_reader(10600).focus(61).label)

    def test_recording_starts_in_the_guide_grid(self):
        reader = get_reader(10702)
        self.show_programme('Rai 2', 'Quiz', -.5)
        first = reader.focus(50)
        xbmc.conds['ListItem.IsRecording'] = True
        now = reader.focus(50)
        self.assertEqual((first.key, 'recording'), (now.key, now.value))

    def test_brackets_and_empty_labels(self):
        self.assertEqual('My add-ons', controls.strip_brackets('[My add-ons]'))
        self.assertEqual('Movie: Alpha (2001)', controls.strip_brackets('[Movie] Alpha (2001)'))
        reader = get_reader(12000)
        self.show_item(3, 0, 0)
        self.assertEqual('Empty list', reader.focus(3).label)
        self.show_item(3, 1, 1)
        self.assertEqual('No name', reader.focus(3).label)

    def test_settings_are_honored(self):
        xbmcaddon.settings.update(speak_roles=False, speak_position=False, speak_descriptions=False)
        reader = get_reader(10025)
        self.show_item(50, 1, 3, Label='Folder', Label2='x')
        xbmc.conds['Container(50).ListItem.IsFolder'] = True
        self.assertEqual(['Folder'], reader.focus(50).texts())


class SettingsTest(ReaderTestCase):
    WINDOW = 10032

    def setUp(self):
        super().setUp()
        self.reader = get_reader(self.WINDOW)
        xbmcgui.window_id = self.WINDOW
        xbmc.labels.update({'Container(5).CurrentItem': '2', 'Container(5).NumItems': '7'})

    def read(self, control_id, text, help_text=''):
        self.show(control_id, text)
        xbmc.labels['Control.GetLabel(6)'] = help_text
        return self.reader.focus(control_id)

    def test_check_box_speaks_only_its_new_value(self):
        on = self.read(-180, '- Subtitles (*)', 'Shows them')
        off = self.read(-180, '- Subtitles ( )', 'Shows them')
        self.assertEqual(['Subtitles', 'check box', 'checked', 'Shows them', '2 of 7'], on.texts())
        self.assertEqual((on.key, 'not checked'), (off.key, off.value))

    def test_spinner_and_slider(self):
        self.assertEqual(['Zoom', 'spin button', '0 %', '2 of 7'], self.read(-179, 'Zoom (0 %)').texts())
        first = self.read(-178, 'Volume 5')
        self.assertEqual(['Volume', 'slider', '5', '2 of 7'], first.texts())
        self.assertEqual((first.key, '10'), (self.read(-178, 'Volume 10').key, self.reader.focus(-178).value))
        self.assertEqual('0.0 to 10.0', self.read(-177, 'Rating 0.0 to 10.0').value)
        self.assertEqual('Amplification', self.read(-176, 'Amplification 0.0 dB').label)

    def test_value_of_a_list_of_choices(self):
        self.controls[-179] = ControlButton(label2='[B]Estuary[/B]')
        self.assertEqual(['Skin', 'button', 'Estuary', '2 of 7'], self.read(-179, 'Skin').texts())

    def test_objects_of_kodi_are_used_once_per_focus_change(self):
        self.controls[-179] = control = ControlButton(label2='Estuary')
        with mock.patch.object(control, 'getLabel2', return_value='Estuary') as method:
            for _ in range(5):
                self.assertEqual('Estuary', self.read(-179, 'Skin').value)
        self.assertEqual(1, method.call_count)

    def test_objects_of_kodi_are_not_touched_while_the_window_closes(self):
        self.controls[-179] = control = ControlButton(label2='Estuary')
        xbmcgui.window_id = 10000
        with mock.patch.object(control, 'getLabel2') as method:
            self.read(-179, 'Skin')
        method.assert_not_called()
        xbmcgui.window_id = self.WINDOW
        self.assertEqual('Estuary', self.read(-179, 'Skin').value)

    def test_edit_fields_and_passwords(self):
        self.controls.update({-175: ControlEdit(text='kodi'), -174: ControlEdit(text='secret'), -173: ControlEdit()})
        self.assertEqual('kodi', self.read(-175, '- Username').value)
        self.assertEqual('hidden', self.read(-174, '- Password').value)
        self.assertEqual('hidden', self.read(-174, '- Password').value)
        self.assertEqual('empty', self.read(-173, 'Name').value)

    def test_password_with_an_innocent_label(self):
        answer = '{"result": {"settings": [{"label": "Code word", "control": {"hidden": true}}]}}'
        self.controls[-175] = ControlEdit(text='secret')
        with mock.patch.object(xbmc, 'executeJSONRPC', return_value=answer):
            self.assertEqual('hidden', self.read(-175, 'Code word').value)

    def test_unreadable_definition_hides_the_text(self):
        self.controls[-175] = ControlEdit(text='secret')
        with mock.patch.object(xbmc, 'executeJSONRPC', return_value='?'):
            self.assertEqual('hidden', self.read(-175, 'Anything').value)

    def test_categories(self):
        xbmc.labels.update({'Container(3).CurrentItem': '1', 'Container(3).NumItems': '5'})
        self.assertEqual(['Skin', 'category', '1 of 5'], self.read(-200, 'Skin').texts())

    def test_focus_that_moves_while_being_read_is_skipped(self):
        self.show(-179, 'Skin')
        self.assertIsNone(self.reader.focus(-180))


class ControlTest(ReaderTestCase):
    def test_osd_buttons_get_their_name_from_the_skin(self):
        reader = get_reader(12901)
        self.skin.types[70043] = 'radiobutton'
        self.skin.variables['$VAR[OSDHelpTextVar]'] = 'Information'
        self.show(70043, ' ( )')
        self.assertEqual(['Information', 'button'], reader.focus(70043).texts())

    def test_seek_bar_does_not_repeat_the_time(self):
        reader = get_reader(12901)
        self.skin.types[87] = 'button'
        self.show(87, '')
        xbmc.labels.update({'Player.Time': '00:10', 'Player.Duration': '01:00'})
        first = reader.focus(87)
        xbmc.labels['Player.Time'] = '00:11'
        self.assertEqual(first.texts(), reader.focus(87).texts())
        self.assertEqual(['Seek bar', 'slider', '00:10 / 01:00'], first.texts())

    def test_button_value_from_the_skin(self):
        reader = get_reader(10025)
        self.skin.types[6051], self.skin.values[6051] = 'button', 'List'
        self.show(6051, 'Viewtype')
        self.assertEqual(['Viewtype', 'button', 'List'], reader.focus(6051).texts())

    def test_unnamed_button_is_not_silent_but_unknown_controls_are(self):
        reader = get_reader(13000)
        self.controls[3001] = ControlButton()
        self.show(3001, '')
        self.assertEqual(['No name', 'button'], reader.focus(3001).texts())
        self.show(3002, '')
        self.assertIsNone(reader.focus(3002))
        self.assertIsNone(reader.focus(0))

    def test_invisible_redirecting_buttons_are_silent(self):
        self.show(20000, '')
        self.assertIsNone(get_reader(10000).focus(20000))

    def test_every_reader_survives_missing_data(self):
        self.skin = None
        for window_id in list(readers._READERS) + [10000, 13001, 11100, 99999]:
            reader = get_reader(window_id)
            with self.subTest(window_id=window_id, reader=type(reader).__name__):
                self.assertIsInstance(reader.title(), str)
                for control_id in (0, 1, 50, -180, -200, 5000):
                    reader.focus(control_id)
                    reader.item_details(control_id)
                for texts in (reader.intro(), reader.poll(), reader.window_details()):
                    self.assertIsInstance(texts, list)


class DialogTest(ReaderTestCase):
    def test_confirmation(self):
        reader = get_reader(10100)
        xbmc.labels.update({'Control.GetLabel(1)': 'Delete [B]it[/B]?', 'Control.GetLabel(9)': 'One[CR]two'})
        self.assertEqual('Delete it?', reader.title())
        self.assertEqual(['One\ntwo'], reader.intro())

    def test_progress(self):
        reader = ProgressReader(10101)
        xbmc.conds['Control.IsVisible(20)'] = True
        xbmc.labels.update({'Control.GetLabel(9)': 'Copying', 'System.Progressbar': '30'})
        with mock.patch.object(dialogs.time, 'time') as now:
            now.return_value = 100
            reader = ProgressReader(10101)
            reader.intro()
            self.assertEqual([], reader.poll())
            now.return_value = 103
            self.assertEqual(['30%'], reader.poll())
            now.return_value = 106
            self.assertEqual([], reader.poll())
            xbmcaddon.settings['speak_progress'] = False
            xbmc.labels['System.Progressbar'] = '90'
            self.assertEqual([], reader.poll())

    def test_busy_is_mentioned_only_when_it_lasts(self):
        with mock.patch.object(dialogs.time, 'time', return_value=100) as now:
            reader = get_reader(10138)
            self.assertEqual(('', []), (reader.title(), reader.poll()))
            now.return_value = 102
            self.assertEqual(['Loading'], reader.poll())


class TypingTest(ReaderTestCase):
    TEXT = 'Control.GetLabel(312).index(1)'

    def keyboard(self, text):
        xbmc.labels[self.TEXT] = text
        reader = get_reader(10103)
        reader.intro()
        return reader

    def type(self, reader, text):
        xbmc.labels[self.TEXT] = text
        return reader.poll()

    def test_echo(self):
        reader = self.keyboard('ab')
        self.assertEqual(['capital C'], self.type(reader, 'abC'))
        self.assertEqual(['period'], self.type(reader, 'abC.'))
        self.assertEqual(['period deleted'], self.type(reader, 'abC'))
        self.assertEqual([], reader.poll())
        with mock.patch.object(keyboard.time, 'time', return_value=keyboard.time.time() + 5):
            self.assertEqual(['abC'], reader.poll())
            self.assertEqual([], reader.poll())

    def test_password_is_never_spoken(self):
        xbmc.conds['Control.IsVisible(310)'] = True
        reader = self.keyboard('secret')
        spoken = reader.intro() + self.type(reader, 'secretX') + self.type(reader, 'secret')
        with mock.patch.object(keyboard.time, 'time', return_value=keyboard.time.time() + 5):
            spoken += reader.poll() + reader.item_details(300) + reader.window_details()
        self.assertEqual(['hidden', 'character typed', 'character deleted'], spoken[:3])
        self.assertFalse(re.search('secret|x', ' '.join(spoken), re.I))

    def test_password_known_only_from_the_heading(self):
        xbmc.labels['Control.GetLabel(311)'] = 'Enter password'
        self.assertEqual(['hidden'], self.keyboard('secret').intro())

    def test_no_echo_when_disabled(self):
        xbmcaddon.settings['echo_characters'] = False
        self.assertEqual([], self.type(self.keyboard('a'), 'ab'))

    def test_keys(self):
        reader = self.keyboard('')
        self.show(100, '.')
        self.assertEqual(['period'], reader.focus(100).texts())
        self.show(101, 'A')
        self.assertEqual(['capital A'], reader.focus(101).texts())

    def test_numeric(self):
        reader = get_reader(10109)
        xbmc.labels['Control.GetLabel(4)'] = '12:34'
        self.assertEqual(['12:34'], reader.intro())
        xbmc.labels['Control.GetLabel(4)'] = ' 5:34'
        self.assertEqual(['5:34'], reader.poll())
        xbmc.labels['Control.GetLabel(4)'] = '**'
        self.assertNotIn('*', ''.join(reader.poll()))


class SecretsTest(ReaderTestCase):
    def test_words(self):
        for label in ('Password', 'Web server password:', 'PIN', 'API key', 'Codice', 'Passwort'):
            self.assertTrue(secrets.looks_secret(label), label)
        for label in ('Spinner', 'Compass', 'Name', 'Passenger'):
            self.assertFalse(secrets.looks_secret(label), label)


if __name__ == '__main__':
    base.unittest.main()
