from fakegui import GUI
class MenuList(GUI):
    def __init__(s,l,wrap=False,content=None):
        GUI.__init__(s); s.list=l; s.l=content() if content else None; s.idx=0
    def setList(s,l): s.list=l; s.l.setList(l)
    def getSelectionIndex(s): return s.idx
    def getCurrent(s): return s.list[s.idx] if s.list else None
    def moveToIndex(s,i): s.idx=i
    def postWidgetCreate(s, instance):
        pass
