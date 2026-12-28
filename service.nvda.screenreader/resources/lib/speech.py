"""Speech and braille through NVDA's Controller Client."""
import ctypes
import os
import struct
import time

import xbmcaddon

from . import kodi
from .textutil import unique

RETRY_SECONDS = 2
SENTENCE_END = '.!?:;,\n'


def join(texts):
    """One utterance out of several texts, with a pause between them."""
    result = ''
    for text in texts:
        if result:
            result += ' ' if result[-1] in SENTENCE_END else ', '
        result += text
    return result


def library_path():
    root = xbmcaddon.Addon(kodi.ADDON_ID).getAddonInfo('path')
    return os.path.join(root, 'resources', 'bin', 'x64', 'nvdaControllerClient.dll')


class Speech:
    def __init__(self, library=None):
        self._nvda = library or self._load()
        self._connected = False
        self._next_try = 0
        self.last = ''

    @staticmethod
    def _load():
        if struct.calcsize('P') != 8:
            kodi.log('Only 64-bit Kodi is supported')
            return None
        try:
            library = ctypes.WinDLL(library_path())
            for name in ('speakText', 'brailleMessage'):
                getattr(library, 'nvdaController_' + name).argtypes = [ctypes.c_wchar_p]
            return library
        except (OSError, AttributeError):
            kodi.log_exception('Cannot load the NVDA client library')
            return None

    def connected(self):
        """Whether NVDA is running; rechecked every now and then while it is not."""
        if self._nvda and not self._connected and time.time() >= self._next_try:
            self._next_try = time.time() + RETRY_SECONDS
            self._connected = self._nvda.nvdaController_testIfRunning() == 0
            if self._connected:
                kodi.log('Connected to NVDA')
        return self._connected

    def speak(self, texts, interrupt=True):
        """Speak a list of texts as one utterance. Returns whether there was something to say."""
        text = join(unique(texts))
        if not text:
            return False
        self.last = text
        if kodi.setting_bool('log_speech'):
            kodi.log('SPEAK [{}] interrupt={}'.format(text.replace('\n', ' / '), interrupt))
        if not is_foreground() or not self.connected():
            return True
        if interrupt:
            self._nvda.nvdaController_cancelSpeech()
        if self._nvda.nvdaController_speakText(text) != 0:
            self._connected = False
            kodi.log('Lost connection to NVDA')
        elif kodi.setting_bool('braille'):
            self._nvda.nvdaController_brailleMessage(text.replace('\n', ' '))
        return True

    def stop(self):
        if self._connected:
            self._nvda.nvdaController_cancelSpeech()

    def close(self):
        """Unload the library: a loaded file would prevent updating the add-on."""
        library, self._nvda, self._connected = self._nvda, None, False
        if isinstance(library, ctypes.CDLL):
            free = ctypes.windll.kernel32.FreeLibrary
            free.argtypes = [ctypes.c_void_p]
            free(library._handle)


def is_foreground():
    """Whether the active window belongs to this Kodi process."""
    user32 = ctypes.windll.user32
    user32.GetForegroundWindow.restype = ctypes.c_void_p
    pid = ctypes.c_ulong()
    user32.GetWindowThreadProcessId(ctypes.c_void_p(user32.GetForegroundWindow()), ctypes.byref(pid))
    return pid.value == os.getpid()
