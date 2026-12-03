class Screen(dict):
    def __init__(s,session): dict.__init__(s); s.session=session; s.onLayoutFinish=[]; s.onClose=[]
    def setTitle(s,t): s.title=t
    def close(s,*a): s.closed=a
        
