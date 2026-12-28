"""The service: watches Kodi's interface, speaks what changes, executes commands."""
import os
import queue
import threading
import time

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

from . import keymap, player
from .kodi import ADDON_ID, debug, log, log_exception, setting_bool, setting_int, tr
from .notices import NoticeWatcher
from .readers import get_reader
from .speech import Speech, is_foreground

NO_DIALOG = 9999
BUSY_DIALOGS = (10138, 10160)
ERROR_PAUSE = 1.0
NEWS_SECONDS = 1.5  # playback starting or ending also changes window: that must not cut the news


def current_window():
    dialog = xbmcgui.getCurrentWindowDialogId()
    return dialog if dialog != NO_DIALOG else xbmcgui.getCurrentWindowId()


def focused_control(window_id):
    try:
        return xbmcgui.Window(window_id).getFocusId()
    except RuntimeError:  # nothing has focus, or the window has just closed
        return 0


class Service(xbmc.Monitor):
    def __init__(self, speech=None):
        super().__init__()
        self.speech = speech or Speech()
        self.commands = queue.Queue()
        self.playback = player.PlaybackWatcher()
        self.notices = NoticeWatcher()
        self.news_time = 0
        self.foreground = False  # as if coming back to Kodi: the first window does not cut the greeting
        self.forget()

    def forget(self):
        """Makes the next check speak the current window again."""
        self.window_id = self.reader = self.focus = None
        self.below = (None, None)  # window under the current dialog, and its last focus
        self.control_id = 0
        self.focus_time = 0
        self.details_pending = False

    # Kodi callbacks: they may interrupt the loop, so they only queue work.
    def onNotification(self, sender, method, data):
        if sender == ADDON_ID:
            self.commands.put(method.split('.')[-1])

    def onScanStarted(self, library):
        self.commands.put('SCAN_STARTED')

    def onScanFinished(self, library):
        self.commands.put('SCAN_FINISHED')

    def run(self):
        log('Started')
        try:
            self.greet()
            while not self.waitForAbort(max(50, setting_int('poll_interval')) / 1000.0):
                try:
                    self.tick()
                except Exception:  # one odd window must not silence the rest
                    log_exception('Error while reading window {}'.format(self.window_id))
                    if self.waitForAbort(ERROR_PAUSE):
                        break
        finally:
            self.speech.close()
            log('Stopped')

    def greet(self):
        profile = xbmcvfs.translatePath(xbmcaddon.Addon(ADDON_ID).getAddonInfo('profile'))
        marker = os.path.join(profile, 'welcomed')
        keymap.ensure_installed()
        texts = [tr(32020)]
        if not os.path.exists(marker):
            os.makedirs(profile, exist_ok=True)
            open(marker, 'w').close()
            texts.append(tr(32021).format(keymap.shortcuts()[0][0]))  # HELP comes first
        if setting_bool('enabled'):
            self.speech.speak(texts, interrupt=False)

    def tick(self):
        self.run_commands()
        foreground = is_foreground()
        returned, self.foreground = foreground and not self.foreground, foreground
        if not setting_bool('enabled') or not (foreground or setting_bool('log_speech')):
            return
        if returned:
            self.forget()
        fresh = self.check_window(interrupt=not returned and time.time() - self.news_time > NEWS_SECONDS)
        fresh = self.check_focus(fresh) or fresh
        self.speech.speak(self.reader.poll(), interrupt=False)
        if self.speech.speak(self.playback.poll() + self.notices.poll(), interrupt=False):
            self.news_time = time.time()
        self.check_auto_details(fresh)

    def check_window(self, interrupt):
        window_id = current_window()
        if window_id == self.window_id:
            return False
        old_id, old_focus, (below_id, below_focus) = self.window_id, self.focus, self.below
        self.forget()
        self.window_id = window_id
        self.reader = get_reader(window_id)
        debug('Window {} read by {}'.format(window_id, type(self.reader).__name__))
        xbmc.sleep(60)  # labels of a window that is opening are filled in a moment later
        if window_id == below_id:  # a dialog closed: the title is not news, the focused element is
            if old_id in BUSY_DIALOGS:
                self.focus = below_focus  # after a short wait not even that, unless it changed
            return False
        if window_id == xbmcgui.getCurrentWindowDialogId():
            # Dialog over dialog: keep the one just left, so that going back is recognised.
            self.below = (old_id, old_focus)
        self.speech.speak([self.reader.title()] + list(self.reader.intro()), interrupt)
        return True

    def check_focus(self, new_window):
        self.control_id = focused_control(self.window_id)
        focus = self.reader.focus(self.control_id)
        if focus is None:
            return False
        old, self.focus = self.focus, focus
        if old and old.key == focus.key:
            if focus.value != old.value:
                self.speech.speak([focus.value])
            elif focus.label != old.label:
                self.speech.speak([focus.label])
            return False
        self.speech.speak(focus.texts(), interrupt=not new_window)
        return True

    def check_auto_details(self, fresh):
        delay = setting_int('auto_details_delay')
        if fresh:
            self.focus_time, self.details_pending = time.time(), True
        elif delay and self.details_pending and time.time() - self.focus_time >= delay:
            self.details_pending = False
            self.speech.speak(self.reader.item_details(self.control_id), interrupt=False)

    def run_commands(self):
        while not self.commands.empty():
            command = self.commands.get()
            action = getattr(self, 'do_' + command.lower(), None)
            if action:
                action()
            else:
                log('Unknown command {}'.format(command))

    def do_repeat(self):
        self.forget()
        self.check_focus(self.check_window(interrupt=True))

    def do_item_details(self):
        texts = self.reader.item_details(self.control_id) if self.reader else []
        self.speech.speak(texts or [tr(32022)])

    def do_window_details(self):
        texts = self.reader.window_details() if self.reader else []
        self.speech.speak(texts or [tr(32022)])

    def do_playback_status(self):
        self.speech.speak(player.status())

    def do_stop_speech(self):
        self.speech.stop()

    def do_toggle_speech(self):
        enabled = not setting_bool('enabled')
        xbmcaddon.Addon(ADDON_ID).setSettingBool('enabled', enabled)
        self.speech.speak([tr(32023) if enabled else tr(32024)])
        self.forget()

    def do_help(self):
        """A normal list, to be explored at one's own pace; its own thread, as it blocks until closed."""
        lines = ['{}: {}'.format(key, text) for key, text in keymap.shortcuts()]
        threading.Thread(target=xbmcgui.Dialog().select, args=(tr(32025), lines), daemon=True).start()

    def do_install_keymap(self):
        self.speech.speak([tr(32026) if keymap.install() else tr(32028)])

    def do_remove_keymap(self):
        self.speech.speak([tr(32027) if keymap.remove() else tr(32028)])

    def do_scan_started(self):
        if setting_bool('enabled') and setting_bool('speak_notifications'):
            self.speech.speak([tr(32011)], interrupt=False)

    def do_scan_finished(self):
        if setting_bool('enabled') and setting_bool('speak_notifications'):
            self.speech.speak([tr(32012)], interrupt=False)


def run():
    Service().run()
