import enigma
class Inst:
    def __init__(s): s.pos=enigma.ePoint(0,0); s.fg=None; s.bg=None
    def move(s,p): s.pos=p
    def position(s): return s.pos
    def setForegroundColor(s,c): s.fg=c
    def setBackgroundColor(s,c): s.bg=c
    def invalidate(s): pass
    def resize(s,sz): pass
class GUI:
    def __init__(s): s.instance=Inst()
def _hide(s): s.visible=False
def _show(s): s.visible=True
GUI.hide=_hide; GUI.show=_show
def _setpix(s, p): s.pix = p
Inst.setPixmap = _setpix
def _sse(s, v): s.selection_enabled = v
Inst.setSelectionEnable = _sse
