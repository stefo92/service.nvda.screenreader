settings, strings = {}, {}
class Addon:
    def __init__(self, id=None): self.id = id
    def getLocalizedString(self, i): return strings.get(i, 'a%d' % i)
    def getSettingBool(self, k): return bool(settings.get(k, False))
    def getSettingInt(self, k): return int(settings.get(k, 0))
    def getSettingString(self, k): return str(settings.get(k, ''))
    getSetting = getSettingString
    def setSettingBool(self, k, v): settings[k] = v; return True
    setSettingInt = setSettingString = setSetting = setSettingBool
    def getAddonInfo(self, k): return {'path': '', 'profile': '', 'version': '1.0.0', 'id': self.id}.get(k, '')
