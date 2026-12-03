import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "fake")); sys.path.insert(0, os.path.dirname(HERE))
from xml.dom import minidom
from PIL import Image
import test_core
from test_ui import FakeSession, show
from THAMER7 import e2
from THAMER7.ui import screens as S
from THAMER7.ui.main import T7Dashboard
from THAMER7.ui.theme import IMG_DIR, F
test_core.setup_fs(); e2._engine[0] = None
bad = 0; n = 0
sess = FakeSession()
from THAMER7.ui.splash import T7Splash
for cls in (T7Splash, T7Dashboard, S.T7Repair, S.T7Sort, S.T7Locks, S.T7Clean, S.T7Signal, S.T7Smart, S.T7History, S.T7Settings, S.T7CountryOrder):
    scr = show(cls(sess))
    dom = minidom.parseString(scr.skin.encode("utf-8"))
    for tag in ("ePixmap", "widget"):
        for w in dom.getElementsByTagName(tag):
            p = w.getAttribute("pixmap")
            if not p: continue
            n += 1
            ws = tuple(int(v) for v in w.getAttribute("size").split(","))
            im = Image.open(p).size
            if abs(ws[0]-im[0]) > 1 or abs(ws[1]-im[1]) > 1:
                bad += 1; print(cls.__name__, os.path.basename(p), "widget", ws, "image", im)
    if "list" in scr:
        for r in scr["list"].list:
            for it in r[1:]:
                if "png" in it and str(it["png"]).startswith(IMG_DIR):
                    n += 1
                    im = Image.open(it["png"]).size
                    if abs(it["size"][0]-im[0]) > 1 or abs(it["size"][1]-im[1]) > 1:
                        bad += 1; print(cls.__name__, "row", os.path.basename(it["png"]), it["size"], im)
print("F=%.3f %s checked=%d mismatches=%d" % (F, os.path.basename(IMG_DIR), n, bad))
