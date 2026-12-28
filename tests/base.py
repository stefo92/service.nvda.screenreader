"""Import this first in every test module: it puts the fakes and the add-on on the path.
Run everything with:  python -m unittest discover -s tests -t tests"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADDON = os.path.join(ROOT, 'service.nvda.screenreader')
sys.path[:0] = [os.path.join(ROOT, 'tests', 'fakes'), ADDON, os.path.join(ROOT, 'tools')]

import xbmc
import xbmcaddon
import xbmcgui


class TestCase(unittest.TestCase):
    def setUp(self):
        xbmc.reset()
        xbmcaddon.settings.clear()
        xbmcaddon.strings.clear()
        xbmcgui.window_id, xbmcgui.dialog_id, xbmcgui.focus_id = 10000, 9999, 0
