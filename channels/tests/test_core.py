# -*- coding: utf-8 -*-
import os
import shutil
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
ROOT = tempfile.mkdtemp(prefix="t7root_")
os.environ["THAMER7_ROOT"] = ROOT

from THAMER7.core import paths  # noqa: E402
paths.ROOT = ROOT
from THAMER7.core.lamedb import LameDB, parse_ref, key_str, make_ref  # noqa: E402
from THAMER7.core.bouquets import Bouquet, load_all  # noqa: E402
from THAMER7.core.arabic import normalize, similarity, skeleton, detect_lang, is_hd  # noqa: E402
from THAMER7.core.classifier import Classifier, category_of, country_of  # noqa: E402
from THAMER7.core.engine import Engine  # noqa: E402
from THAMER7.core import nlcmd, smart, signal, sync  # noqa: E402
from THAMER7.core.store import Store  # noqa: E402
from THAMER7.core.remap import picon_name  # noqa: E402

NS = 0x0DCA0000  # Nilesat 7W


def svc_block(sid, ns, tsid, onid, stype, name, prov):
	return "%04x:%08x:%04x:%04x:%d:0\n%s\np:%s\n" % (sid, ns, tsid, onid, stype, name, prov)


def tp_block(ns, tsid, onid, freq, pol, pos=3530):
	return "%08x:%04x:%04x\n\ts %d:27500000:%d:4:%d:2:0\n/\n" % (ns, tsid, onid, freq * 1000, pol, pos)


OLD = [
	(0x1B1D, NS, 0x0802, 0x0002, 25, "Al Iraqiya", "IMN", 11747, 0),
	(0x0010, NS, 0x0300, 0x0002, 1, "Al Sharqiya", "Sharqiya", 11900, 1),
	(0x0011, NS, 0x0300, 0x0002, 1, "Al Sharqiya News", "Sharqiya", 11900, 1),
	(0x0100, NS, 0x0400, 0x0002, 25, "MBC 1 HD", "MBC", 11938, 1),
	(0x0101, NS, 0x0400, 0x0002, 1, "MBC 2", "MBC", 11938, 1),
	(0x0102, NS, 0x0400, 0x0002, 1, "MBC 3", "MBC", 11938, 1),
	(0x0200, NS, 0x0500, 0x0002, 1, "Al Jazeera", "JSC", 11013, 0),
	(0x0201, NS, 0x0500, 0x0002, 1, "AD Sports 1", "ADMC", 11013, 0),
	(0x0300, NS, 0x0600, 0x0002, 1, "Iraqia Sport", "IMN", 12054, 0),
	(0x0301, NS, 0x0600, 0x0002, 1, "Karbala TV", "Karbala", 12054, 0),
	(0x0302, NS, 0x0600, 0x0002, 1, "Saudi Quran", "KSA", 12054, 0),
	(0x0303, NS, 0x0600, 0x0002, 1, "Rudaw", "Rudaw", 12054, 0),
	(0x0304, NS, 0x0600, 0x0002, 1, "Spacetoon", "Spacetoon", 12054, 0),
	(0x0305, NS, 0x0600, 0x0002, 1, "Abu Dhabi", "ADMC", 12054, 0),
	(0x0306, NS, 0x0600, 0x0002, 1, "Al Sumaria", "Sumaria", 12054, 0),
	(0x0307, NS, 0x0600, 0x0002, 1, "Al Sumaria", "Sumaria", 12054, 0),
]


def make_lamedb(rows):
	tps, seen = [], set()
	svcs = []
	for sid, ns, tsid, onid, st, name, prov, freq, pol in rows:
		if (ns, tsid, onid) not in seen:
			seen.add((ns, tsid, onid))
			tps.append(tp_block(ns, tsid, onid, freq, pol))
		svcs.append(svc_block(sid, ns, tsid, onid, st, name, prov))
	return "eDVB services /4/\ntransponders\n" + "".join(tps) + "end\nservices\n" + "".join(svcs) + "end\nHave a lot of bugs!\n"


def ref_of(row):
	return make_ref(row[4], (row[0], row[2], row[3], row[1]))


def setup_fs():
	if os.path.exists(ROOT):
		shutil.rmtree(ROOT)
	etc = ROOT + "/etc/enigma2"
	os.makedirs(etc)
	os.makedirs(ROOT + "/usr/share/enigma2/picon")
	os.makedirs(ROOT + "/etc/epgimport")
	with open(etc + "/lamedb", "w") as f:
		f.write(make_lamedb(OLD))
	with open(etc + "/bouquets.tv", "w") as f:
		f.write('#NAME Bouquets (TV)\n#SERVICE 1:7:1:0:0:0:0:0:0:0:FROM BOUQUET "userbouquet.favourites.tv" ORDER BY bouquet\n')
	lines = ["#NAME Favourites (TV)"]
	for row in OLD:
		lines.append("#SERVICE " + ref_of(row))
	lines.insert(3, "#SERVICE 1:64:1:0:0:0:0:0:0:0::My Header")
	lines.insert(4, "#DESCRIPTION My Header")
	lines.append("#SERVICE 4097:0:1:0:0:0:0:0:0:0:http%3a//example.com/live.m3u8:MBC Drama IPTV")
	lines.append("#DESCRIPTION MBC Drama IPTV")
	with open(etc + "/userbouquet.favourites.tv", "w") as f:
		f.write("\n".join(lines) + "\n")
	iraqiya = ref_of(OLD[0])
	from PIL import Image as _I
	_I.new("RGBA", (220, 132), (20, 90, 160, 255)).save(ROOT + "/usr/share/enigma2/picon/" + picon_name(iraqiya) + ".png")
	with open(ROOT + "/etc/epgimport/custom.channels.xml", "w") as f:
		f.write('<channels>\n<channel id="iraqiya.iq">%s</channel> <!-- Al Iraqiya -->\n</channels>\n' % iraqiya.lower())
	with open(etc + "/timers.xml", "w") as f:
		f.write('<timers>\n<timer begin="1" end="2" serviceref="%s" name="News"/>\n</timers>\n' % iraqiya)
	return etc


class ArabicTests(unittest.TestCase):
	def test_normalize(self):
		self.assertEqual(normalize(u"قناة العراقيّة HD"), u"العراقيه")
		self.assertEqual(normalize(u"MBC ٢"), u"mbc 2")

	def test_cross_script(self):
		self.assertGreater(similarity(u"العراقية", u"Al Iraqiya"), 0.85)
		self.assertGreater(similarity(u"الشرقية", u"Al Sharqiya"), 0.85)
		self.assertGreater(similarity(u"السومرية", u"Al Sumaria"), 0.85)
		self.assertGreater(similarity(u"دجلة", u"Dijlah TV"), 0.85)
		self.assertGreater(similarity(u"الجزيرة", u"Al Jazeera"), 0.85)

	def test_digits_must_match(self):
		self.assertLess(similarity(u"MBC 2", u"MBC 3"), 0.5)
		self.assertGreater(similarity(u"MBC 1 HD", u"MBC 1"), 0.95)

	def test_lang(self):
		self.assertEqual(detect_lang(u"کوردستان ٢٤ ڕووداو"), "ku")
		self.assertEqual(detect_lang(u"العراقية"), "ar")
		self.assertEqual(detect_lang(u"Rudaw"), "ku")
		self.assertTrue(is_hd(u"MBC 1 HD"))
		self.assertFalse(is_hd(u"Shada"))


class ClassifierTests(unittest.TestCase):
	def test_categories(self):
		self.assertEqual(category_of("AD Sports 1"), "sports")
		self.assertEqual(category_of("Iraqia Sport"), "sports")
		self.assertEqual(category_of("MBC 3"), "kids")
		self.assertEqual(category_of("Spacetoon"), "kids")
		self.assertEqual(category_of("Karbala TV"), "religious")
		self.assertEqual(category_of("Al Jazeera"), "news")
		self.assertEqual(category_of("MBC 2"), "movies")
		self.assertEqual(category_of(u"قناة الرياضية"), "sports")
		self.assertEqual(category_of("Al Sharqiya"), "general")

	def test_countries(self):
		self.assertEqual(country_of("Al Sharqiya"), "IQ")
		self.assertEqual(country_of("Rudaw"), "IQ")
		self.assertEqual(country_of("Saudi Quran"), "SA")
		self.assertEqual(country_of("Abu Dhabi"), "AE")
		self.assertEqual(country_of("AD Sports 1"), "AE")
		self.assertEqual(country_of("Al Jazeera"), "QA")
		self.assertEqual(country_of(u"العراقية"), "IQ")
		self.assertEqual(country_of("Fox Movies"), None)


class LamedbTests(unittest.TestCase):
	def test_roundtrip_v4_v5(self):
		text = make_lamedb(OLD)
		db = LameDB.from_text(text)
		self.assertEqual(len(db.services), len(OLD))
		self.assertEqual(LameDB.from_text(db.to_text()).to_text(), db.to_text())
		db.version = 5
		db5 = LameDB.from_text(db.to_text())
		self.assertEqual(len(db5.services), len(OLD))
		s = db5.get((0x1B1D, 0x802, 2, NS))
		self.assertEqual(s.name, "Al Iraqiya")
		self.assertEqual(s.provider, "IMN")
		self.assertEqual(s.pos, 3530)
		self.assertEqual(db5.tp_of(s).freq, 11747)

	def test_ref(self):
		self.assertEqual(parse_ref("1:0:19:1B1D:802:2:DCA0000:0:0:0:"), (0x1B1D, 0x802, 2, NS))
		self.assertIsNone(parse_ref("1:64:1:0:0:0:0:0:0:0::Header"))
		self.assertIsNone(parse_ref("4097:0:1:0:0:0:0:0:0:0:http%3a//x:Y"))


class EngineTests(unittest.TestCase):
	def setUp(self):
		self.etc = setup_fs()
		self.eng = Engine(self.etc, ROOT + "/etc/enigma2/thamer7")

	def test_full_repair_flow(self):
		eng = self.eng
		self.assertEqual(eng.repair_plan(), [])
		h0 = eng.health()
		# the channel moves: new frequency, tsid, sid and namespace hash; renamed in Arabic
		new = list(OLD)
		new[0] = (0x2B2C, NS | 0x2E3A, 0x0A00, 0x0002, 25, u"العراقية HD", "IMN", 11938, 1)
		with open(self.etc + "/lamedb", "w") as f:
			f.write(make_lamedb(new))
		eng.reload_data()
		h1 = eng.health()
		self.assertEqual(h1["broken"], 1)
		self.assertLess(h1["score"], h0["score"])
		plan = eng.repair_plan()
		self.assertEqual(len(plan), 1)
		it = plan[0]
		self.assertEqual(it["name"], "Al Iraqiya")
		self.assertEqual(it["new_key"], (0x2B2C, 0x0A00, 2, NS | 0x2E3A))
		self.assertGreaterEqual(it["confidence"], 0.85, it)
		stats = eng.auto_repair()
		self.assertEqual(stats["fixed"], 1)
		self.assertEqual(stats["entries"], 1)
		self.assertEqual(stats["picons"], 1)
		self.assertEqual(stats["epg"], 1)
		self.assertEqual(stats["timers"], 1)
		new_ref = make_ref(25, it["new_key"])
		fav = open(self.etc + "/userbouquet.favourites.tv").read()
		self.assertIn(new_ref, fav)
		self.assertIn(new_ref, open(ROOT + "/etc/epgimport/custom.channels.xml").read())
		self.assertIn(new_ref, open(self.etc + "/timers.xml").read())
		self.assertTrue(os.path.exists(ROOT + "/usr/share/enigma2/picon/" + picon_name(new_ref) + ".png"))
		self.assertEqual(eng.health()["broken"], 0)
		# undo puts everything back and removes the copied picon
		snap = eng.snapshots()[-1]
		hist = eng.history()
		self.assertEqual(hist[0]["action"], "repair")
		eng.undo(hist[0]["snapshot"])
		self.assertNotIn(new_ref, open(self.etc + "/userbouquet.favourites.tv").read())
		self.assertFalse(os.path.exists(ROOT + "/usr/share/enigma2/picon/" + picon_name(new_ref) + ".png"))
		self.assertTrue(snap)

	def test_wrong_number_not_matched(self):
		new = [r for r in OLD if r[5] != "MBC 2"]
		with open(self.etc + "/lamedb", "w") as f:
			f.write(make_lamedb(new))
		self.eng.reload_data()
		plan = self.eng.repair_plan()
		self.assertEqual(len(plan), 1)
		self.assertIsNone(plan[0]["new_key"])  # must not pick MBC 3 / MBC 1

	def test_sort_with_locks(self):
		eng = self.eng
		fav = "userbouquet.favourites.tv"
		b = eng.bouquet(fav)
		first = [e for e in b.entries if e.kind == "service"][0]  # Al Iraqiya (general)
		eng.toggle_lock(fav, first)
		res = eng.sort_preview(fav, {"preset": "country_cat"})
		self.assertTrue(res.changed)
		self.assertEqual(res.locked, 1)
		services = [e for e in res.entries if e.kind == "service"]
		self.assertEqual(services[0].ref, first.ref)  # locked stays at position 1
		markers = [e.marker_text for e in res.entries if e.kind == "marker"]
		self.assertIn(u"العراق", markers)
		self.assertLess(markers.index(u"العراق"), markers.index(u"السعودية"))
		self.assertEqual(sum(1 for e in res.entries if e.kind == "iptv"), 1)
		eng.apply_sort(fav, res)
		again = eng.sort_preview(fav, {"preset": "country_cat"})
		self.assertFalse(again.moved, again.moved)  # idempotent

	def test_sort_sections_hide(self):
		res = self.eng.sort_preview("userbouquet.favourites.tv",
			nlcmd.parse(u"الرياضة أولاً ثم العراقية، اخف الأطفال")[0])
		svcs = [self.eng.name_of(e) for e in res.entries if e.kind in ("service", "iptv")]
		self.assertEqual(svcs[:2], ["AD Sports 1", "Iraqia Sport"])
		self.assertNotIn("Spacetoon", svcs)
		self.assertEqual(len(res.hidden), 2)  # Spacetoon + MBC 3
		self.eng.apply_sort("userbouquet.favourites.tv", res)
		self.assertTrue(os.path.exists(self.etc + "/userbouquet.thamer7_hidden.tv"))
		self.assertIn("thamer7_hidden", open(self.etc + "/bouquets.tv").read())

	def test_duplicates_and_dead(self):
		d = self.eng.duplicates("userbouquet.favourites.tv")
		self.assertEqual(len(d), 1)
		self.assertEqual(d[0]["name"], "Al Sumaria")
		ref = ref_of(OLD[2])
		for _i in range(3):
			self.eng.zap_fail(ref)
		dead = self.eng.dead()
		self.assertEqual([x["name"] for x in dead], ["Al Sharqiya News"])
		self.eng.zap_ok(ref, "ara")
		self.assertEqual(self.eng.dead(), [])

	def test_hd_upgrade_and_new_channels(self):
		self.eng.new_channels()  # first run is silent and remembers what exists
		new = list(OLD) + [(0x0400, NS, 0x0700, 2, 25, "MBC 2 HD", "MBC", 11300, 0),
			(0x0401, NS, 0x0700, 2, 1, "Al Rasheed", "Rasheed", 11300, 0)]
		with open(self.etc + "/lamedb", "w") as f:
			f.write(make_lamedb(new))
		self.eng.reload_data()
		up = self.eng.hd_upgrades("userbouquet.favourites.tv")
		self.assertEqual([(u["sd_name"], u["hd_name"]) for u in up], [("MBC 2", "MBC 2 HD")])
		fresh = self.eng.new_channels()
		self.assertEqual([f["name"] for f in fresh], ["Al Rasheed"])
		self.assertEqual(self.eng.new_channels(), [])

	def test_now_bouquet_and_events(self):
		ks = key_str((0x0201, 0x0500, 2, NS))
		h = time.localtime().tm_hour
		self.eng.add_watch(ks, "AD Sports 1", 3600)
		rows = [(ks, "AD Sports 1", time.time() - 600, 7200, u"مباراة الهلال ضد النصر"),
			(ks, "AD Sports 1", time.time() + 3600, 3600, u"برنامج صباحي")]
		ev = self.eng.events_from_rows(rows)
		self.assertEqual(len(ev), 1)
		self.assertTrue(ev[0]["live"])
		n = self.eng.build_now_bouquet(ev)
		self.assertGreaterEqual(n, 1)
		self.assertIn("thamer7_now", open(self.etc + "/bouquets.tv").read().splitlines()[1])
		self.assertTrue(h >= 0)

	def test_season(self):
		# 2027-02-20 is inside Ramadan 1448 (tabular calendar)
		ts = time.mktime((2027, 2, 20, 12, 0, 0, 0, 0, -1))
		self.assertTrue(smart.is_ramadan(ts))
		self.assertFalse(smart.is_ramadan(time.mktime((2027, 5, 1, 12, 0, 0, 0, 0, -1))))
		fav = "userbouquet.favourites.tv"
		before = [e.ref for e in self.eng.bouquet(fav).entries if e.kind == "service"]
		self.assertEqual(self.eng.season_tick(ts), "start")
		self.assertEqual(self.eng.season_tick(ts), None)
		self.assertEqual(self.eng.season_tick(time.mktime((2027, 5, 1, 12, 0, 0, 0, 0, -1))), "end")
		after = [e.ref for e in self.eng.bouquet(fav).entries if e.kind == "service"]
		self.assertEqual(before, after)

	def test_sync_bundle(self):
		data = self.eng.bundle()
		other = ROOT + "/other"
		os.makedirs(other)
		written = sync.apply_bundle(data, other)
		self.assertIn("userbouquet.favourites.tv", written)
		import io
		import zipfile
		buf = io.BytesIO()
		with zipfile.ZipFile(buf, "w") as z:
			z.writestr("bouquets.tv", "x")
			z.writestr("../evil.tv", "x")
			z.writestr("lamedb", "x")
		self.assertEqual(sync.apply_bundle(buf.getvalue(), other), ["bouquets.tv"])


class OnePressTests(unittest.TestCase):
	def setUp(self):
		self.etc = setup_fs()
		rows = list(OLD) + [(0x0901, 0x01040000, 0x0010, 0x00AA, 1, "Iraqia Sport Arabsat", "IMN", 11900, 0),
			(0x0902, 0x01040000, 0x0010, 0x00AA, 1, "Al Sharqiya Arabsat", "Sharqiya", 11900, 0)]
		with open(self.etc + "/lamedb", "w") as f:
			f.write(make_lamedb(rows))
		with open(self.etc + "/userbouquet.favourites.tv", "a") as f:
			f.write("#SERVICE %s\n#SERVICE %s\n" % (ref_of(rows[-2]), ref_of(rows[-1])))
		self.eng = Engine(self.etc, ROOT + "/etc/enigma2/thamer7cm")
		self.fav = "userbouquet.favourites.tv"

	def names(self):
		return [self.eng.name_of(e) for e in self.eng.bouquet(self.fav).entries if e.kind in ("service", "iptv")]

	def test_country_first_all_and_one_satellite(self):
		r = self.eng.front(self.fav, countries=["IQ"])
		n = r["front"]
		self.assertGreaterEqual(n, 6)
		top = self.names()[:n]
		self.assertIn("Al Sharqiya Arabsat", top)
		self.assertIn("Rudaw", top)
		self.assertNotIn("Spacetoon", top)
		r = self.eng.front(self.fav, countries=["IQ"], sats=[0x104])     # Arabsat only
		self.assertEqual(r["front"], 2)
		self.assertEqual(sorted(self.names()[:2]), ["Al Sharqiya Arabsat", "Iraqia Sport Arabsat"])

	def test_type_first_and_counts(self):
		c = self.eng.counts(self.fav)
		self.assertEqual(c["category"]["sports"], 3)
		self.assertEqual(c["sat"][0x104], 2)
		r = self.eng.front(self.fav, categories=["sports"])
		self.assertEqual(r["front"], 3)
		self.assertEqual(set(self.names()[:3]), {"AD Sports 1", "Iraqia Sport", "Iraqia Sport Arabsat"})
		r = self.eng.front(self.fav, sats=[0x104])
		self.assertEqual(r["front"], 2)

	def test_multi_country_order_and_result_names(self):
		r = self.eng.front(self.fav, countries=["SA", "AE"])
		top = self.names()[:r["front"]]
		self.assertEqual(top[:2], ["MBC 1 HD", "MBC 2"])         # Saudi first (MBC is Saudi)
		self.assertEqual(top[-2:], ["AD Sports 1", "Abu Dhabi"])  # then the Emirates
		kinds = [e.kind for e in self.eng.bouquet(self.fav).entries[:r["front"]]]
		self.assertNotIn("marker", kinds)                        # the user's header moved down with its channels
		self.assertEqual(r["names"][0], "MBC 1 HD")

	def test_watch_auto_sink_locks_bulk(self):
		self.eng.add_watch(key_str((0x0304, 0x0600, 2, NS)), "Spacetoon", 7200)
		r = self.eng.sort_by_watching(self.fav)
		self.assertEqual(self.names()[0], "Spacetoon")
		self.assertEqual(r["front"], 1)
		self.eng.smart_auto(self.fav)
		ents = self.eng.bouquet(self.fav).entries
		self.assertEqual(ents[0].kind, "marker")         # country header first
		self.assertEqual(self.eng.lock_top_watched(self.fav, 10), 1)
		self.assertEqual(self.eng.unlock_all(self.fav), 1)
		dead_ref = ref_of(OLD[2])
		for _i in range(3):
			self.eng.zap_fail(dead_ref)
		self.assertEqual(self.eng.sink_dead(self.fav), 1)
		self.assertEqual(self.eng.bouquet(self.fav).entries[-1].ref, dead_ref)
		n = self.eng.bulk([(self.fav, "remove", dead_ref, None), (self.fav, "remove", ref_of(OLD[15]), None)], "clean")
		self.assertEqual(n, 2)
		self.assertNotIn("Al Sharqiya News", self.names())


class BigBouquetTests(unittest.TestCase):
	def test_odd_entries_survive_sort_and_save(self):
		"""Crash on the user's box: 1600-line bouquet with entries of unknown type."""
		etc = setup_fs()
		odd = ["#SERVICE 1:832:d:0:0:0:0:0:0:0:", "#SERVICE 1:0:1:0:0:0:0:0:0:0:", "#SERVICE 1:320:0:0:0:0:0:0:0:0:",
			"#SERVICE 1:0:1:abc", "#SERVICE 2:0:1:0:0:0:0:0:0:0:/media/hdd/movie/x.ts", "#SORT 2"]
		lines = ["#NAME Big"]
		for i in range(1600):
			lines.append("#SERVICE " + ref_of(OLD[i % len(OLD)]))
			if i % 300 == 0:
				lines.extend(odd)
		with open(etc + "/userbouquet.big.tv", "w") as f:
			f.write("\n".join(lines) + "\n")
		with open(etc + "/bouquets.tv", "a") as f:
			f.write('#SERVICE 1:7:1:0:0:0:0:0:0:0:FROM BOUQUET "userbouquet.big.tv" ORDER BY bouquet\n')
		eng = Engine(etc, ROOT + "/etc/enigma2/thamer7cm")
		res = eng.sort_preview("userbouquet.big.tv", {"preset": "sports_first"})
		self.assertTrue(eng.apply_sort("userbouquet.big.tv", res))
		text = open(etc + "/userbouquet.big.tv").read()
		for o in odd[:5]:
			self.assertIn(o, text)
		b = eng.bouquet("userbouquet.big.tv")
		eng.edit_bouquet("userbouquet.big.tv", "remove", b.entries[3].ref)

	def test_newest_lamedb_wins(self):
		etc = setup_fs()
		with open(etc + "/lamedb5", "w") as f:
			db = LameDB.from_text(make_lamedb(OLD[:3]))
			db.version = 5
			f.write(db.to_text())
		os.utime(etc + "/lamedb", (1, 1))
		self.assertEqual(len(LameDB.load(etc).services), 3)
		os.utime(etc + "/lamedb5", (0, 0))
		self.assertEqual(len(LameDB.load(etc).services), len(OLD))


class OutputAndMultiEditTests(unittest.TestCase):
	"""Save into a new bouquet (original untouched) + multi delete / move."""
	def setUp(self):
		self.etc = setup_fs()
		self.eng = Engine(self.etc, ROOT + "/etc/enigma2/thamer7cm", settings={"output": "new"})
		self.fav = "userbouquet.favourites.tv"
		with open(self.etc + "/" + self.fav) as f:
			self.orig = f.read()

	def svc(self, f):
		return [self.eng.name_of(e) for e in self.eng.bouquet(f).entries if e.kind in ("service", "iptv")]

	def test_new_bouquet_keeps_original(self):
		r = self.eng.front(self.fav, countries=["IQ"])
		cp = r["target"]
		self.assertTrue(self.eng.is_copy(cp))
		self.assertEqual(self.eng.source_of(cp), self.fav)
		with open(self.etc + "/" + self.fav) as f:
			self.assertEqual(f.read(), self.orig)                       # original untouched
		with open(self.etc + "/bouquets.tv") as f:
			self.assertIn(cp, f.read())                                  # the copy shows in the channel list
		self.assertEqual(self.eng.view_of(self.fav), cp)
		r2 = self.eng.front(self.fav, categories=["sports"])             # chained: works on the copy
		self.assertEqual(r2["target"], cp)
		self.assertEqual(len([b for b in self.eng.all_bouquets if self.eng.is_copy(b.filename)]), 1)
		self.assertTrue(self.eng.refresh_copy(cp))

	def test_dead_cleanup_follows_copy(self):
		r = self.eng.front(self.fav, countries=["IQ"])
		cp = r["target"]
		names = [b.filename for b in self.eng.active_bouquets()]
		self.assertIn(cp, names)
		self.assertNotIn(self.fav, names)
		for d in self.eng.dead():
			self.assertNotEqual(d["bouquet"], self.fav)
		n_before = len(self.eng.junk())
		self.eng.purge_junk()
		self.assertEqual(len(self.eng.junk()), 0 if n_before else 0)
		with open(self.etc + "/" + self.fav) as f:
			self.assertEqual(f.read(), self.orig)

	def test_custom_order(self):
		self.eng.settings["output"] = "inplace"
		r = self.eng.custom_order(self.fav, [("category", "news"), ("country", "IQ")])
		svc = [e for e in self.eng.bouquet(self.fav).entries if e.kind in ("service", "iptv")]
		tags = [self.eng.tags_of(e)[0] for e in svc]
		k = sum(1 for t in tags if t.category == "news")
		self.assertTrue(k and all(t.category == "news" for t in tags[:k]))
		self.assertEqual(tags[k].country, "IQ")
		self.assertTrue(r["front"] >= k)

	def test_multi_delete(self):
		b = self.eng.bouquet(self.fav)
		before = self.svc(self.fav)
		idx = [i for i, e in enumerate(b.entries) if e.kind in ("service", "iptv")][:3]
		fn, n = self.eng.delete_entries(self.fav, idx)
		self.assertEqual(n, 3)
		self.assertNotEqual(fn, self.fav)
		self.assertEqual(self.svc(fn), before[3:])
		with open(self.etc + "/" + self.fav) as f:
			self.assertEqual(f.read(), self.orig)

	def test_multi_move(self):
		self.eng.settings["output"] = "inplace"
		b = self.eng.bouquet(self.fav)
		svc = [i for i, e in enumerate(b.entries) if e.kind in ("service", "iptv")]
		before = self.svc(self.fav)
		fn, n = self.eng.move_entries(self.fav, [svc[-1], svc[-2]], "top")
		self.assertEqual(fn, self.fav)
		self.assertEqual(self.svc(fn)[:2], [before[-2], before[-1]])          # keep their relative order
		b = self.eng.bouquet(self.fav)
		svc = [i for i, e in enumerate(b.entries) if e.kind in ("service", "iptv")]
		names = self.svc(fn)
		self.eng.move_entries(self.fav, [svc[0], svc[1]], "bottom")
		self.assertEqual(self.svc(fn)[-2:], names[:2])
		b = self.eng.bouquet(self.fav)
		svc = [i for i, e in enumerate(b.entries) if e.kind in ("service", "iptv")]
		names = self.svc(fn)
		self.eng.move_entries(self.fav, [svc[0]], svc[3])                     # before the 4th channel
		self.assertEqual(self.svc(fn)[2], names[0])
		self.assertEqual(sorted(self.svc(fn)), sorted(before))                 # nothing lost

	def test_move_to_other_bouquet(self):
		self.eng.settings["output"] = "inplace"
		with open(self.etc + "/userbouquet.other.tv", "w") as f:
			f.write("#NAME Other\n")
		with open(self.etc + "/bouquets.tv", "a") as f:
			f.write('#SERVICE 1:7:1:0:0:0:0:0:0:0:FROM BOUQUET "userbouquet.other.tv" ORDER BY bouquet\n')
		self.eng.reload_data(force=True)
		other = "userbouquet.other.tv"
		b = self.eng.bouquet(self.fav)
		svc = [i for i, e in enumerate(b.entries) if e.kind in ("service", "iptv")][:2]
		moved = [self.eng.name_of(b.entries[i]) for i in svc]
		n_before = len(self.svc(self.fav))
		_fn, n = self.eng.move_to_bouquet(self.fav, svc, other, keep=True)
		self.assertEqual(n, 2)
		self.assertEqual(len(self.svc(self.fav)), n_before)                    # copy keeps them here
		for m in moved:
			self.assertIn(m, self.svc(other))
		b = self.eng.bouquet(self.fav)
		svc = [i for i, e in enumerate(b.entries) if e.kind in ("service", "iptv")][:2]
		self.eng.move_to_bouquet(self.fav, svc, other)
		self.assertEqual(len(self.svc(self.fav)), n_before - 2)


class ServicesTests(unittest.TestCase):
	"""1.9: backup/restore, profiles, share codes, matches, kids, picons, report, checks, QR."""
	def setUp(self):
		self.etc = setup_fs()
		os.makedirs(ROOT + "/media/usb")
		with open(self.etc + "/settings", "w") as f:
			f.write("config.Nims.0.configMode=simple\nconfig.Nims.0.diseqcA=192\nconfig.av.videomode=1080i\n")
		self.eng = Engine(self.etc, ROOT + "/etc/enigma2/thamer7cm", settings={"output": "inplace"})
		self.fav = "userbouquet.favourites.tv"

	def test_vault_backup_restore(self):
		from THAMER7.core import vault
		p = self.eng.vault_backup(u"test")
		self.assertTrue(p and p.startswith(ROOT + "/media/usb/thamer7_backup/"))
		found = vault.find_all()
		self.assertEqual(len(found), 1)
		self.assertTrue(found[0]["has_tuner"])
		self.assertFalse(self.eng.vault_due())
		orig = open(self.etc + "/" + self.fav).read()
		os.remove(self.etc + "/" + self.fav)                  # "flash": the bouquet is gone
		with open(self.etc + "/settings", "w") as f:
			f.write("config.av.videomode=720p\n")
		written, settings = self.eng.vault_restore(found[0]["path"])
		self.assertEqual(open(self.etc + "/" + self.fav).read(), orig)
		self.assertIn("config.Nims.0.diseqcA=192", settings)
		self.assertNotIn("config.av.videomode=1080i", settings)
		vault.merge_settings(self.etc, settings)
		txt = open(self.etc + "/settings").read()
		self.assertIn("config.Nims.0.diseqcA=192", txt)
		self.assertIn("config.av.videomode=720p", txt)
		for _i in range(8):
			vault.make(self.etc, self.eng.data, ROOT + "/media/usb")
		self.assertLessEqual(len(os.listdir(ROOT + "/media/usb/thamer7_backup")), vault.KEEP)

	def test_profiles(self):
		pf = self.eng.profiles
		a = pf.create(u"Dad")
		orig = open(self.etc + "/" + self.fav).read()
		self.eng.custom_order(self.fav, [("category", "news")])
		changed = open(self.etc + "/" + self.fav).read()
		self.assertNotEqual(orig, changed)
		b = pf.create(u"Kids")
		self.eng.custom_order(self.fav, [("category", "sports")])
		self.eng.profile_switch(a)                            # Dad's list comes back (with his news-first order)
		self.assertEqual(open(self.etc + "/" + self.fav).read(), changed)
		self.assertEqual(pf.active(), a)
		self.eng.profile_switch(b)
		self.assertNotEqual(open(self.etc + "/" + self.fav).read(), changed)
		self.assertFalse(pf.delete(b))                        # active one cannot be deleted
		self.assertTrue(pf.delete(a))
		self.assertEqual([p["id"] for p in pf.items()], [b])

	def test_share_code(self):
		from THAMER7.core import extras
		picks = [("category", "sports"), ("category", "documentary"), ("country", "IQ"), ("sat", 70), ("sat", -70)]
		code = extras.order_code(picks, True)
		self.assertTrue(code.startswith("T7-"))
		self.assertLess(len(code), 40)
		self.assertEqual(extras.parse_order_code(code), (picks, True))
		self.assertEqual(extras.parse_order_code(code.lower().replace("-", " ")), (picks, True))
		with self.assertRaises(ValueError):
			extras.parse_order_code(code[:-2] + ("AA" if not code.endswith("AA") else "BB"))
		with self.assertRaises(ValueError):
			extras.parse_order_code("hello")

	def test_matches(self):
		from THAMER7.core.matches import is_match, build
		self.assertTrue(is_match(u"الهلال ضد النصر"))
		self.assertTrue(is_match("Real Madrid vs Barcelona", False))
		self.assertTrue(is_match(u"Liverpool x Arsenal"))
		self.assertFalse(is_match(u"ملخص مباراة الهلال والنصر"))
		self.assertFalse(is_match(u"استوديو تحليلي"))
		self.assertFalse(is_match(u"Morning news - weather", False))
		now = time.time()
		rows = [{"ref": "1:0:1:A:1:1:0:0:0:0:", "channel": "SSC 1", "begin": now - 60, "dur": 6000, "title": u"الهلال ضد النصر", "fta": False},
			{"ref": "1:0:1:B:1:1:0:0:0:0:", "channel": "KSA Sports", "begin": now - 60, "dur": 6000, "title": u"الهلال ضد النصر", "fta": True},
			{"ref": "1:0:1:C:1:1:0:0:0:0:", "channel": "beIN 1", "begin": now + 7200, "dur": 6000, "title": "Real Madrid vs Barcelona", "fta": False}]
		ms = build(rows, now)
		self.assertEqual(len(ms), 2)
		self.assertTrue(ms[0]["live"] and ms[0]["free"])
		self.assertEqual(ms[0]["channels"][0]["channel"], "KSA Sports")   # free channel first
		self.assertFalse(ms[1]["free"])

	def test_kids(self):
		from THAMER7.core import extras
		k = extras.kids_cfg(self.eng.store)
		k.update(on=True, pin="1234", blocked=["news"])
		n, locked = self.eng.kids_apply()
		self.assertTrue(os.path.exists(self.etc + "/" + extras.KIDS_BOUQUET))
		self.assertIn(extras.KIDS_BOUQUET, open(self.etc + "/bouquets.tv").read())
		self.assertGreater(locked, 0)
		bl = open(self.etc + "/blacklist").read().split()
		self.assertEqual(len(bl), locked)
		with open(self.etc + "/blacklist", "a") as f:
			f.write("1:0:1:FFFF:1:1:0:0:0:0:\n")             # the user's own entry must survive
		k["on"] = False
		self.eng.kids_apply()
		self.assertEqual(open(self.etc + "/blacklist").read().split(), ["1:0:1:FFFF:1:1:0:0:0:0:"])
		self.assertEqual(extras.kids_add_time(self.eng.store, 600), 600)
		self.assertEqual(extras.kids_used_today(self.eng.store), 600)

	def test_picons_download(self):
		from THAMER7.core import extras
		missing = self.eng.picons_missing()
		self.assertTrue(missing)
		png = b"\x89PNG\r\n\x1a\nfake"
		got = []

		def fetcher(url):
			got.append(url)
			if "1_0_" in url:
				return png
			raise IOError("404")
		dest = ROOT + "/usr/share/enigma2/picon"
		done, failed = extras.download_picons(missing[:3], "http://x/{ref}.png", dest, fetcher=fetcher)
		self.assertEqual((done, failed), (3, 0))
		self.eng.picons_reset()
		self.assertEqual(len(self.eng.picons_missing()), len(missing) - 3)
		self.assertEqual(extras.snp_name(u"MBC 2 HD+"), "mbc2hdplus")

	def test_report_and_checks(self):
		from THAMER7.core import extras
		self.eng.add_watch("0001:0002:0003", "Al Iraqiya", 3600)
		r = self.eng.weekly_report()
		self.assertEqual(r["hours"], 1.0)
		self.assertEqual(r["top"][0][0], "Al Iraqiya")
		self.assertEqual(len(r["per_day"]), 7)
		res = dict((k, ok) for k, ok, _d in extras.checks(self.eng, os.path.join(os.path.dirname(HERE), "THAMER7"),
			web_on=False))
		self.assertTrue(res["chk_files"])
		self.assertTrue(res["chk_lamedb"])
		self.assertTrue(res["chk_tuner"])
		self.assertFalse(res["chk_backup"])
		with open(ROOT + "/etc/image-version", "w") as f:
			f.write("distro=openatv\nimageversion=8.1\nimagebuild=001\n")
		self.assertIn("8.1", extras.image_id())
		self.assertEqual(extras.image_name(), "openatv 8.1")

	def test_updater_parse(self):
		from THAMER7.core import updater
		self.assertTrue(updater.newer("2.0.1", "2.0.0"))
		self.assertTrue(updater.newer("2.10.0", "2.9.9"))
		self.assertFalse(updater.newer("1.9.0", "2.0.0"))
		i = updater.parse_info('#!/bin/sh\nVERSION="2.1.0"\nPKG=x\n')
		self.assertEqual(i["version"], "2.1.0")
		self.assertTrue(i["url"].endswith("packages/enigma2-plugin-extensions-thamer7channels_2.1.0_all.ipk"))
		i = updater.parse_info('{"version": "2.2.0", "notes_ar": ["a"]}')
		self.assertEqual(i["notes_ar"], ["a"])
		with self.assertRaises(ValueError):
			updater.parse_info("<html>404</html>")
		ok, out = updater.install(ROOT + "/nothing.ipk", runner=lambda cmd: (0, b"Installing x\nConfiguring x\n"))
		self.assertTrue(ok)
		self.assertIn("--force-reinstall", updater.install_cmd("/tmp/a.ipk"))
		ok, out = updater.install(ROOT + "/nothing.ipk", runner=lambda cmd: (255, b"Collected errors: * opkg_install"))
		self.assertFalse(ok)

	def test_qr(self):
		from THAMER7.core import qr
		m = qr.encode("http://192.168.1.50:8787/#pin=123456")
		self.assertEqual(len(m), 29)
		data = qr.png(m, 4)
		self.assertTrue(data.startswith(b"\x89PNG"))


class NLTests(unittest.TestCase):
	def test_parse(self):
		r, s, u = nlcmd.parse(u"ضع القنوات العراقية أولا ثم الرياضة ثم السعودية")
		self.assertEqual(r["sections"][:3], [{"country": "IQ"}, {"category": "sports"}, {"country": "SA"}])
		r, s, u = nlcmd.parse(u"رتب حسب القمر ثم النوع")
		self.assertEqual(r["levels"], ["sat", "category"])
		r, s, u = nlcmd.parse("sports first then iraq, hide shopping, news last")
		self.assertEqual(r["sections"][0], {"category": "sports"})
		self.assertEqual(r["sections"][1], {"country": "IQ"})
		self.assertEqual(r["sections"][-1], {"category": "news"})
		self.assertEqual(r["hide"], ["shopping"])
		self.assertIsNone(nlcmd.parse(u"مرحبا")[0])
		self.assertEqual(nlcmd.parse(u"الوثائقية أولا")[0]["sections"][0], {"category": "documentary"})


class SignalTests(unittest.TestCase):
	def test_drift_and_weather(self):
		st = Store(tempfile.mktemp())
		now = time.time()
		for d in range(30):
			for p in range(2):
				signal.record(st, "tp%d" % p, 3530, 13.0 - d * 0.1, ts=now - (29 - d) * 86400 + p)
		v, det = signal.analyze(st, now)
		# values go from 13 down to 10.1 over 30 days on both transponders -> dish
		self.assertEqual(v[0]["status"], "dish")
		st2 = Store(tempfile.mktemp())
		t0 = now - 5 * 86400
		seq = [12, 12, 12, 7, 6, 12, 12, 12, 6, 12, 12, 12]
		for i, val in enumerate(seq):
			signal.record(st2, "a", 260, val, ts=t0 + i * 1800)
		self.assertEqual(signal.rain_events(st2["signal"]["a"], now), 2)


if __name__ == "__main__":
	unittest.main(verbosity=1)
