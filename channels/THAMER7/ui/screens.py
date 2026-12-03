# -*- coding: utf-8 -*-
"""All THAMER 7 feature screens."""
import time

from Components.ActionMap import ActionMap
from Components.ConfigList import ConfigListScreen
from Components.Label import Label
from Components.config import config, getConfigListEntry, ConfigSelection, configfile
from Screens.MessageBox import MessageBox
from Screens.ChoiceBox import ChoiceBox

from .base import T7ListScreen, T7Screen, row, set_color, LIST_W
from .theme import C, s, color_name
from .. import e2
from ..core.i18n import _, lang
from ..core.lamedb import sat_name, key_str, orbital
from ..core.classifier import category_label, country_label, COUNTRIES
from ..core.sorter import PRESET_LABELS, DEFAULT_COUNTRY_ORDER
from ..core.remap import AUTO_CONFIDENCE
from ..core import sync


def conf_color(c):
	if c >= AUTO_CONFIDENCE:
		return C["green"]
	if c >= 0.6:
		return C["gold"]
	return C["red"]


def fmt_time(ts):
	if not ts:
		return _("never")
	return time.strftime("%d.%m.%Y %H:%M", time.localtime(ts))


def pick_bouquet(session, cb, current=None):
	eng = e2.engine()
	items = [(b.display_name(), b.filename) for b in eng.user_bouquets()]
	if not items:
		return
	sel = 0
	for i, (_n, f) in enumerate(items):
		if f == current:
			sel = i
	session.openWithCallback(lambda r: r and cb(r[1]), ChoiceBox, title=_("k_bouquet"), list=items, selection=sel)


def current_bouquet():
	eng = e2.engine()
	f = e2.CFG.last_bouquet.value
	if f and eng.bouquet(f):
		return f
	b = eng.main_bouquet()
	return b.filename if b else None


def remember_bouquet(f):
	e2.CFG.last_bouquet.value = f
	e2.CFG.last_bouquet.save()


def set_row(lst, idx, r):
	lst.update_row(idx, r)


# ====================================================================== repair
class T7Repair(T7ListScreen):
	ICON = ("wrench", "red")

	def __init__(self, session):
		T7ListScreen.__init__(self, session, _("repair_title"), _("working"))
		self.plan = []
		self.sel = set()
		self.standard_actions({"ok": self.toggle, "green": self.apply, "yellow": self.scan, "blue": self.select_all})
		self.set_keys(_("k_back"), _("k_apply"), _("k_scan"), _("k_all"))

	def layout_finished(self):
		self.later(self.load, 80)

	def load(self):
		eng = e2.engine()
		eng.reload_data()
		self.plan = eng.repair_plan()
		self.sel = set(i for i, it in enumerate(self.plan) if it["new_key"] and it["confidence"] >= AUTO_CONFIDENCE)
		ready = len(self.sel)
		self.set_sub(_("repair_found", len(self.plan), ready) if self.plan else _("repair_none"))
		cdb = eng.community
		self["info"].setText(_("comm_status", cdb.size, cdb.updated or "-") if cdb.size else _("comm_none"))
		self.fill()

	def _row(self, i):
		it = self.plan[i]
		eng = e2.engine()
		if not it["new_key"]:
			return row(i, it["name"] or it["old_ref"], _("not_found"), u"--", C["red"], C["red"], None, self.rtl,
				icon=("x", "red"))
		title = it["new_name"]
		svc = eng.db.get(it["new_key"])
		tp = eng.db.tp_of(svc) if svc else (it["insert"][0] if it.get("insert") else None)
		pos = svc.pos if svc else (it["insert"][1].pos if it.get("insert") else None)
		where = sat_name(pos, lang()) + ((u"  ·  " + tp.label()) if tp else u"")
		src = _("from_comm") if it["source"] == "community" else _("from_scan")
		if it["confidence"] < 0.6:
			src = _("low_conf")
		col = conf_color(it["confidence"])
		return row(i, title, _("was", it["name"]) + u"  ·  " + where + u"  ·  " + src, u"%d%% %s" % (int(it["confidence"] * 100), _("conf")), col, col,
			i in self.sel, self.rtl, icon=("dish", color_name(col)))

	def fill(self):
		self.set_rows([self._row(i) for i in range(len(self.plan))], _("repair_none"))

	def toggle(self):
		i = self["list"].getSelectionIndex()
		if i is None or i >= len(self.plan) or not self.plan[i]["new_key"]:
			return
		self.sel.symmetric_difference_update([i])
		set_row(self["list"], i, self._row(i))

	def select_all(self):
		ok = set(i for i, it in enumerate(self.plan) if it["new_key"])
		self.sel = set() if self.sel == ok else ok
		self.fill()

	def apply(self):
		items = [self.plan[i] for i in sorted(self.sel)]
		if not items:
			self.session.open(MessageBox, _("repair_nosel"), MessageBox.TYPE_INFO, timeout=4)
			return
		self.busy()

		def run():
			try:
				st = e2.engine().apply_repair(items)
				msg = _("repair_done", st["fixed"], st["entries"], st["picons"], st["epg"], st["timers"])
			except Exception as e:
				msg = _("error", e)
			self.session.openWithCallback(lambda *a: self.load(), MessageBox, msg, MessageBox.TYPE_INFO)
		self.later(run)

	def scan(self):
		def go(ans):
			if not ans:
				return
			e2.engine().snapshot_before_scan()
			try:
				from Screens.ScanSetup import ScanSimple as Scan
			except ImportError:
				from Screens.ScanSetup import ScanSetup as Scan
			self.session.openWithCallback(lambda *a: self.later(self.load, 300), Scan)
		self.session.openWithCallback(go, MessageBox, _("repair_scan_q"), MessageBox.TYPE_YESNO)


# ====================================================================== sort
class T7Sort(T7ListScreen):
	ICON = ("sort", "violet")

	def __init__(self, session):
		T7ListScreen.__init__(self, session, _("sort_title"), u"")
		self.bq = current_bouquet()
		self.meta = []
		self.standard_actions({"ok": self.choose, "green": self.choose, "yellow": self.change_bouquet,
			"blue": self.type_command})
		self.set_keys(_("k_back"), _("k_preview"), _("k_bouquet"), _("k_type"))

	def layout_finished(self):
		self.refresh()

	def refresh(self):
		eng = e2.engine()
		b = eng.bouquet(self.bq) if self.bq else None
		self.set_sub(_("sort_pick") + (u"  ·  " + b.display_name() if b else u""))
		self["info"].setText(_("locks_hint"))
		rows = []
		self.meta = []
		order = ["sat_cat", "country_cat", "sports_first", "mixed", "cat_only", "popular"]
		stripes = [C["violet"], C["teal"], C["red"], C["pink"], C["blue"], C["gold"]]
		icons = [("sat", "violet"), ("globe", "teal"), ("fire", "red"), ("sparkle", "pink"), ("list", "blue"),
			("trend", "gold")]
		for n, key in enumerate(order):
			lbl = PRESET_LABELS[key][0 if lang() == "ar" else 1]
			self.meta.append(("preset", key, lbl))
			rows.append(row(len(rows), lbl, u"", u"", None, stripes[n], None, self.rtl, icon=icons[n]))
		for name in sorted(eng.store["recipes"]):
			self.meta.append(("saved", name, name))
			rows.append(row(len(rows), name, _("custom"), u"", None, C["green"], None, self.rtl, icon=("star", "green")))
		self.meta.append(("command", None, _("custom")))
		rows.append(row(len(rows), _("custom") + u"...", _("sort_cmd"), u"", None, C["orange"], None, self.rtl,
			icon=("chat", "orange")))
		self.meta.append(("countries", None, _("sort_country")))
		co = eng.store.data.get("country_order") or []
		rows.append(row(len(rows), _("sort_country") + u"...", u" · ".join(country_label(c, lang()) for c in co[:5]),
			u"", None, C["grey"], None, self.rtl, icon=("flag", "grey")))
		self.set_rows(rows)

	def change_bouquet(self):
		def done(f):
			self.bq = f
			remember_bouquet(f)
			self.refresh()
		pick_bouquet(self.session, done, self.bq)

	def choose(self):
		i = self["list"].getSelectionIndex()
		if i is None or i >= len(self.meta):
			return
		kind, key, label = self.meta[i]
		if kind == "preset":
			self.preview({"preset": key}, label)
		elif kind == "saved":
			self.preview(e2.engine().store["recipes"][key], label)
		elif kind == "command":
			self.type_command()
		elif kind == "countries":
			self.session.openWithCallback(lambda *a: self.refresh(), T7CountryOrder)

	def type_command(self):
		from Screens.VirtualKeyBoard import VirtualKeyBoard
		self.session.openWithCallback(self._command, VirtualKeyBoard, title=_("sort_cmd"), text=u"")

	def _command(self, text):
		if not text:
			return
		recipe, summary, _unknown = e2.engine().parse_command(text)
		if not recipe:
			self.session.open(MessageBox, _("sort_cmd_bad"), MessageBox.TYPE_INFO, timeout=6)
			return
		self.preview(recipe, text, summary, save_as=text)

	def preview(self, recipe, label, summary=None, save_as=None):
		if not self.bq:
			return
		self.busy()

		def run():
			res = e2.engine().sort_preview(self.bq, recipe)
			self.busy(False)
			self.session.openWithCallback(self._applied, T7Preview, self.bq, res, label, summary or [], recipe, save_as)
		self.later(run)

	def _applied(self, ok=None):
		if ok:
			self.session.open(MessageBox, _("sort_done"), MessageBox.TYPE_INFO, timeout=3)
		self.refresh()


class T7Preview(T7ListScreen):
	ICON = ("sort", "teal")

	def __init__(self, session, bq, res, label, summary, recipe, save_as=None):
		T7ListScreen.__init__(self, session, _("sort_preview"), label)
		self.bq, self.res, self.recipe, self.save_as, self.label = bq, res, recipe, save_as, label
		self.summary = summary
		self.standard_actions({"green": self.apply, "ok": self.apply, "yellow": self.save_recipe})
		self.set_keys(_("k_back"), _("k_apply") if res and res.changed else u"", _("k_save") if save_as else u"", u"")

	def layout_finished(self):
		res = self.res
		rows = []
		if self.summary:
			rows.append(row(None, _("understood"), header=True, rtl=self.rtl))
		for line in self.summary:
			rows.append(row(None, line, u"", u"", None, C["orange"], None, self.rtl, icon=("chat", "orange")))
		if res is not None and res.moved:
			rows.append(row(None, _("sort_preview"), header=True, rtl=self.rtl))
		if res is None or not res.changed:
			self.set_sub(_("sort_nochange"))
		else:
			self.set_sub(_("sort_moved", len(res.moved), res.added_markers, res.locked))
			if res.hidden:
				rows.append(row(None, _("hidden_n", len(res.hidden)), u"", u"", None, C["grey"], None, self.rtl,
					icon=("eye_off", "grey")))
			for name, a, b in res.moved[:400]:
				up = b < a
				rows.append(row(None, name, _("moved_from_to", a, b), (u"+%d" if up else u"-%d") % abs(a - b),
					C["green"] if up else C["gold"], C["teal"] if up else C["violet"], None, self.rtl,
					icon=("up", "green") if up else ("down", "gold")))
		self.set_rows(rows, _("sort_nochange"))
		self["info"].setText(_("locks_hint"))

	def apply(self):
		if not self.res or not self.res.changed:
			return
		self.busy()

		def run():
			e2.engine().apply_sort(self.bq, self.res, _("sort_title") + u": " + self.label)
			self.close(True)
		self.later(run)

	def save_recipe(self):
		if not self.save_as:
			return
		st = e2.engine().store
		st["recipes"][self.save_as[:40]] = self.recipe
		st.save(force=True)
		self["key_yellow"].setText(u"")
		self._sync_pills()
		self.session.open(MessageBox, _("saved"), MessageBox.TYPE_INFO, timeout=2)


class T7CountryOrder(T7ListScreen):
	ICON = ("flag", "teal")

	def __init__(self, session):
		T7ListScreen.__init__(self, session, _("sort_country"), u"")
		eng = e2.engine()
		saved = eng.store.data.get("country_order")
		mine = e2.settings_dict()["countries"]
		self.order = saved or (mine + [c for c in DEFAULT_COUNTRY_ORDER if c not in mine])
		for c, _a, _e, _k in COUNTRIES:
			if c not in self.order:
				self.order.append(c)
		self.standard_actions({"ok": self.to_top, "yellow": lambda: self.shift(-1), "blue": lambda: self.shift(1),
			"green": self.save})
		self.set_keys(_("k_back"), _("k_save"), _("k_up"), _("k_down"))

	def layout_finished(self):
		self.set_sub(_("order_hint"))
		self.fill()

	def fill(self, idx=0):
		rows = [row(i, u"%d.  %s" % (i + 1, country_label(c, lang())), u"", c, C["muted"],
			C["teal"] if i < 3 else C["line"], None, self.rtl, icon=("flag", "teal" if i < 3 else "grey"))
			for i, c in enumerate(self.order)]
		self.set_rows(rows)
		self["list"].moveToIndex(idx)

	def to_top(self):
		i = self["list"].getSelectionIndex()
		self.order.insert(0, self.order.pop(i))
		self.fill(0)

	def shift(self, d):
		i = self["list"].getSelectionIndex()
		j = i + d
		if 0 <= j < len(self.order):
			self.order[i], self.order[j] = self.order[j], self.order[i]
			self.fill(j)

	def save(self):
		st = e2.engine().store
		st.data["country_order"] = list(self.order)
		st.save(force=True)
		self.close(True)


# ====================================================================== locks
class T7Locks(T7ListScreen):
	ICON = ("lock", "gold")

	def __init__(self, session):
		T7ListScreen.__init__(self, session, _("locks_title"), u"")
		self.bq = current_bouquet()
		self.entries = []
		self.standard_actions({"ok": self.toggle, "yellow": self.change_bouquet})
		self.set_keys(_("k_back"), u"", _("k_bouquet"), u"")

	def layout_finished(self):
		self.fill()

	def change_bouquet(self):
		def done(f):
			self.bq = f
			remember_bouquet(f)
			self.fill()
		pick_bouquet(self.session, done, self.bq)

	def _row(self, i):
		eng = e2.engine()
		e = self.entries[i]
		if e.kind == "marker":
			return row(i, e.marker_text, header=True, rtl=self.rtl)
		locked = eng.is_locked(self.bq, e)
		num = sum(1 for x in self.entries[:i + 1] if x.kind in ("service", "iptv"))
		return row(i, u"%d.  %s" % (num, eng.name_of(e)), u"", _("locked") if locked else u"",
			C["gold"], C["gold"] if locked else C["line"], None, self.rtl,
			icon=("lock", "gold") if locked else ("unlock", "grey"))

	def fill(self):
		eng = e2.engine()
		b = eng.bouquet(self.bq) if self.bq else None
		self.entries = [e for e in (b.entries if b else []) if e.kind in ("service", "iptv", "marker")]
		n = len(eng.store.locks_for(self.bq)) if self.bq else 0
		self.set_sub((b.display_name() if b else u"") + u"  ·  %d %s" % (n, _("locked")))
		self["info"].setText(_("locks_hint"))
		self.set_rows([self._row(i) for i in range(len(self.entries))])

	def toggle(self):
		i = self["list"].getSelectionIndex()
		if i is None or i >= len(self.entries) or self.entries[i].kind != "service":
			return
		e2.engine().toggle_lock(self.bq, self.entries[i])
		set_row(self["list"], i, self._row(i))
		n = len(e2.engine().store.locks_for(self.bq))
		b = e2.engine().bouquet(self.bq)
		self.set_sub(b.display_name() + u"  ·  %d %s" % (n, _("locked")))


# ====================================================================== clean-up
class T7Clean(T7ListScreen):
	ICON = ("sparkle", "teal")

	TABS = ()

	def __init__(self, session):
		self.TABS = (_("t_dead"), _("t_dups"), _("t_hd"), _("t_new"), _("t_unstable"))
		T7ListScreen.__init__(self, session, _("clean_title"), u"")
		self.bq = current_bouquet()
		self.data = {}
		self.meta = []
		self.standard_actions({"ok": self.act, "green": self.act, "yellow": self.change_bouquet}, tabs=True)
		self.set_keys(_("k_back"), _("k_fix"), _("k_bouquet"), u"")

	def layout_finished(self):
		T7ListScreen.layout_finished(self)
		self.later(self.load, 80)

	def change_bouquet(self):
		def done(f):
			self.bq = f
			remember_bouquet(f)
			self.load()
		pick_bouquet(self.session, done, self.bq)

	def load(self):
		eng = e2.engine()
		eng.reload_data()
		self.data = {"dead": eng.dead(), "dups": eng.duplicates(self.bq) if self.bq else [],
			"hd": eng.hd_upgrades(self.bq) if self.bq else [], "new": eng.recent_new(), "unstable": eng.unstable()}
		b = eng.bouquet(self.bq) if self.bq else None
		self.set_sub(u"%s  ·  %s %d  ·  %s %d  ·  HD %d  ·  %s %d" % (b.display_name() if b else u"",
			_("t_dead"), len(self.data["dead"]), _("t_dups"), len(self.data["dups"]), len(self.data["hd"]),
			_("t_new"), len(self.data["new"])))
		self.fill()

	def fill(self):
		tab = ["dead", "dups", "hd", "new", "unstable"][self.tab]
		rows = []
		self.meta = []
		for d in self.data.get(tab, []):
			if tab == "dead":
				sub = _("missing") if d["why"] == "missing" else _("last_ok", fmt_time(d.get("last_ok")))
				rows.append(row(len(rows), d["name"], sub, u"", None, C["red"], None, self.rtl, icon=("x", "red")))
			elif tab == "dups":
				sub = u" · ".join(u"%s (%s)" % (n, sat_name(p, lang())) for _r, n, p in d["drop"])
				rows.append(row(len(rows), _("keep", d["name"]), sub, u"×%d" % (len(d["drop"]) + 1), C["gold"],
					C["gold"], None, self.rtl, icon=("copy", "gold")))
			elif tab == "hd":
				rows.append(row(len(rows), d["hd_name"], _("was", d["sd_name"]) + u"  ·  " + sat_name(d["pos"], lang()),
					u"HD", C["teal"], C["teal"], None, self.rtl, icon=("hd", "teal")))
			elif tab == "new":
				sub = u"%s · %s · %s" % (country_label(d.get("country"), lang()), category_label(d.get("category"), lang()),
					sat_name(d.get("pos"), lang()))
				rows.append(row(len(rows), d["name"], sub, _("new_badge"), C["green"], C["green"], None, self.rtl,
					icon=("plus", "green")))
			else:
				name, cnt = d
				rows.append(row(len(rows), name, _("moves_n", cnt), str(cnt), C["orange"], C["orange"], None, self.rtl,
					icon=("trend", "orange")))
			self.meta.append((tab, d))
		self.set_rows(rows, _("empty"))
		self["key_green"].setText(_("k_fix") if tab != "unstable" and self.meta else u"")
		self._sync_pills()

	def act(self):
		i = self["list"].getSelectionIndex()
		if i is None or i >= len(self.meta):
			return
		tab, d = self.meta[i]
		eng = e2.engine()
		if tab == "dead":
			q, fn = _("remove_q", d["name"]), lambda: eng.edit_bouquet(d["bouquet"], "remove", d["ref"], label=d["name"])
		elif tab == "dups":
			q = _("remove_q", u", ".join(n for _r, n, _p in d["drop"]))
			fn = lambda: eng.edit_bouquet(self.bq, "remove", [r for r, _n, _p in d["drop"]], label=d["name"])
		elif tab == "hd":
			q = _("replace_q", d["sd_name"], d["hd_name"])
			fn = lambda: eng.edit_bouquet(self.bq, "replace", d["sd_ref"], d["hd_ref"], label=d["hd_name"])
		elif tab == "new":
			q, fn = _("add_q", d["name"]), lambda: eng.edit_bouquet(self.bq, "add", d["ref"], label=d["name"])
		else:
			return

		def done(ans):
			if ans:
				fn()
				self.load()
		self.session.openWithCallback(done, MessageBox, q, MessageBox.TYPE_YESNO)


# ====================================================================== signal
class SignalMeter(object):
	"""Tunes one channel per satellite, reads SNR/lock from the tuner, then returns to the original channel."""
	WAIT = 6500

	def __init__(self, session, targets, on_progress, on_done):
		from enigma import eTimer
		self.session, self.targets = session, list(targets)
		self.on_progress, self.on_done = on_progress, on_done
		self.i = 0
		self.results = []
		self.stopped = False
		nav = session.nav
		try:
			self.restore = nav.getCurrentlyPlayingServiceOrGroup()
		except Exception:
			self.restore = nav.getCurrentlyPlayingServiceReference()
		self.timer = eTimer()
		from .anim import _connect
		_connect(self.timer, self.read)

	def start(self):
		self.next()

	def next(self):
		if self.stopped:
			return
		if self.i >= len(self.targets):
			self.finish()
			return
		pos, ref, name = self.targets[self.i]
		self.on_progress(self.i + 1, len(self.targets), pos, name)
		try:
			from enigma import eServiceReference
			self.session.nav.playService(eServiceReference(ref))
		except Exception:
			pass
		self.timer.start(self.WAIT, True)

	def read(self):
		pos, ref, name = self.targets[self.i]
		snr, locked = None, False
		try:
			st = self.session.nav.getCurrentService().frontendInfo().getFrontendStatus()
			locked = bool(st.get("tuner_locked", 0))
			q = st.get("tuner_signal_quality_db")
			if q is not None and q > 0:
				snr = q / 100.0 if q > 100 else float(q)
		except Exception:
			pass
		eng = e2.engine()
		from ..core.lamedb import parse_ref
		svc = eng.db.get(parse_ref(ref))
		if svc and locked and snr:
			tp = eng.db.tp_of(svc)
			eng.record_signal(key_str(svc.tp_key), svc.pos, snr, tp.label() if tp else u"", force=True)
		self.results.append((pos, snr if locked else None))
		self.i += 1
		self.next()

	def stop(self):
		self.stopped = True
		self.timer.stop()
		self.finish()

	def finish(self):
		self.timer.stop()
		try:
			if self.restore:
				self.session.nav.playService(self.restore)
		except Exception:
			pass
		e2.engine().store.save(force=True)
		done, self.on_done = self.on_done, None
		if done:
			done(self.results)


def snr_color(snr):
	if snr is None:
		return "grey"
	if snr >= 10:
		return "green"
	if snr >= 7:
		return "gold"
	return "red"


class T7Signal(T7ListScreen):
	ICON = ("dish", "blue")
	TABS = ()

	def __init__(self, session):
		self.TABS = (_("t_sats"), _("t_tps"))
		T7ListScreen.__init__(self, session, _("signal_title"), u"")
		self.sats = []
		self.meter = None
		self.standard_actions({"ok": self.measure_one, "yellow": self.measure_one, "green": self.measure_all,
			"cancel": self.back, "red": self.back}, tabs=True)
		self.set_keys(_("k_back"), _("k_measure_all"), _("k_measure_one"), u"")

	def layout_finished(self):
		T7ListScreen.layout_finished(self)
		self.load()

	def load(self):
		eng = e2.engine()
		eng.reload_data()
		self.sats = eng.satellites()
		verdicts, self.details = eng.signal_report()
		worst = "ok"
		order = ["lnb", "dish", "partial", "weather", "ok"]
		for v in verdicts:
			if order.index(v["status"]) < order.index(worst):
				worst = v["status"]
		measured = sum(1 for d in self.sats if d["avg"] is not None)
		head = _("sig_" + worst) if verdicts else _("sig_empty")
		self.set_sub(_("sats_count", len(self.sats), measured) + u"  ·  " + head)
		self.fill()

	def fill(self):
		rows = []
		if self.tab == 0:
			for i, d in enumerate(self.sats):
				col = snr_color(d["avg"])
				if d["status"] in ("dish", "lnb", "partial"):
					col = "red"
				sub = _("sat_sub", orbital(d["pos"]), d["channels"], d["tps"])
				if d["last"]:
					sub += u"  ·  " + _("last_measure", fmt_time(d["last"]))
				badge = (u"%.1f dB" % d["avg"]) if d["avg"] is not None else _("not_measured")
				rows.append(row(i, sat_name(d["pos"], lang()), sub, badge, C[col], C[col], None, self.rtl,
					spark=d["series"] if d["avg"] is not None else None, spark_color=C[col], icon=("dish", col)))
			self.set_rows(rows, _("sig_empty"))
		else:
			for d in self.details:
				col = {"ok": "teal", "weather": "blue"}.get(d["status"], "red")
				sub = (_("avg_db", d["avg"]) if d["avg"] is not None else u"--") + u"  ·  " + _("change_db", d["change"])
				rows.append(row(None, sat_name(d["pos"], lang()) + u"  ·  " + (d["label"] or d["tp"]), sub,
					u"", None, C[col], None, self.rtl, spark=d["series"], spark_color=C[col], icon=("chart", col)))
			self.set_rows(rows, _("sig_empty"))
		self.set_keys(_("k_back"), _("k_measure_all"), _("k_measure_one") if self.tab == 0 else u"", u"")

	# ---- measuring
	def measure_all(self):
		self._ask([d["pos"] for d in self.sats])

	def measure_one(self):
		if self.tab != 0 or not self.sats:
			return
		i = self["list"].current_data()
		if i is None:
			return
		self._ask([self.sats[i]["pos"]])

	def _ask(self, positions):
		if self.meter:
			return
		targets = e2.engine().probe_targets(positions)
		if not targets:
			self.session.open(MessageBox, _("sig_empty"), MessageBox.TYPE_INFO, timeout=4)
			return

		def go(ans):
			if not ans:
				return
			self.meter = SignalMeter(self.session, targets, self._progress, self._done)
			self.meter.start()
		self.session.openWithCallback(go, MessageBox, _("measure_q", len(targets)), MessageBox.TYPE_YESNO)

	def _progress(self, i, n, pos, name):
		self["subtitle"].setText(_("measuring", i, n, sat_name(pos, lang()) + u" - " + name))

	def _done(self, results):
		self.meter = None
		ok = sum(1 for _p, v in results if v)
		self.load()
		self.session.open(MessageBox, _("measure_done", ok, len(results) - ok), MessageBox.TYPE_INFO, timeout=6)

	def back(self):
		if self.meter:
			self.meter.stop()
			return
		self.close()


# ====================================================================== smart
class T7Smart(T7ListScreen):
	ICON = ("bulb", "pink")

	def __init__(self, session):
		T7ListScreen.__init__(self, session, _("smart_title"), u"")
		self.events = []
		self.standard_actions({"green": self.rebuild, "yellow": self.season})
		self.set_keys(_("k_back"), _("now_for_you"), _("s_season")[:14], u"")

	def layout_finished(self):
		self.later(self.load, 80)

	def load(self):
		eng = e2.engine()
		try:
			self.events = eng.events_from_rows(e2.epg_rows(eng))
		except Exception:
			self.events = []
		rows = [row(None, _("s_season"), header=True, rtl=self.rtl),
			row(None, eng.season_status(), u"", u"", None, C["pink"], None, self.rtl,
				icon=("moon", "pink") if u"رمضان" in eng.season_status() else ("calendar", "pink")),
			row(None, _("events_today"), header=True, rtl=self.rtl)]
		if self.events:
			for ev in self.events[:6]:
				badge = _("live") if ev["live"] else time.strftime("%H:%M", time.localtime(ev["begin"]))
				rows.append(row(None, ev["title"], ev["channel"], badge, C["red"] if ev["live"] else C["teal"],
					C["red"] if ev["live"] else C["teal"], None, self.rtl,
					icon=("live", "red") if ev["live"] else ("clock", "teal")))
		else:
			rows.append(row(None, _("no_events"), u"", u"", None, C["line"], None, self.rtl, icon=("clock", "grey")))
		from ..core.smart import now_for_you
		ranked = now_for_you(eng.store, limit=8)
		rows.append(row(None, _("now_for_you") + u"  ·  %02d:00" % time.localtime().tm_hour, header=True, rtl=self.rtl))
		for sc, ks, name in ranked:
			rows.append(row(None, name, u"", u"%.0f" % sc, C["violet"], C["violet"], None, self.rtl, icon=("tv", "violet")))
		rows.append(row(None, _("top_ch"), header=True, rtl=self.rtl))
		for ks, name, secs in eng.top_watched(6):
			rows.append(row(None, name, u"", _("hours", secs / 3600.0), C["gold"], C["gold"], None, self.rtl,
				icon=("star", "gold")))
		peak = eng.peak_hour()
		self.set_sub((_("peak", peak) if peak is not None else _("now_for_you")) + u"  ·  " +
			_("langs_learned", len(eng.store["langs"])))
		self.set_rows(rows)

	def rebuild(self):
		n = e2.engine().build_now_bouquet(self.events)
		self.session.open(MessageBox, _("now_built", n), MessageBox.TYPE_INFO, timeout=4)

	def season(self):
		e2.engine().season_tick()
		self.load()


# ====================================================================== history
class T7History(T7ListScreen):
	ICON = ("clock", "green")

	def __init__(self, session):
		T7ListScreen.__init__(self, session, _("history_title"), u"")
		self.meta = []
		self.standard_actions({"ok": self.undo, "green": self.undo})
		self.set_keys(_("k_back"), _("k_undo"), u"", u"")

	def layout_finished(self):
		self.fill()

	def fill(self):
		eng = e2.engine()
		snaps = set(m["id"] for m in eng.snapshots())
		self.meta = []
		rows = []
		colors = {"repair": C["violet"], "sort": C["teal"], "undo": C["gold"], "sync": C["blue"]}
		hicons = {"repair": ("wrench", "violet"), "sort": ("sort", "teal"), "undo": ("undo", "gold"),
			"sync": ("sync", "blue"), "season": ("moon", "pink")}
		for h in eng.history():
			can = h.get("snapshot") in snaps
			self.meta.append(h if can else None)
			title = (h.get("summary") or h.get("action") or u"").split(u"\n")[0]
			rows.append(row(len(rows), title, fmt_time(h.get("t")), _("k_undo") if can else u"", C["gold"],
				colors.get(h.get("action"), C["grey"]), None, self.rtl,
				icon=hicons.get(h.get("action"), ("clock", "grey"))))
		self.set_sub(u"%d" % len(rows))
		self.set_rows(rows, _("no_history"))

	def undo(self):
		i = self["list"].getSelectionIndex()
		if i is None or i >= len(self.meta) or not self.meta[i]:
			return
		h = self.meta[i]

		def done(ans):
			if ans:
				e2.engine().undo(h["snapshot"])
				self.session.open(MessageBox, _("undo_done"), MessageBox.TYPE_INFO, timeout=3)
				self.fill()
		self.session.openWithCallback(done, MessageBox,
			_("undo_q", (h.get("summary") or u"").split(u"\n")[0], fmt_time(h.get("t"))), MessageBox.TYPE_YESNO)


# ====================================================================== settings
SETTINGS_BODY = u"""
	<ePixmap pixmap="{img:cfgpanel}" position="80,206" size="1760,650" alphatest="blend" zPosition="1" />
	<widget name="config" position="100,218" size="1720,626" font="Regular;30" itemHeight="58" backgroundColor="#00131B33" foregroundColor="{text}" backgroundColorSelected="#003A2F8F" foregroundColorSelected="#00FFFFFF" scrollbarMode="showOnDemand" scrollbarWidth="5" enableWrapAround="1" zPosition="2" />
	<ePixmap pixmap="{img:infobar}" position="80,862" size="1760,104" alphatest="blend" zPosition="1" />
	<ePixmap pixmap="{img:tc_tv_violet}" position="%s,894" size="40,40" alphatest="blend" zPosition="3" />
	<widget name="info" position="%s,866" size="1620,96" font="Regular;25" foregroundColor="{teal}" backgroundColor="{panel}" transparent="1" halign="%s" valign="center" zPosition="3" />
"""


class T7Settings(T7Screen, ConfigListScreen):
	ICON = ("gear", "grey")

	def __init__(self, session):
		T7Screen.__init__(self, session, _("settings_title"), u"")
		self["info"] = Label(u"")
		self.intro_widgets = ["config", "info"]
		eng = e2.engine()
		ch = [(b.filename, b.display_name()) for b in eng.user_bouquets()] or [("", "-")]
		cur = e2.CFG.main_bouquet.value if e2.CFG.main_bouquet.value in [c[0] for c in ch] else ch[0][0]
		self.main_bq = ConfigSelection(default=cur, choices=ch)
		mine = e2.settings_dict()["countries"]
		self.my_country = ConfigSelection(default=(mine[0] if mine else "IQ"), choices=e2.country_choices())
		c = e2.CFG
		lst = [
			getConfigListEntry(_("s_lang"), c.language),
			getConfigListEntry(_("k_bouquet"), self.main_bq),
			getConfigListEntry(_("s_countries"), self.my_country),
			getConfigListEntry(_("s_auto_fix"), c.auto_fix),
			getConfigListEntry(_("s_check"), c.check_every),
			getConfigListEntry(_("s_standby"), c.standby_probe),
			getConfigListEntry(_("s_notify"), c.notify_new),
			getConfigListEntry(_("s_now"), c.now_bouquet),
			getConfigListEntry(_("s_events"), c.events),
			getConfigListEntry(_("s_season"), c.seasonal),
			getConfigListEntry(_("s_anim"), c.animations),
			getConfigListEntry(_("s_intro"), c.intro),
			getConfigListEntry(_("s_keep"), c.keep),
			getConfigListEntry(_("s_web"), c.web),
			getConfigListEntry(_("s_port"), c.port),
			getConfigListEntry(_("s_comm_url"), c.community_url),
			getConfigListEntry(_("s_report"), c.report),
			getConfigListEntry(_("s_report_url"), c.report_url),
			getConfigListEntry(_("s_peer"), c.peer),
			getConfigListEntry(_("s_peer_pin"), c.peer_pin),
		]
		ConfigListScreen.__init__(self, lst, session=session)
		self["actions"] = ActionMap(["OkCancelActions", "ColorActions", "VirtualKeyboardActions"], {
			"cancel": self.cancel, "red": self.cancel, "green": self.save, "ok": self.ok,
			"yellow": self.update_community, "blue": self.pull, "showVirtualKeyboard": self.ok}, -2)
		self.set_keys(_("k_back"), _("k_save"), _("k_community"), _("k_pull"))

	def body(self):
		if self.rtl:
			return SETTINGS_BODY % (1776, 140, "right")
		return SETTINGS_BODY % (104, 160, "left")

	def layout_finished(self):
		self.show_info()

	def show_info(self):
		eng = e2.engine()
		web = _("web_info", e2.local_ip(), e2.CFG.port.value, eng.store["pin"]) if e2.CFG.web.value else u""
		comm = _("comm_status", eng.community.size, eng.community.updated or "-") if eng.community.size else _("comm_none")
		self["info"].setText(web + u"\n" + comm)
		self.set_sub(u"v1.5  ·  " + comm)

	def ok(self):
		cur = self["config"].getCurrent()
		if cur and cur[1] in (e2.CFG.community_url, e2.CFG.report_url, e2.CFG.peer, e2.CFG.peer_pin):
			from Screens.VirtualKeyBoard import VirtualKeyBoard

			def done(text):
				if text is not None:
					cur[1].value = text
					self["config"].invalidateCurrent()
			self.session.openWithCallback(done, VirtualKeyBoard, title=cur[0], text=cur[1].value)

	def save(self):
		for x in self["config"].list:
			x[1].save()
		e2.CFG.main_bouquet.value = self.main_bq.value
		e2.CFG.main_bouquet.save()
		mine = e2.settings_dict()["countries"]
		first = self.my_country.value
		e2.CFG.countries.value = u",".join([first] + [x for x in mine if x != first])
		e2.CFG.countries.save()
		configfile.save()
		e2.refresh_settings()
		try:
			from ..plugin import restart_services
			restart_services()
		except Exception:
			pass
		self.close(True)

	def cancel(self):
		for x in self["config"].list:
			x[1].cancel()
		self.close(False)

	def update_community(self):
		def done(ok, info):
			self.show_info()
			msg = (_("comm_status", info, time.strftime("%Y-%m-%d"))) if ok else _("error", info)
			self.session.open(MessageBox, msg, MessageBox.TYPE_INFO, timeout=5)
		self["info"].setText(_("working"))
		e2.fetch_community(done)

	def pull(self):
		def done(ok, info):
			msg = _("pull_done", info) if ok else _("pull_fail", info)
			self.session.open(MessageBox, msg, MessageBox.TYPE_INFO, timeout=6)
		self["info"].setText(_("working"))
		e2.pull_from_peer(done)
