class _El:
    def __init__(s,default=None,**k): s.value=default; s.default=default
    def save(s): pass
    def cancel(s): pass
class ConfigSubsection:
    pass
class ConfigYesNo(_El): pass
class ConfigSelection(_El):
    def __init__(s,default=None,choices=None): _El.__init__(s,default); s.choices=choices
class ConfigText(_El): pass
class ConfigInteger(_El): pass
class _Root: pass
config=_Root(); config.plugins=_Root(); config.osd=_Root(); config.osd.language=_El("ar_AE")
def getConfigListEntry(*a): return a
class _CF:
    def save(s): pass
configfile=_CF()
