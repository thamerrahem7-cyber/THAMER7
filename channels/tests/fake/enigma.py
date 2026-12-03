class _Sz:
    def __init__(s,w,h): s._w,s._h=w,h
    def width(s): return s._w
    def height(s): return s._h
class _Desk:
    def size(s):
        import os; w=int(os.environ.get("T7_W","1920")); return _Sz(w, w*9//16)
def getDesktop(i): return _Desk()
class ePoint:
    def __init__(s,x,y): s._x,s._y=x,y
    def x(s): return s._x
    def y(s): return s._y
class eSize(ePoint): pass
class gRGB:
    def __init__(s,v): s.v=v
class gFont:
    def __init__(s,n,sz): pass
class eTimer:
    ALL=[]
    def __init__(s): s.callback=[]; s.active=False; eTimer.ALL.append(s)
    def start(s,ms,single=False): s.active=True; s.single=single
    def stop(s): s.active=False
def run_timers(n=200):
    for _ in range(n):
        act=[t for t in eTimer.ALL if t.active]
        if not act: break
        for t in act:
            if t.single: t.active=False
            for cb in list(t.callback): cb()
class eListboxPythonMultiContent:
    def __init__(s): s.items=[]
    def setFont(s,*a): pass
    def setItemHeight(s,h): pass
    def setList(s,l): s.items=l
    def invalidateEntry(s,i): pass
class iPlayableService:
    evStart,evEnd,evTunedIn,evTuneFailed=1,2,3,4
RT_HALIGN_LEFT,RT_HALIGN_RIGHT,RT_HALIGN_CENTER,RT_VALIGN_CENTER,RT_WRAP=1,2,4,8,16
class eDVBDB:
    @staticmethod
    def getInstance(): return eDVBDB()
    def reloadServicelist(s): pass
    def reloadBouquets(s): pass
class eEPGCache:
    @staticmethod
    def getInstance(): return eEPGCache()
    def lookupEvent(s,q):
        import time as _t
        now=int(_t.time())
        return [(1, now-600, 7200, u"الهلال ضد النصر"), (2, now+3600, 6300, "Real Madrid vs Barcelona"),
                (3, now+9000, 3600, u"استوديو تحليلي"), (4, now+90000, 3600, "Late game vs Other")]
class eServiceReference:
    def __init__(s,r): s.r=r
