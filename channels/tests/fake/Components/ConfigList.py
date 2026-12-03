from fakegui import GUI
class _CL(GUI):
    def __init__(s,l): GUI.__init__(s); s.list=l
    def getCurrent(s): return s.list[0]
    def invalidateCurrent(s): pass
class ConfigListScreen:
    def __init__(s,l,session=None): s["config"]=_CL(l)
