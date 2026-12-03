class _D(object):
    """Synchronous stand-in for a Deferred: the work already ran."""
    def __init__(self, fn, a, k):
        self.ok, self.err = None, None
        try:
            self.ok = fn(*a, **k)
            self.good = True
        except Exception as e:
            self.err = e
            self.good = False
    def addCallbacks(self, cb, eb):
        if self.good:
            cb(self.ok)
        else:
            class F(object):
                pass
            f = F(); f.value = self.err
            eb(f)
        return self
    def addCallback(self, cb):
        if self.good:
            cb(self.ok)
        return self
    def addErrback(self, eb):
        return self
def deferToThread(fn, *a, **k):
    return _D(fn, a, k)
