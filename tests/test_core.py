from tests.base import TestCase, xbmcaddon

import sys
import types
from unittest import mock

import xbmc
import xbmcgui

# keymap and readers have their own tests: here only the core is under test.
from resources.lib import notices, player, speech, textutil
from resources.lib.readers.focus import Focus


class FakeNvda:
    def __init__(self, running=0):
        self.running, self.calls = running, []

    def nvdaController_testIfRunning(self): return self.running
    def nvdaController_cancelSpeech(self): self.calls.append('cancel')
    def nvdaController_speakText(self, t): self.calls.append(t); return self.running
    def nvdaController_brailleMessage(self, t): self.calls.append('braille ' + t); return 0


class TextTest(TestCase):
    def test_clean(self):
        self.assertEqual(textutil.clean('[B]Film[/B][CR][COLOR red]nuovo[/COLOR]  \u200b'), 'Film\nnuovo')
        self.assertEqual(textutil.clean('[COLOR=ff00ff00]x[/COLOR] [2020]'), 'x [2020]')
        self.assertEqual(textutil.clean('\ue001'), '')
        self.assertEqual(textutil.clean('--------'), '')
        self.assertEqual(textutil.clean('$PARAM[header_label]'), '')
        self.assertEqual(textutil.clean('A$AP [live] $5'), 'A$AP [live] $5')
        self.assertEqual(textutil.clean(None), '')

    def test_unique(self):
        self.assertEqual(textutil.unique(['A', 'a ', '', 'B']), ['A', 'B'])


class SpeechTest(TestCase):
    def speech(self, running=0, foreground=True):
        self.nvda = FakeNvda(running)
        patch = mock.patch.object(speech, 'is_foreground', lambda: foreground)
        patch.start(); self.addCleanup(patch.stop)
        return speech.Speech(self.nvda)

    def test_speaks_and_interrupts(self):
        s = self.speech()
        s.speak(['Film', 'pulsante']); s.speak(['Fine.', 'Ok'], interrupt=False)
        self.assertEqual(self.nvda.calls, ['cancel', 'Film, pulsante', 'Fine. Ok'])

    def test_braille(self):
        xbmcaddon.settings['braille'] = True
        self.speech().speak(['a\nb'])
        self.assertIn('braille a b', self.nvda.calls)

    def test_silent_in_background_or_without_nvda(self):
        self.speech(foreground=False).speak(['x']); self.assertEqual(self.nvda.calls, [])
        self.speech(running=1).speak(['x']); self.assertEqual(self.nvda.calls, [])

    def test_reconnects(self):
        s = self.speech(); s.speak(['uno']); self.nvda.running = 5; s.speak(['due'])
        self.assertFalse(s._connected)
        self.nvda.running = 0; s._next_try = 0; self.assertTrue(s.connected())

    def test_nothing_to_say_does_not_interrupt(self):
        self.assertFalse(self.speech().speak(['', '[B][/B]'])); self.assertEqual(self.nvda.calls, [])


class PlayerTest(TestCase):
    def setUp(self):
        super().setUp(); xbmcaddon.settings.update(speak_playback=True, speak_seek=True)

    def play(self, **labels):
        xbmc.conds.update({'Player.HasMedia': True, 'Player.HasVideo': True})
        xbmc.labels.update({'Player.Title': 'Film', 'Player.PlaySpeed': '1.00'}); xbmc.labels.update(labels)

    def test_start_pause_resume_stop(self):
        w = player.PlaybackWatcher(); self.assertEqual(w.poll(), [])
        self.play(); self.assertEqual(w.poll(), ['a32003', 'Film']); self.assertEqual(w.poll(), [])
        xbmc.conds['Player.Paused'] = True; xbmc.labels['Player.PlaySpeed'] = '0.00'; self.assertEqual(w.poll(), ['k112'])
        xbmc.conds['Player.Paused'] = False; xbmc.labels['Player.PlaySpeed'] = '1.00'; self.assertEqual(w.poll(), ['a32004'])
        xbmc.conds.clear(); self.assertEqual(w.poll(), ['a32002'])

    def test_start_waits_for_the_title(self):
        w = player.PlaybackWatcher(); self.play(**{'Player.Title': ''}); self.assertEqual(w.poll(), [])
        self.play(); self.assertEqual(w.poll(), ['a32003', 'Film'])

    def test_volume(self):
        for label, value in (('-24.0 dB', '60%'), ('0,0 dB', '100%'), ('-60.0 dB', '0%'), ('', '')):
            self.assertEqual(player.volume_percent(label), value)
        xbmc.labels['Player.Volume'] = '-24.0 dB'; w = player.PlaybackWatcher()
        xbmc.labels['Player.Volume'] = '-30.0 dB'; self.assertEqual(w.poll(), ['k13376', '50%'])
        xbmc.conds['Player.Muted'] = True; self.assertEqual(w.poll(), ['a32000'])

    def test_time(self):
        self.assertEqual(player.spoken_time('1:02:03'), '1 h 2 min 3 s')
        self.assertEqual(player.spoken_time('00:00'), '0 s'); self.assertEqual(player.spoken_time('x'), 'x')

    def test_seek_is_spoken_once(self):
        self.play(); w = player.PlaybackWatcher(); xbmc.conds['Player.DisplayAfterSeek'] = True; xbmc.labels['Player.Time'] = '01:30'
        self.assertEqual([t for _ in range(10) for t in w.poll()], ['1 min 30 s'])

    def test_status(self):
        self.assertEqual(player.status(), ['a32006'])


class NoticesTest(TestCase):
    def test_arrival_is_announced_once(self):
        xbmcaddon.settings['speak_notifications'] = True
        w = notices.NoticeWatcher(); self.assertEqual(w.poll(), [])
        xbmc.conds['Window.IsVisible(notification)'] = True
        self.assertEqual(w.poll(), ['a32010']); self.assertEqual(w.poll(), [])


class FakeReader:
    current = Focus('Film', 'voce', '', '', '1 di 3')
    def title(self): return 'Home'
    def intro(self): return ['intro']
    def focus(self, i): return self.current
    def poll(self): return []
    def item_details(self, i): return ['trama']
    def window_details(self): return []


class ServiceTest(TestCase):
    def setUp(self):
        super().setUp()
        self.active = True
        modules = {'resources.lib.keymap': types.ModuleType('keymap'), 'resources.lib.readers': sys.modules['resources.lib.readers']}
        sys.modules.pop('resources.lib.main', None)
        import resources.lib as package
        with mock.patch.dict(sys.modules, modules), mock.patch.object(package, 'keymap', modules['resources.lib.keymap'], create=True):
            from resources.lib import main
        sys.modules.pop('resources.lib.main', None)
        self.main = main
        main.is_foreground = lambda: self.active
        main.get_reader = lambda i: FakeReader()
        xbmcaddon.settings.update(enabled=True)
        self.said = []
        said = self.said
        class S:
            def speak(self, texts, interrupt=True):
                if any(texts): said.append((list(t for t in texts if t), interrupt))
                return any(texts)
            def stop(self): said.append('stop')
            def close(self): pass
        FakeReader.current = Focus('Film', 'voce', '', '', '1 di 3')
        self.service = main.Service(S())
        self.first = main.Service(S())
        self.service.foreground = True

    def tick(self):
        del self.said[:]; self.service.tick(); return list(self.said)

    def test_window_then_focus_then_silence(self):
        self.assertEqual(self.tick(), [(['Home', 'intro'], True), (['Film', 'voce', '1 di 3'], False)])
        self.assertEqual(self.tick(), [])

    def test_first_window_does_not_cut_the_greeting(self):
        self.first.tick()
        self.assertEqual(self.said[0], (['Home', 'intro'], False))

    def test_move_and_value_change(self):
        self.tick(); FakeReader.current = Focus('Serie', value='no', key=2)
        self.assertEqual(self.tick(), [(['Serie', 'no'], True)])
        FakeReader.current = Focus('Serie', value='sì', key=2); self.assertEqual(self.tick(), [(['sì'], True)])

    def test_closing_a_dialog_repeats_only_the_item(self):
        for dialog, expected in ((10106, [(['Film', 'voce', '1 di 3'], True)]), (10138, [])):
            self.service.forget(); xbmcgui.dialog_id = 9999; self.tick()
            xbmcgui.dialog_id = dialog; self.assertEqual(self.tick()[0], (['Home', 'intro'], True))
            xbmcgui.dialog_id = 9999; self.assertEqual(self.tick(), expected)

    def test_window_change_does_not_cut_playback_news(self):
        self.tick(); self.service.playback.poll = lambda: ['In riproduzione', 'Film']; self.tick()
        self.service.playback.poll = lambda: []; xbmcgui.window_id = 12005
        self.assertEqual(self.tick()[0], (['Home', 'intro'], False))

    def test_background_is_silent_and_return_repeats(self):
        self.tick(); self.active = False; self.assertEqual(self.tick(), [])
        self.active = True; self.assertEqual(self.tick()[0], (['Home', 'intro'], False))

    def test_commands(self):
        self.tick(); self.service.onNotification('service.nvda.screenreader', 'Other.ITEM_DETAILS', '')
        self.service.onNotification('altro', 'Other.STOP_SPEECH', '')
        self.assertEqual(self.tick(), [(['trama'], True)])
        self.service.onNotification('service.nvda.screenreader', 'Other.TOGGLE_SPEECH', '')
        self.assertEqual(self.tick(), [(['a32024'], True)]); self.assertEqual(self.tick(), [])

    def test_automatic_details(self):
        xbmcaddon.settings['auto_details_delay'] = 1; self.tick(); self.service.focus_time -= 2
        self.assertEqual(self.tick(), [(['trama'], False)]); self.assertEqual(self.tick(), [])
