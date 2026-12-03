def callFromThread(fn, *a, **k):
    return fn(*a, **k)
def callLater(t, fn, *a, **k):
    return fn(*a, **k)
