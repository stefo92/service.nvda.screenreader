"""Pop-up notifications.

Kodi 21 gives add-ons no way to read their text (it sits in fade labels, which neither infolabels
nor xbmcgui expose, and the event log is closed to add-ons too), so only their arrival is announced."""
from .kodi import cond, setting_bool, tr


class NoticeWatcher:
    def __init__(self):
        self._visible = False

    def poll(self):
        visible = cond('Window.IsVisible(notification)')
        appeared, self._visible = visible and not self._visible, visible
        return [tr(32010)] if appeared and setting_bool('speak_notifications') else []
