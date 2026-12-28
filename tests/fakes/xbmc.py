"""Fake xbmc for unit tests: fill `labels`, `conds`, `strings`; look at `builtins`, `logs`."""
LOGDEBUG, LOGINFO, LOGWARNING, LOGERROR = 0, 1, 2, 3
labels, conds, strings, builtins, logs, rpc = {}, {}, {}, [], [], []
def reset():
    for x in (labels, conds, strings): x.clear()
    for x in (builtins, logs, rpc): del x[:]
def getInfoLabel(k): return labels.get(k, '')
def getCondVisibility(k): return conds.get(k, False)
def getLocalizedString(i): return strings.get(i, 'k%d' % i)
def executebuiltin(c, wait=False): builtins.append(c)
def executeJSONRPC(c): rpc.append(c); return '{"id":1,"jsonrpc":"2.0","result":{}}'
def getLanguage(*a): return 'it'
def log(m, level=LOGDEBUG): logs.append((level, m))
def sleep(ms): pass
class Monitor:
    def abortRequested(self): return False
    def waitForAbort(self, t=0): return False
class Player: pass
