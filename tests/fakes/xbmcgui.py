window_id, dialog_id, focus_id = 10000, 9999, 0
def getCurrentWindowId(): return window_id
def getCurrentWindowDialogId(): return dialog_id
class Window:
    def __init__(self, i=0): self.i = i
    def getFocusId(self): return focus_id
class Dialog: pass
