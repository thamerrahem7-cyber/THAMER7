# -*- coding: utf-8 -*-
"""Runs every THAMER 7 screen, the monitor and the web API against stub Enigma2 modules."""
import json
import os
import sys
import time
import unittest
from xml.dom import minidom

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "fake"))
sys.path.insert(0, os.path.dirname(HERE))

import test_core  # noqa: E402  (sets THAMER7_ROOT and builds the fake filesystem helpers)
import enigma  # noqa: E402

from THAMER7 import e2  # noqa: E402
from THAMER7.core import i18n  # noqa: E402


class FakeNav(object):
	def __init__(self):
		self.event = []
		self.ref = None
		self.played = []

	def playService(self, ref):
		r = getattr(ref, "r", ref)
		self.played.append(r)
		self.ref = r if isinstance(r, str) else self.ref

	def getCurrentlyPlayingServiceOrGroup(self):
		return self.ref

	def getCurrentlyPlayingServiceReference(self):
		r = self.ref

		class R(object):
			def toString(self_):
				return r
		return R() if r else None

	def getCurrentService(self):
		class Svc(object):
			def audioTracks(self_):
				class AT(object):
					def getNumberOfTracks(s):
						return 1

					def getTrackInfo(s, i):
						class TI(object):
							def getLanguage(t):
								return "kur"
						return TI()
				return AT()

			def frontendInfo(self_):
				class FE(object):
					def getFrontendStatus(s):
						return {"tuner_locked": 1, "tuner_signal_quality_db": 1234}
				return FE()
		return Svc()


class FakeSession(object):
	def __init__(self):
		self.opened = []
		self.nav = FakeNav()

	def open(self, cls, *a, **k):
		return self.openWithCallback(None, cls, *a, **k)

	def openWithCallback(self, cb, cls, *a, **k):
		name = getattr(cls, "__name__", str(cls))
		self.opened.append(name)
		if name == "MessageBox":
			if cb:
				cb(True)
			return None
		if name == "ChoiceBox":
			if cb:
				cb(k["list"][0])
			return None
		if name == "VirtualKeyBoard":
			if cb:
				cb(u"الرياضة أولاً ثم العراقية")
			return None
		if name in ("ScanSimple", "ScanSetup"):
			if cb:
				cb()
			return None
		scr = cls(self, *a, **k)
		scr.__dict__["_t7cb"] = cb
		show(scr)
		return scr


def show(scr):
	dom = minidom.parseString(scr.skin.encode("utf-8"))  # skin must be valid XML
	for tag in ("ePixmap", "widget"):
		for w in dom.getElementsByTagName(tag):
			for attr in ("pixmap", "selectionPixmap"):
				pth = w.getAttribute(attr)
				assert not pth or os.path.exists(pth), pth
	for w in dom.getElementsByTagName("widget"):
		n = w.getAttribute("name")
		if n and n in scr and getattr(scr[n], "instance", None) is not None:
			x, y = [int(v) for v in w.getAttribute("position").split(",")]
			scr[n].instance.pos = enigma.ePoint(x, y)
	for f in scr.onLayoutFinish:
		f()
	enigma.run_timers()
	return scr



class UITests(unittest.TestCase):
	@classmethod
	def setUpClass(cls):
		test_core.setup_fs()
		e2._engine[0] = None
		cls.session = FakeSession()

	def eng(self):
		return e2.engine()

	def test_1_dashboard(self):
		from THAMER7.ui.main import T7Dashboard
		d = show(T7Dashboard(self.session))
		self.assertTrue(d["score"].getText().endswith("%"))
		self.assertEqual(d["c0_title"].getText(), i18n.S["c_repair"][0])
		d.nav(0, 1)
		d.nav(1, 0)
		enigma.run_timers()
		for i in range(8):
			d.sel_r, d.sel_c = divmod(i, 4)
			d.open_selected()
		self.assertIn("T7Settings", self.session.opened)
		# selector sits behind the selected card (RTL: visual col 0 is the 4th card)
		self.assertEqual(d.index_of(0, 3), 0)

	def test_2_repair(self):
		from THAMER7.ui.screens import T7Repair
		new = list(test_core.OLD)
		new[0] = (0x2B2C, test_core.NS | 0x2E3A, 0x0A00, 0x0002, 25, u"العراقية HD", "IMN", 11938, 1)
		with open(test_core.ROOT + "/etc/enigma2/lamedb", "w") as f:
			f.write(test_core.make_lamedb(new))
		r = show(T7Repair(self.session))
		self.assertEqual(len(r.plan), 1)
		self.assertEqual(r.sel, set([0]))
		r.toggle()
		self.assertEqual(r.sel, set())
		r.select_all()
		r.apply()
		enigma.run_timers()
		self.assertEqual(self.eng().health()["broken"], 0)
		r.scan()

	def test_3_sort(self):
		from THAMER7.ui.screens import T7Sort
		s = show(T7Sort(self.session))
		self.assertTrue(s["list"].specs[0].kw.get("header"))
		for m in list(s.meta):                       # every option can be chosen without errors
			if m is None or m[0] in ("pick",) or m not in s.meta:
				continue
			s["list"].moveToIndex(s.meta.index(m))
			s.choose()
			enigma.run_timers()
		self.assertIn("T7Preview", self.session.opened)
		self.assertIn("T7CountryOrder", self.session.opened)
		self.assertIn("MessageBox", self.session.opened)

	def test_3b_pickers(self):
		from THAMER7.ui.screens import T7Pick
		eng = self.eng()
		f = "userbouquet.favourites.tv"
		sess = FakeSession()
		p = show(T7Pick(sess, "country", f))
		self.assertEqual(p.options[0][0], "IQ")            # the country with most channels comes first
		self.assertTrue(p["list"].specs[0].kw.get("flag"))
		p.now()                                             # one press: Iraq first on all satellites
		enigma.run_timers()
		names = [eng.name_of(e) for e in eng.bouquet(eng.view_of(f)).entries if e.kind == "service"]
		self.assertIn(names[0], ("العراقية HD", "Al Iraqiya", "Al Sharqiya", "Iraqia Sport", "Rudaw", "Karbala TV", "Al Sumaria"))
		# several countries + one satellite
		p["list"].moveToIndex(1)
		p.mark()
		p["list"].moveToIndex(0)
		p.mark()
		self.assertEqual(len(p.marked), 2)
		p.go()                                              # opens the satellite scope picker
		scope = [x for x in sess.opened if x == "T7Pick"]
		self.assertEqual(len(scope), 1)
		t = show(T7Pick(sess, "category", f))
		t.mark_all()
		self.assertTrue(len(t.marked) >= 3)
		sp = show(T7Pick(sess, "satfirst", f))
		sp.mark()
		sp.now()
		enigma.run_timers()
		sc = show(T7Pick(sess, "scope", f))
		self.assertEqual(sc.marked, ["ALL"])
		sc["list"].moveToIndex(1)
		sc.mark()
		self.assertEqual(sc.marked, [sc.options[1][0]])
		sc.go()
		self.assertEqual(sc.closed, ([sc.options[1][0]],))

	def test_4_preview_apply(self):
		from THAMER7.ui.screens import T7Preview
		eng = self.eng()
		f = "userbouquet.favourites.tv"
		res = eng.sort_preview(f, {"preset": "sat_cat"})
		p = show(T7Preview(self.session, f, res, "test", [u"سطر"], {"preset": "sat_cat"}, u"وصفة"))
		p.save_recipe()
		self.assertIn(u"وصفة", eng.store["recipes"])
		p.apply()
		enigma.run_timers()
		self.assertTrue(p.closed and p.closed[0])

	def test_5_locks_clean(self):
		from THAMER7.ui.screens import T7Locks, T7Clean, T7CountryOrder
		l = show(T7Locks(self.session))
		idx = [i for i, e in enumerate(l.entries) if e is not None and e.kind == "service"][0]
		l["list"].moveToIndex(idx)
		before = len(self.eng().store.locks_for(l.bq))
		l.toggle()
		self.assertEqual(abs(len(self.eng().store.locks_for(l.bq)) - before), 1)
		self.assertIn(i18n.S["locked"][0], l["subtitle"].getText())
		l.lock_top()
		l.unlock_all()
		c = show(T7Clean(self.session))
		for _i in range(6):
			c.switch_tab(1)
			c.mark()
			c.mark_all()
			c.do_marked()
		c.clean_all()
		enigma.run_timers()
		co = show(T7CountryOrder(self.session))
		co["list"].moveToIndex(3)
		co.to_top()
		co.shift(1)
		co.save()

	def test_6_signal_smart_history_settings(self):
		from THAMER7.ui.screens import T7Signal, T7Smart, T7History, T7Settings
		eng = self.eng()
		now = time.time()
		for d in range(20):
			eng.record_signal("dca0000:500:2", 3530, 13 - d * 0.15, "11013 H 27500")
			eng.store["signal"]["dca0000:500:2"]["recent"][-1][0] = int(now - (19 - d) * 86400)
			days = eng.store["signal"]["dca0000:500:2"]["days"]
			k = time.strftime("%Y%m%d", time.localtime(now))
			v = days.pop(k)
			days[time.strftime("%Y%m%d", time.localtime(now - (19 - d) * 86400))] = v
		show(T7Signal(self.session))
		eng.add_watch("201:500:2:dca0000", "AD Sports 1", 5000)
		sm = show(T7Smart(self.session))
		sm.rebuild()
		sm.season()
		h = show(T7History(self.session))
		self.assertTrue(h.items)
		h["list"].moveToIndex(0)
		h.undo()
		st = show(T7Settings(self.session))
		st.save()

	def test_7_monitor(self):
		from THAMER7.monitor import Monitor
		m = Monitor(self.session)
		ref = "1:0:1:303:600:2:DCA0000:0:0:0:"  # Rudaw
		self.session.nav.ref = ref
		m.on_event(enigma.iPlayableService.evStart)
		m.cur_start -= 120
		m.on_event(enigma.iPlayableService.evTunedIn)
		m.sample()
		m.on_event(enigma.iPlayableService.evEnd)
		eng = self.eng()
		self.assertEqual(eng.store["langs"].get("303:600:2:dca0000"), "ku")
		self.assertGreater(eng.store["watch"]["303:600:2:dca0000"]["t"], 100)
		m.last_job = 0
		m.tick()
		m.stop()

	def test_8_web_api(self):
		from THAMER7.web.api import Api
		eng = self.eng()
		api = Api(e2.engine)
		pin = eng.store["pin"]
		code, ct, body = api.handle("GET", "/", {}, b"")
		self.assertEqual(code, 200)
		self.assertIn(b"THAMER", body)
		self.assertEqual(api.handle("GET", "/api/status", {}, b"", "000")[0], 401)
		code, ct, body = api.handle("GET", "/api/status", {}, b"", pin)
		st = json.loads(body)
		self.assertIn("health", st)
		f = st["bouquets"][0]["file"]
		code, ct, body = api.handle("GET", "/api/bouquet", {"f": f}, b"", pin)
		entries = json.loads(body)["entries"]
		order = [e["i"] for e in entries][::-1]
		code, ct, body = api.handle("POST", "/api/bouquet/order", {}, json.dumps({"f": f, "order": order}).encode(), pin)
		self.assertTrue(json.loads(body)["ok"], body)
		code, ct, body = api.handle("POST", "/api/command", {}, json.dumps({"f": f, "text": u"الأخبار أولاً"}).encode(), pin)
		d = json.loads(body)
		self.assertTrue(d["ok"], d)
		code, ct, body = api.handle("POST", "/api/apply", {}, json.dumps({"token": d["token"]}).encode(), pin)
		self.assertTrue(json.loads(body)["ok"])
		names = [e["name"] for e in json.loads(api.handle("GET", "/api/bouquet", {"f": f}, b"", pin)[2])["entries"]
			if e["kind"] in ("service", "iptv")]
		self.assertEqual(names[0], "Al Jazeera")
		for path in ("/api/repair", "/api/history", "/api/signal", "/api/clean"):
			code, ct, body = api.handle("GET", path, {}, b"", pin)
			self.assertEqual(code, 200, (path, body))
		h = json.loads(api.handle("GET", "/api/history", {}, b"", pin)[2])["items"]
		snap = [x for x in h if x["snapshot"]][0]["snapshot"]
		self.assertTrue(json.loads(api.handle("POST", "/api/undo", {}, json.dumps({"snapshot": snap}).encode(), pin)[2])["ok"])
		code, ct, body = api.handle("GET", "/api/bundle", {}, b"", pin)
		self.assertEqual(ct, "application/zip")
		for _i in range(10):
			api.handle("GET", "/api/status", {}, b"", "bad")
		self.assertEqual(api.handle("GET", "/api/status", {}, b"", pin)[0], 429)

	def test_9_plugin(self):
		from THAMER7 import plugin
		self.assertEqual(len(plugin.Plugins()), 4)
		self.assertEqual(plugin.menu("mainmenu")[0][0], "THAMER 7 Channels")

	def test_9c_editor_multi(self):
		from THAMER7.ui.screens import T7Editor
		eng = self.eng()
		sess = FakeSession()
		ed = show(T7Editor(sess))
		f0 = ed.bq
		n0 = len(ed.pos)
		self.assertGreater(n0, 5)
		ed.ok()                                       # nothing marked -> green warns
		ed.marked = set()
		ed.delete()
		self.assertEqual(sess.opened[-1], "MessageBox")
		for i in (1, 2):
			ed["list"].moveToIndex(i)
			ed.ok()
		self.assertEqual(ed.marked, set([1, 2]))
		b = eng.bouquet(ed.bq)
		gone = [eng.name_of(b.entries[ed.pos[i]]) for i in (1, 2)]
		before = [eng.name_of(e) for e in b.entries]
		ed.delete()                                   # confirm = yes
		self.assertEqual(len(ed.pos), n0 - 2)
		self.assertTrue(eng.is_copy(ed.bq) or ed.bq == f0)
		names = [eng.name_of(e) for e in eng.bouquet(ed.bq).entries]
		for g in gone:
			self.assertEqual(names.count(g), before.count(g) - (2 if gone[0] == gone[1] else 1))
		# move: last two to the top (ChoiceBox answers the first option = top)
		last = len(ed.pos) - 1
		want = [eng.name_of(eng.bouquet(ed.bq).entries[ed.pos[i]]) for i in (last - 1, last)]
		ed.mark_all(); ed.mark_all()                  # all, then none
		self.assertEqual(ed.marked, set())
		for i in (last - 1, last):
			ed["list"].moveToIndex(i)
			ed.ok()
		ed.move()
		b = eng.bouquet(ed.bq)
		self.assertEqual([eng.name_of(b.entries[k]) for k in ed.pos[:2]], want)
		# move with the cursor: mark the first, put it after the 4th
		first = eng.name_of(b.entries[ed.pos[0]])
		ed["list"].moveToIndex(0)
		ed.ok()
		ed._where((u"", "here"))
		self.assertTrue(ed.moving)
		ed["list"].moveToIndex(3)
		ed.ok()
		self.assertFalse(ed.moving)
		b = eng.bouquet(ed.bq)
		self.assertEqual(eng.name_of(b.entries[ed.pos[3]]), first)
		ed.cancel()

	def test_9d_web_multi(self):
		import json
		from THAMER7.web.api import Api
		eng = self.eng()
		api = Api(e2.engine)
		pin = eng.store["pin"]
		f = json.loads(api.handle("GET", "/api/status", {}, b"", pin)[2])["bouquets"][0]["file"]
		get = lambda: json.loads(api.handle("GET", "/api/bouquet", {"f": f}, b"", pin)[2])
		d = get()
		ents = [e for e in d["entries"] if e["kind"] in ("service", "iptv")]
		post = lambda p, x: json.loads(api.handle("POST", p, {}, json.dumps(x).encode(), pin)[2])
		r = post("/api/delete", {"f": f, "items": [ents[0]["i"], ents[1]["i"]]})
		self.assertTrue(r["ok"]); self.assertEqual(r["count"], 2)
		d2 = get()
		self.assertEqual(len([e for e in d2["entries"] if e["kind"] in ("service", "iptv")]), len(ents) - 2)
		e2s = [e for e in d2["entries"] if e["kind"] in ("service", "iptv")]
		r = post("/api/move", {"f": f, "items": [e2s[-1]["i"]], "to": "top"})
		self.assertTrue(r["ok"])
		self.assertEqual([e for e in get()["entries"] if e["kind"] in ("service", "iptv")][0]["name"], e2s[-1]["name"])
		r = post("/api/move", {"f": f, "items": [e2s[-1]["i"]], "to": e2s[3]["i"]})
		self.assertTrue(r["ok"])
		self.assertEqual(api.handle("POST", "/api/move_bouquet", {}, json.dumps({"f": f, "items": [1], "dest": "nope"}).encode(),
			pin)[0], 200)

	def test_9e_builder_order(self):
		"""My own order: sports 1st, then Iraq 2nd, one press."""
		from THAMER7.ui.screens import T7Builder
		eng = self.eng()
		sess = FakeSession()
		b = show(T7Builder(sess))
		i_sport = b.meta.index(("category", "sports"))
		i_iq = b.meta.index(("country", "IQ"))
		b["list"].moveToIndex(i_sport); b.toggle()
		b["list"].moveToIndex(i_iq); b.toggle()
		self.assertEqual(b.picks, [("category", "sports"), ("country", "IQ")])
		self.assertEqual(b["list"].specs[i_sport].args[3], u"1")
		self.assertEqual(b["list"].specs[i_iq].args[3], u"2")
		self.assertTrue(any(p and p[0] == "sat" for p in b.meta))
		b.apply()
		enigma.run_timers()
		f = b.bq
		svc = [e for e in eng.bouquet(f).entries if e.kind in ("service", "iptv")]
		tags = [eng.tags_of(e)[0] for e in svc]
		ns = sum(1 for t in tags if t.category == "sports")
		self.assertTrue(ns > 0)
		self.assertTrue(all(t.category == "sports" for t in tags[:ns]))
		self.assertEqual(tags[ns].country, "IQ")
		self.assertEqual(eng.store.data["my_order"]["picks"][0], ["category", "sports"])
		b.where()                                      # ChoiceBox answers "all bouquets"
		self.assertEqual(b.targets, "ALL")
		b.flip_headers(); b.apply(); enigma.run_timers()
		b.clear()
		self.assertEqual(b.picks, [])

	def test_9f_signal_live_and_junk(self):
		from THAMER7.ui.screens import T7Signal, T7Clean, T7Repair
		eng = self.eng()
		sess = FakeSession()
		sg = show(T7Signal(sess))
		sg.switch_tab(1); sg.switch_tab(1)
		self.assertEqual(sg.tab, 2)
		sg.tick(); sg.tick()
		self.assertTrue(sg.best is not None)
		sg.blue()
		self.assertIsNone(sg.best)
		sg.back()
		eng.record_lock(sorted(p for p, _n in eng.all_satellites())[0], False)
		sg = show(T7Signal(sess))
		sg.blue()                                      # sink channels of the satellite that is not received
		cl = show(T7Clean(sess))
		cl.junk()
		self.assertEqual(eng.junk(), [])
		rp = show(T7Repair(sess))
		rp.load()
		rp.select_all()
		self.assertEqual(len(rp.sel), len(rp.plan))

	def test_9g_services(self):
		from THAMER7.ui import services as SV
		eng = self.eng()
		os.makedirs(test_core.ROOT + "/media/usb", exist_ok=True)
		sess = FakeSession()
		hub = show(SV.T7Services(sess))
		keys = [m for m in hub.meta if m]
		self.assertEqual(len(keys), 12)
		for k in keys:                                 # every service opens without errors
			if k in ("history", "locks", "update"):
				continue
			hub["list"].moveToIndex(hub.meta.index(k))
			hub.ok()
			enigma.run_timers()
		for name in ("T7Matches", "T7Phone", "T7Report", "T7Kids", "T7Profiles", "T7Share", "T7Vault", "T7Picons", "T7Check"):
			self.assertIn(name, sess.opened)
		# backup now, then restore it (the GUI restart is not run in tests)
		v = show(SV.T7Vault(sess)); enigma.run_timers()
		v.backup(); enigma.run_timers()
		self.assertTrue(any(m and m[0] == "restore" for m in v.meta))
		calls = []
		old = e2.hard_restart
		e2.hard_restart = lambda lines=None: calls.append(lines)
		try:
			v.restore([m for m in v.meta if m and m[0] == "restore"][0][1])
		finally:
			e2.hard_restart = old
		# matches from the (fake) guide: the studio show is left out
		mt = show(SV.T7Matches(sess)); enigma.run_timers()
		titles = [m["title"] for m in mt.matches]
		self.assertIn(u"الهلال ضد النصر", titles)
		self.assertNotIn(u"استوديو تحليلي", titles)
		self.assertTrue(mt.matches[0]["live"])
		mt.toggle_free(); mt.toggle_free()
		mt.remind()
		# kids mode on with a PIN, then off
		kd = show(SV.T7Kids(sess))
		kd.on, kd.pin = True, "1234"
		kd.save()
		self.assertTrue(os.path.exists(eng.etc + "/userbouquet.thamer7_kids.tv"))
		kd2 = show(SV.T7Kids(sess))
		self.assertFalse(kd2.unlocked)                 # asks for the PIN when kids mode is on
		kd2.unlocked = True
		kd2.on = False
		kd2.save()
		# profiles
		pf = show(SV.T7Profiles(sess))
		pf.new()
		self.assertEqual(len(pf.items_), 1)
		# share code screen shows the saved order code
		eng.store.data["my_order"] = {"picks": [["category", "sports"]], "headers": False}
		sh = show(SV.T7Share(sess))
		self.assertTrue(sh.code.startswith("T7-"))
		ck = show(SV.T7Check(sess)); enigma.run_timers()
		self.assertTrue(ck.results)
		rp = show(SV.T7Report(sess)); enigma.run_timers()
		from THAMER7.ui.main import T7Dashboard
		d = show(T7Dashboard(sess))
		d.open_card("services")

	def test_9h_updater(self):
		"""Update from inside the plugin: check, download, install, offer a GUI restart."""
		import io
		from THAMER7.core import updater
		from THAMER7.ui import services as SV
		pkg = b"!<arch>\n" + b"x" * 20000
		info = json.dumps({"version": "9.9.9", "notes_ar": [u"ميزة جديدة"], "notes_en": ["New"], "size": len(pkg)})

		class R(io.BytesIO):
			headers = {}

		def opener(url, timeout=20):
			if url.endswith(".json"):
				return R(info.encode("utf-8"))
			if url.endswith(".ipk"):
				self.assertIn("_9.9.9_all.ipk", url)
				return R(pkg)
			raise IOError(url)
		ran = []
		old = (updater._open, updater.install)
		updater._open = opener
		updater.fetch_info.__defaults__ = (opener,)
		updater.download.__defaults__ = ("/tmp", None, opener)
		updater.install = lambda path, runner=None: (ran.append(path) or True, "Installing ... Configuring ...")
		restarted = []
		old_rs = e2.restart_gui
		e2.restart_gui = lambda ses: restarted.append(1)
		try:
			sess = FakeSession()
			up = show(SV.T7Update(sess)); enigma.run_timers()
			self.assertTrue(up.info["available"])
			self.assertEqual(up["key_green"].getText(), i18n.S["up_now"][0])
			up.update()                                 # yes -> download -> install -> restart yes
			self.assertEqual(len(ran), 1)
			self.assertEqual(restarted, [1])
			self.assertEqual(e2.update_known()["version"], "9.9.9")
			from THAMER7.web.api import Api
			api = Api(e2.engine)
			u = json.loads(api.handle("GET", "/api/update", {}, b"", self.eng().store["pin"])[2])
			self.assertTrue(u["available"])
		finally:
			updater._open, updater.install = old
			updater.fetch_info.__defaults__ = (old[0],)
			updater.download.__defaults__ = ("/tmp", None, old[0])
			e2.restart_gui = old_rs
			self.eng().store["last"].pop("update", None)


class ListNavTests(unittest.TestCase):
	def test_cursor_moves_skips_headers_and_pages(self):
		from THAMER7.ui.screens import T7Smart
		from THAMER7.ui.base import row
		sm = show(T7Smart(FakeSession()))
		lst = sm["list"]
		specs = [row(None, "H1", header=True)] + [row(i, "r%d" % i) for i in range(10)] + [row(None, "H2", header=True), row(99, "last")]
		lst.set_specs(specs, 0)
		self.assertEqual(lst.cur, 1)                 # header skipped
		self.assertEqual(lst.current_data(), 0)
		lst.move(-1)
		self.assertEqual(lst.current_data(), 99)     # wraps to the end, skipping H2? no: last row
		lst.move(1)
		self.assertEqual(lst.current_data(), 0)      # wraps back, skipping H1
		for _i in range(7):
			lst.move(1)
		self.assertEqual(lst.start, 7)               # second page
		self.assertTrue(any(isinstance(e, dict) and str(e.get("png", "")).endswith("row_sel.png")
			for e in lst.list[lst.cur - lst.start][1:]))
		lst.page(1)
		self.assertEqual(lst.current_data(), 99)
		sm["navactions"].actions["up"]()
		self.assertEqual(lst.current_data(), 9)      # H2 skipped going up
		sel_rows = [r for r in lst.list if any(isinstance(e, dict) and str(e.get("png", "")).endswith("row_sel.png") for e in r[1:])]
		self.assertEqual(len(sel_rows), 1)           # exactly one highlighted row
		sm.close()


class SatelliteTests(unittest.TestCase):
	def test_all_satellites_and_measuring(self):
		test_core.setup_fs()
		rows = list(test_core.OLD) + [
			(0x0901, 0x01040000, 0x0010, 0x00AA, 1, "Arabsat Test", "ARB", 11900, 0),
			(0x0902, 0x00820000, 0x0020, 0x013E, 1, "Hotbird Test", "HB", 11766, 1)]
		with open(test_core.ROOT + "/etc/enigma2/lamedb", "w") as f:
			f.write(test_core.make_lamedb(rows))
		os.makedirs(test_core.ROOT + "/etc/tuxbox", exist_ok=True)
		with open(test_core.ROOT + "/etc/tuxbox/satellites.xml", "w") as f:
			f.write('<satellites><sat name="Hot Bird 13B/13C/13E (13.0E)" position="130"/></satellites>')
		e2._engine[0] = None
		eng = e2.engine()
		sats = eng.satellites()
		self.assertEqual(sorted(d["pos"] for d in sats), [0x82, 0x104, 0xDCA])
		targets = eng.probe_targets()
		self.assertEqual(len(targets), 3)
		from THAMER7.ui.screens import T7Signal
		from THAMER7.core.lamedb import sat_name
		sess = FakeSession()
		sess.nav.ref = "1:0:1:ORIGINAL:0:0:0:0:0:0:"
		sig = show(T7Signal(sess))
		self.assertEqual(len(sig["list"].specs), 3)
		sig.measure_all()                       # MessageBox stub answers yes
		while sig.meter is not None and sig.meter.timer.active:
			sig.meter.timer.active = False
			sig.meter.read()
		self.assertIsNone(sig.meter)
		self.assertEqual(sess.nav.played[-1], "1:0:1:ORIGINAL:0:0:0:0:0:0:")   # back to the user's channel
		measured = [d for d in eng.satellites() if d["avg"] is not None]
		self.assertEqual(len(measured), 3)
		self.assertEqual(measured[0]["avg"], 12.3)
		self.assertIn("Hot Bird", sat_name(130, "en") + sat_name(0x82, "en"))
		sig.switch_tab(1)
		self.assertEqual(len(sig["list"].specs), 3)
		sig.close()

	def test_reload_is_skipped_when_nothing_changed(self):
		eng = e2.engine()
		eng.reload_data(force=True)
		self.assertFalse(eng.reload_data())
		h1 = eng.health()
		self.assertIs(eng.health(), h1)          # cached
		eng.store.touch()
		self.assertIsNot(eng.health(), h1)       # recomputed after a change

	def test_arabic_is_default(self):
		self.assertEqual(e2.CFG.language.default, "ar")


class SplashTests(unittest.TestCase):
	def test_intro_runs_and_closes(self):
		from THAMER7.ui.splash import T7Splash, DURATION, TICK
		clock = [1000.0]
		sp = show(T7Splash(FakeSession(), clock=lambda: clock[0]))
		self.assertEqual(len(sp.letters), 7)
		seen_front = seen_back = 0
		while not sp.done:
			clock[0] += TICK / 1000.0
			sp.tick()
			sp.anim._tick()
			seen_front += sum(1 for i in range(8) if getattr(sp["of%d" % i], "visible", True))
			seen_back += sum(1 for i in range(8) if getattr(sp["ob%d" % i], "visible", True))
		self.assertEqual(sp.closed, (True,))
		self.assertGreater(seen_front, 0)
		self.assertGreater(seen_back, 0)
		for i in range(7):  # every letter landed exactly on its place
			self.assertEqual((sp["l%d" % i].instance.pos.x(), sp["l%d" % i].instance.pos.y()), sp.home[i])
		self.assertEqual(sp["bar"].value, 100)

	def test_skip(self):
		from THAMER7.ui.splash import T7Splash
		sp = show(T7Splash(FakeSession()))
		sp.finish()
		self.assertEqual(sp.closed, (True,))

	def test_plugin_opens_intro_then_dashboard(self):
		from THAMER7 import plugin
		sess = FakeSession()
		e2.CFG.intro.value = True
		plugin.main(sess)
		self.assertEqual(sess.opened[0], "T7Splash")


class EnglishTests(unittest.TestCase):
	def test_english_ltr(self):
		e2.CFG.language.value = "en"
		e2.apply_language()
		from THAMER7.ui.main import T7Dashboard
		from THAMER7.ui.screens import T7Clean
		s = FakeSession()
		d = show(T7Dashboard(s))
		self.assertEqual(d["c0_title"].getText(), "Repair")
		self.assertEqual(d.index_of(0, 0), 0)
		show(T7Clean(s))
		e2.CFG.language.value = "ar"
		e2.apply_language()


if __name__ == "__main__":
	unittest.main(verbosity=2)
