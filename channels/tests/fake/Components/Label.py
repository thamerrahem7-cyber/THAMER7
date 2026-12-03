from fakegui import GUI
class Label(GUI):
    def __init__(s,t=""): GUI.__init__(s); s.text=t
    def setText(s,t): s.text=t
    def getText(s): return s.text
