import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "fake")); sys.path.insert(0, os.path.dirname(HERE))
import test_core
from test_ui import FakeSession, show
from render import render
from THAMER7 import e2
from THAMER7.ui.splash import T7Splash, TICK
lang = sys.argv[1] if len(sys.argv) > 1 else "ar"
e2.CFG.language.value = lang; e2.apply_language()
clock = [1000.0]
sp = show(T7Splash(FakeSession(), clock=lambda: clock[0]))
n = 0
while not sp.done:
    render(sp, "/tmp/intro_frames/f%04d.png" % n); n += 1
    clock[0] += TICK / 1000.0
    sp.tick(); sp.anim._tick()
for k in range(12):  # hold last frame a moment
    render(sp, "/tmp/intro_frames/f%04d.png" % n); n += 1
print(n, "frames")
