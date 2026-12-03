class Screen(dict):
    """Mirrors the parts of Enigma2's Screen that broke on OpenATV 8: it is a dict and
    calls its own items()/keys() when the GUI is deleted."""
    def __init__(s, session): dict.__init__(s); s.session = session; s.onLayoutFinish = []; s.onClose = []
    def setTitle(s, t): s.title = t
    def deleteGUIScreen(s):
        for name, val in s.items():
            pass
        for k in s.keys():
            pass
    def close(s, *a):
        s.closed = a
        for f in list(s.onClose):
            f()
        s.deleteGUIScreen()
        cb = s.__dict__.get("_t7cb")
        if cb:
            cb(*a)
