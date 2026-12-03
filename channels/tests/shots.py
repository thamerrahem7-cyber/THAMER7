# -*- coding: utf-8 -*-
import os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "fake")); sys.path.insert(0, os.path.dirname(HERE))
import test_core, enigma
from test_ui import FakeSession, show
from render import render
from THAMER7 import e2
lang = sys.argv[1] if len(sys.argv) > 1 else "ar"
out = sys.argv[2] if len(sys.argv) > 2 else "/home/claude/shots"
os.makedirs(out, exist_ok=True)
e2.CFG.language.value = lang; e2.apply_language()
test_core.setup_fs()
NS = test_core.NS
extra = [(0x500+i, NS, 0x0900, 2, 1, n, p, 12380, 0) for i, (n, p) in enumerate([
 ("Dijlah TV","Dijlah"),("Al Rasheed","Rasheed"),("Al Ekhbariya","KSA"),("Rotana Cinema","Rotana"),("Toyor Al Janah","Toyor"),
 ("Sama Dubai","DMI"),("Al Arabiya","MBC"),("Iqraa","ART"),("Fatafeat","DMI"),("Al Kass 1","Kass"),("Dubai Sports","DMI"),("Nat Geo Abu Dhabi","ADMC")])]
more = [(0x700+i, 0x01040000, 0x0030+i//3, 0x00AA, 1, n, "ARB", 11000+i*40, 0) for i, n in enumerate(
 ["Al Arabiya", "Al Hadath", "MBC Masr", "Rotana Khalijia", "Saudi Sport", "Sharjah TV"])]
more += [(0x800+i, 0x00820000, 0x0050, 0x013E, 1, n, "HB", 11766, 1) for i, n in enumerate(["Rai 1", "France 24 Arabic"])]
more += [(0x880+i, 0x01A40000, 0x0060, 0x0001, 1, n, "TRK", 11054, 0) for i, n in enumerate(["TRT Arabi", "Kurdistan 24"])]
rows = test_core.OLD + extra + more
open(test_core.ROOT + "/etc/enigma2/lamedb","w").write(test_core.make_lamedb(rows))
fav = ["#NAME Favourites (TV)"] + ["#SERVICE " + test_core.ref_of(r) for r in rows]
open(test_core.ROOT + "/etc/enigma2/userbouquet.favourites.tv","w").write("\n".join(fav) + "\n")
# realistic picons for the preview (named by service reference, like real picon packs)
from PIL import Image as PI, ImageDraw as PD, ImageFont as PF
from THAMER7.core.remap import picon_name
pal = [(200, 30, 45), (20, 110, 190), (240, 160, 20), (30, 150, 90), (120, 60, 180), (230, 90, 40)]
for i, r in enumerate(rows[:24]):
    im = PI.new("RGBA", (220, 132), (0, 0, 0, 0)); dd = PD.Draw(im)
    dd.rounded_rectangle([6, 14, 214, 118], 22, fill=pal[i % len(pal)] + (255,))
    words = r[5].replace("Al ", "").split()
    t = (words[0][:7] + (" " + words[1][:3] if len(words) > 1 else "")).upper()
    f = PF.truetype("/home/claude/src/THAMER7/fonts/t7_display.ttf", 34)
    dd.text((110, 66), t, font=f, fill=(255, 255, 255), anchor="mm")
    im.save(test_core.ROOT + "/usr/share/enigma2/picon/" + picon_name(test_core.ref_of(r)) + ".png")
e2._engine[0] = None
eng = e2.engine()
now = time.time()
for n, hrs in (("201:500:2:dca0000", 30), ("1b1d:802:2:dca0000", 22), ("10:300:2:dca0000", 14), ("300:600:2:dca0000", 9)):
    eng.add_watch(n, eng.db.get(tuple(int(x,16) for x in n.split(":"))).name, hrs*3600)
for tp, base, slope, lab in (("dca0000:600:2", 12.5, 0.0, "12054 H 27500"), ("dca0000:500:2", 13.0, -0.12, "11013 H 27500"),
                            ("dca0000:400:2", 11.2, -0.11, "11938 V 27500"), ("dca0000:300:2", 10.4, -0.01, "11900 V 27500")):
    st = eng.store["signal"].setdefault(tp, {"pos": 3530, "days": {}, "recent": [], "label": lab})
    for d in range(30):
        v = base + slope * d + (0.3 if d % 3 == 0 else -0.2)
        st["days"][time.strftime("%Y%m%d", time.localtime(now - (29 - d) * 86400))] = [v, 1, v]
for tp, pos, base, lab in (("1040000:30:aa", 260, 13.6, "11000 H 27500"), ("1040000:31:aa", 260, 12.9, "11120 H 27500"),
                           ("820000:50:13e", 130, 8.1, "11766 V 27500")):
    st = eng.store["signal"].setdefault(tp, {"pos": pos, "days": {}, "recent": [[int(now), base]], "label": lab})
    for d in range(14):
        v = base + (0.25 if d % 2 else -0.2)
        st["days"][time.strftime("%Y%m%d", time.localtime(now - (13 - d) * 86400))] = [v, 1, v]
eng.store.touch()
eng.toggle_lock("userbouquet.favourites.tv", eng.bouquet("userbouquet.favourites.tv").entries[0])
res = eng.sort_preview("userbouquet.favourites.tv", {"preset": "country_cat"})
eng.apply_sort("userbouquet.favourites.tv", res, None)
# two channels move frequency
new = list(rows)
new[0] = (0x2B2C, NS | 0x2E3A, 0x0A00, 2, 25, u"العراقية HD", "IMN", 11938, 1)
new[6] = (0x0777, NS | 0x1111, 0x0B00, 2, 1, u"الجزيرة", "JSC", 12226, 0)
new = [r for r in new if r[5] != "Al Sharqiya News"]
open(test_core.ROOT + "/etc/enigma2/lamedb","w").write(test_core.make_lamedb(new))
eng.reload_data()
for i in range(3): eng.zap_fail(test_core.ref_of(rows[4]))
s = FakeSession()
from THAMER7.ui.main import T7Dashboard
from THAMER7.ui import screens as S
def snap(scr, name):
    for _ in range(60):
        enigma.run_timers(3); time.sleep(0.03)
    p = render(scr, "%s/%s_%s.png" % (out, lang, name)); print(p)
snap(show(T7Dashboard(s)), "1_dashboard")
r = show(S.T7Repair(s)); snap(r, "2_repair")
p = show(S.T7Preview(s, "userbouquet.favourites.tv", eng.sort_preview("userbouquet.favourites.tv", e2.engine().parse_command(u"الرياضة أولاً ثم العراقية ثم السعودية" if lang=="ar" else "sports first then iraq then saudi")[0]),
    u"الرياضة أولاً ثم العراقية ثم السعودية" if lang=="ar" else "sports first then iraq then saudi",
    e2.engine().parse_command(u"الرياضة أولاً ثم العراقية ثم السعودية" if lang=="ar" else "sports first then iraq then saudi")[1], {}, "x"))
snap(p, "3_preview")
snap(show(S.T7Sort(s)), "4_sort")
c = show(S.T7Clean(s)); c.switch_tab(1); enigma.run_timers(); snap(c, "5_clean")
snap(show(S.T7Signal(s)), "6_signal")
snap(show(S.T7Locks(s)), "7_locks")
snap(show(S.T7Settings(s)), "8_settings")
pk = show(S.T7Pick(s, "country", "userbouquet.favourites.tv")); pk["list"].moveToIndex(1); pk.mark(); pk["list"].moveToIndex(0); pk.mark(); snap(pk, "9_pick_country")
snap(show(S.T7Pick(s, "scope", "userbouquet.favourites.tv")), "10_pick_sats")
snap(show(S.T7Pick(s, "category", "userbouquet.favourites.tv")), "11_pick_type")
c = show(S.T7Clean(s)); c.mark_all(); snap(c, "12_clean_dead")
snap(show(S.T7Smart(s)), "13_smart")
ed = show(S.T7Editor(s))
for i in (2, 3, 5): ed["list"].moveToIndex(i); ed.ok()
ed["list"].moveToIndex(5)
snap(ed, "14_editor")
ed._where((u"", "here")); ed["list"].moveToIndex(8)
snap(ed, "15_editor_move")
st = show(S.T7Settings(s)); st["config"].moveToIndex(1) if hasattr(st["config"], "moveToIndex") else None
bd = show(S.T7Builder(s))
for p in (("category", "sports"), ("category", "documentary"), ("category", "kids"), ("category", "religious"), ("country", "IQ")):
    bd.picks.append(p)
bd.fill(1)
snap(bd, "16_builder")
sg = show(S.T7Signal(s)); eng.record_lock(sorted(p for p, _n in eng.all_satellites())[-1], False); sg.load(); snap(sg, "17_signal")
sg.switch_tab(1); sg.switch_tab(1)
for _i in range(6): sg.tick()
snap(sg, "18_signal_live")
sg.back()
rp = show(S.T7Repair(s)); rp.load(); rp.select_all(); snap(rp, "19_repair")
cn = show(S.T7Clean(s)); cn.switch_tab(3); enigma.run_timers(); snap(cn, "20_clean_new")
snap(show(S.T7Sort(s)), "21_sort")
from THAMER7.ui import services as SV
os.makedirs(test_core.ROOT + "/media/usb", exist_ok=True)
eng.vault_backup(u"test")
for d in range(7):
    eng.store.data.setdefault("daily", {})[time.strftime("%Y%m%d", time.localtime(time.time() - d * 86400))] = {"0001:0002:0003": 3600 * (1 + d % 3)}
snap(show(T7Dashboard(s)), "22_dashboard")
snap(show(SV.T7Services(s)), "23_services")
mt = show(SV.T7Matches(s)); enigma.run_timers(); snap(mt, "24_matches")
snap(show(SV.T7Phone(s)), "25_phone")
eng.store.data["my_order"] = {"picks": [["category", "sports"], ["category", "documentary"], ["category", "kids"], ["country", "IQ"]], "headers": False}
snap(show(SV.T7Share(s)), "26_share")
kd = show(SV.T7Kids(s)); kd.on = True; kd.pin = "1234"; kd.fill(); snap(kd, "27_kids")
v = show(SV.T7Vault(s)); enigma.run_timers(); snap(v, "28_vault")
pf = show(SV.T7Profiles(s)); eng.profiles.create(u"أبو أحمد"); eng.profiles.create(u"الأطفال"); pf.fill(); snap(pf, "29_profiles")
r = show(SV.T7Report(s)); enigma.run_timers(); snap(r, "30_report")
ck = show(SV.T7Check(s)); enigma.run_timers(); snap(ck, "31_check")
pc = show(SV.T7Picons(s)); enigma.run_timers(); snap(pc, "32_picons")
import io, json as _j
from THAMER7.core import updater
class _R(io.BytesIO):
    headers = {}
_info = _j.dumps({"version": "2.0.1", "notes_ar": [u"تحديث البلجن من داخله بضغطة واحدة", u"تنبيه تلقائي عند وجود إصدار جديد", u"تحسينات في السرعة"], "notes_en": ["x"]})
updater.fetch_info.__defaults__ = (lambda url, timeout=20: _R(_info.encode("utf-8")),)
up = show(SV.T7Update(s)); enigma.run_timers(); snap(up, "33_update")
