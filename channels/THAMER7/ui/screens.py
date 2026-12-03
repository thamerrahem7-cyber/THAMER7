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
	"""The bouquet the screens work on (its THAMER 7 copy when "new bouquet" mode is on and one exists)."""
	eng = e2.engine()
	f = e2.CFG.last_bouquet.value
	if not (f and eng.bouquet(f)):
		b = eng.main_bouquet()
		f = b.filename if b else None
	return eng.view_of(f) if f else None


def bouquet_label(f):
	eng = e2.engine()
	b = eng.bouquet(f) if f else None
	if not b:
		return u""
	src = eng.source_of(f)
	if src and eng.bouquet(src):
		return b.display_name() + u"  ·  " + _("is_copy", eng.bouquet(src).display_name())
	return b.display_name()


def written(screen, target):
	"""After a change: work on the bouquet that was written from now on; tell if it is a new copy."""
	if not target or target is True:
		return u""
	old = getattr(screen, "bq", None)
	if hasattr(screen, "bq"):
		screen.bq = target
	eng = e2.engine()
	remember_bouquet(eng.source_of(target) or target)
	if eng.is_copy(target) and old != target:
		return u"\n\n" + _("saved_copy", eng.bouquet(target).display_name())
	return u""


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
		self.comm_line = u""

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
		self["info"].setText(_("rp_hint"))
		self.fill()

	def _row(self, i):
		it = self.plan[i]
		eng = e2.engine()
		if not it["new_key"]:
			return row(i, it["name"] or it["old_ref"], _("not_found") + u"  ·  " + _("rp_nf_s"), u"--", C["red"], C["red"],
				i in self.sel, self.rtl, icon=("x", "red"))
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
		if i is None or i >= len(self.plan):
			return
		self.sel.symmetric_difference_update([i])
		set_row(self["list"], i, self._row(i))

	def select_all(self):
		ok = set(range(len(self.plan)))
		self.sel = set() if self.sel == ok else ok
		self.fill()

	def apply(self):
		items = [self.plan[i] for i in sorted(self.sel)]
		if not items:
			self.session.open(MessageBox, _("repair_nosel"), MessageBox.TYPE_INFO, timeout=4)
			return
		found = [it for it in items if it["new_key"]]
		lost = [it for it in items if not it["new_key"]]
		if not lost:
			return self._run(found, None)
		opts = [(_("rp_del"), "del"), (_("rp_sink"), "sink"), (_("rp_keep"), "keep")]
		self.session.openWithCallback(lambda r: r and self._run(found, lost, r[1]), ChoiceBox,
			title=_("rp_what", len(lost)), list=opts)

	def _run(self, found, lost, how=None):
		self.busy()

		def run():
			eng = e2.engine()
			msg = []
			try:
				if found:
					st = eng.apply_repair(found)
					msg.append(_("repair_done", st["fixed"], st["entries"], st["picons"], st["epg"], st["timers"]))
				if lost and how in ("del", "sink"):
					by = {}
					for it in lost:
						by.setdefault(it["bouquet"], set()).add(it["old_ref"])
					if how == "del":
						n = eng.bulk([(f, "remove", list(r), None) for f, r in by.items()], _("rp_del"))
					else:
						n = eng.sink_refs(by, _("rp_sink"))
					msg.append(_("rp_done_nf", n, _("rp_del") if how == "del" else _("rp_sink")))
			except Exception as e:
				msg.append(_("error", e))
			self.busy(False)
			self.session.openWithCallback(lambda *a: self.load(), MessageBox, u"\n\n".join(msg) or _("repair_nosel"),
				MessageBox.TYPE_INFO)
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


# ====================================================================== shared channel row
def channel_row(eng, entry, data, rtl, badge=u"", badge_color=None, stripe=None, check=None, prefix=u"",
		icon=None, sub=None):
	"""A channel with its picon (or a tile), name, small country flag and 'satellite · type' line."""
	name = eng.name_of(entry)
	t, pos = eng.tags_of(entry)
	if sub is None:
		parts = []
		if pos is not None:
			parts.append(sat_name(pos, lang()))
		if t.category:
			parts.append(category_label(t.category, lang()))
		if t.country:
			parts.append(country_label(t.country, lang()))
		sub = u"  ·  ".join(parts)
	return row(data, prefix + name, sub, badge, badge_color, stripe, check, rtl,
		picon=eng.picon_for(entry, name), small_flag=t.country or None, icon=icon or ("tv", "violet"))


def show_result(session, r, extra=u""):
	if r is None or not r.get("front"):
		session.open(MessageBox, _("result_none"), MessageBox.TYPE_INFO, timeout=6)
		return
	names = r.get("names") or []
	more = u"  ..." if r["front"] > len(names) else u""
	session.open(MessageBox, _("result", r["front"], u"، ".join(names) + more) + extra, MessageBox.TYPE_INFO, timeout=12)


CAT_ICONS = {"sports": ("fire", "red"), "news": ("globe", "blue"), "general": ("tv", "violet"), "series": ("tv", "pink"),
	"movies": ("star", "gold"), "kids": ("star", "green"), "documentary": ("dish", "teal"), "music": ("sparkle", "pink"),
	"religious": ("moon", "pink"), "cooking": ("star", "orange"), "shopping": ("list", "blue"), "radio": ("live", "red")}


# ====================================================================== sort
class T7Sort(T7ListScreen):
	ICON = ("sort", "violet")

	def __init__(self, session):
		T7ListScreen.__init__(self, session, _("sort_title"), u"")
		self.bq = current_bouquet()
		self.meta = []
		self.standard_actions({"ok": self.choose, "green": self.choose, "yellow": self.change_bouquet,
			"blue": self.type_command})
		self.set_keys(_("k_back"), _("k_apply"), _("k_bouquet"), _("k_type"))

	def layout_finished(self):
		T7ListScreen.layout_finished(self)
		self.refresh()

	def refresh(self, index=1):
		eng = e2.engine()
		self.bq = current_bouquet()
		self.set_sub(_("sort_pick") + u"  ·  " + bouquet_label(self.bq))
		self["info"].setText(_("locks_hint"))
		mine = (e2.settings_dict()["countries"] or ["IQ"])[0]
		rows = []
		self.meta = []

		def add(meta, *a, **kw):
			self.meta.append(meta)
			rows.append(row(len(rows), *a, **kw))

		def head(text):
			self.meta.append(None)
			rows.append(row(None, text, header=True, rtl=self.rtl))
		head(_("bd_title"))
		add(("builder",), _("bd_entry"), _("bd_entry_s"), u"", None, C["gold"], None, self.rtl, icon=("sort", "teal"))
		mo = eng.store.data.get("my_order") or {}
		if mo.get("picks"):
			add(("myorder",), _("bd_saved"), u"  ·  ".join(u"%d %s" % (k + 1, T7Builder._label(tuple(p)))
				for k, p in enumerate(mo["picks"][:5])), u"", None, C["gold"], None, self.rtl, icon=("star", "gold"))
		head(_("sec_quick"))
		add(("auto",), _("q_auto"), _("q_auto_s"), u"", None, C["pink"], None, self.rtl, icon=("sparkle", "pink"))
		add(("front", {"countries": [mine]}, _("q_country", country_label(mine, lang()))),
			_("q_country", country_label(mine, lang())), _("q_country_s"), u"", None, C["teal"], None, self.rtl, flag=mine)
		add(("front", {"categories": ["sports"]}, _("q_sports")), _("q_sports"), _("q_sports_s"), u"", None, C["red"],
			None, self.rtl, icon=("fire", "red"))
		add(("watch",), _("q_watch"), _("q_watch_s"), u"", None, C["gold"], None, self.rtl, icon=("trend", "gold"))
		add(("sink",), _("q_sink"), _("q_sink_s"), u"", None, C["red"], None, self.rtl, icon=("down", "gold"))
		head(_("sec_pick"))
		add(("editor",), _("ed_entry"), _("ed_entry_s"), u"", None, C["orange"], None, self.rtl, icon=("list", "blue"))
		if eng.is_copy(self.bq) and eng.source_of(self.bq):
			add(("refresh",), _("refresh_copy"), _("refresh_copy_s"), u"", None, C["green"], None, self.rtl,
				icon=("sync", "blue"))
		add(("pick", "country"), _("p_country") + u"...", _("p_country_s"), u"", None, C["teal"], None, self.rtl,
			icon=("globe", "teal"))
		add(("pick", "category"), _("p_type") + u"...", _("p_type_s"), u"", None, C["blue"], None, self.rtl,
			icon=("list", "blue"))
		add(("pick", "satfirst"), _("p_sat") + u"...", _("p_sat_s"), u"", None, C["teal"], None, self.rtl,
			icon=("dish", "teal"))
		head(_("sec_adv"))
		for key, ic in (("sat_cat", ("dish", "teal")), ("country_cat", ("globe", "teal")), ("cat_only", ("list", "blue"))):
			lbl = PRESET_LABELS[key][0 if lang() == "ar" else 1]
			add(("preset", key, lbl), lbl, _("adv_s"), u"", None, C["violet"], None, self.rtl, icon=ic)
		for name in sorted(eng.store["recipes"]):
			add(("saved", name, name), name, _("custom"), u"", None, C["green"], None, self.rtl, icon=("star", "green"))
		add(("command",), _("custom") + u"...", _("sort_cmd"), u"", None, C["orange"], None, self.rtl,
			icon=("chat", "orange"))
		co = eng.store.data.get("country_order") or []
		add(("countries",), _("sort_country") + u"...", u" · ".join(country_label(c, lang()) for c in co[:5]) or
			_("p_country_s"), u"", None, C["grey"], None, self.rtl, icon=("flag", "grey"))
		self.set_rows(rows, index=index)

	def change_bouquet(self):
		def done(f):
			self.bq = f
			remember_bouquet(f)
			self.refresh()
		pick_bouquet(self.session, done, self.bq)

	def choose(self):
		i = self["list"].getSelectionIndex()
		if i is None or i >= len(self.meta) or not self.meta[i] or not self.bq:
			return
		m = self.meta[i]
		eng = e2.engine()
		kind = m[0]
		if kind == "editor":
			self.session.openWithCallback(lambda *a: self.refresh(i), T7Editor)
			return
		if kind == "builder":
			self.session.openWithCallback(lambda *a: self.refresh(i), T7Builder, self.bq)
			return
		if kind == "myorder":
			mo = eng.store.data.get("my_order") or {}
			picks = [tuple(p) for p in mo.get("picks", [])]
			self.busy()

			def again():
				r = eng.custom_order(self.bq, picks, bool(mo.get("headers")), label=_("bd_saved"))
				self.busy(False)
				show_result(self.session, r, written(self, r and r.get("target")))
				self.refresh(i)
			self.later(again)
			return
		if kind == "refresh":
			ok = eng.refresh_copy(self.bq)
			self.session.open(MessageBox, _("refresh_done") if ok else _("error", "-"), MessageBox.TYPE_INFO, timeout=4)
			self.refresh(i)
			return
		if kind in ("auto", "front", "watch", "sink"):
			self.busy()

			def run():
				if kind == "auto":
					r = eng.smart_auto(self.bq)
				elif kind == "watch":
					r = eng.sort_by_watching(self.bq)
				elif kind == "sink":
					src = self.bq
					n = eng.sink_dead(src)
					extra = written(self, eng.view_of(src)) if n else u""
					self.busy(False)
					self.session.open(MessageBox, (_("result_sink", n) + extra) if n else _("result_none"),
						MessageBox.TYPE_INFO, timeout=6)
					self.refresh(i)
					return
				else:
					r = eng.front(self.bq, label=m[2], **m[1])
				self.busy(False)
				show_result(self.session, r, written(self, r and r.get("target")))
				self.refresh(i)
			self.later(run)
		elif kind == "pick":
			self.session.openWithCallback(lambda *a: self.refresh(i), T7Pick, m[1], self.bq)
		elif kind == "preset":
			self.preview({"preset": m[1]}, m[2])
		elif kind == "saved":
			self.preview(eng.store["recipes"][m[1]], m[2])
		elif kind == "command":
			self.type_command()
		elif kind == "countries":
			self.session.openWithCallback(lambda *a: self.refresh(i), T7CountryOrder)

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
			self.session.open(MessageBox, _("sort_done") + written(self, ok), MessageBox.TYPE_INFO, timeout=6)
		self.refresh(self["list"].getSelectionIndex())


class T7Pick(T7ListScreen):
	"""Pick countries / types / satellites. OK applies at once; Yellow marks several; Green continues."""
	ICON = ("globe", "teal")

	def __init__(self, session, kind, bq, preset=None):
		self.kind, self.bq = kind, bq
		self.preset = preset or {}
		title = {"country": _("pick_country"), "category": _("pick_type")}.get(kind, _("pick_sat"))
		T7ListScreen.__init__(self, session, title, u"")
		self.options = []
		self.marked = []
		if kind == "scope":
			self.standard_actions({"ok": self.mark, "yellow": self.mark, "blue": self.mark_all, "green": self.go})
			self.set_keys(_("k_back"), _("k_apply"), _("k_mark"), _("k_markall"))
		elif kind == "satfirst":
			self.standard_actions({"ok": self.mark, "yellow": self.mark, "blue": self.mark_all, "green": self.now})
			self.set_keys(_("k_back"), _("k_sort_now"), _("k_mark"), _("k_markall"))
		else:
			self.standard_actions({"ok": self.mark, "yellow": self.go, "blue": self.mark_all, "green": self.now})
			self.set_keys(_("k_back"), _("k_sort_now"), _("k_choose_sats"), _("k_markall"))

	def layout_finished(self):
		T7ListScreen.layout_finished(self)
		eng = e2.engine()
		c = eng.counts(self.bq)
		if self.kind == "country":
			from ..core.classifier import COUNTRY_CODES
			opts = [(code, c["country"].get(code, 0)) for code in COUNTRY_CODES]
			opts.sort(key=lambda o: (o[1] == 0, -o[1]))
		elif self.kind == "category":
			from ..core.classifier import CATEGORY_CODES
			opts = [(code, c["category"].get(code, 0)) for code in CATEGORY_CODES]
			opts.sort(key=lambda o: (o[1] == 0, -o[1]))
		else:
			opts = sorted(((p, n) for p, n in c["sat"].items() if p is not None), key=lambda o: -o[1])
			if self.kind == "scope":
				opts = [("ALL", sum(n for _p, n in opts))] + opts
				self.marked = ["ALL"]
		self.options = opts
		hint = {"country": _("pick_hint2"), "category": _("pick_hint2"), "scope": _("pick_sat_hint")}.get(
			self.kind, _("pick_satfirst_hint2"))
		self["info"].setText(hint)
		self.set_sub(bouquet_label(self.bq))
		self.fill(0)

	def _row(self, i):
		code, n = self.options[i]
		sub = _("n_in_list", n) if n else _("none_in_list")
		check = code in self.marked
		badge = (u"%d" % (self.marked.index(code) + 1)) if check and self.kind != "scope" else u""
		if self.kind == "country":
			return row(i, country_label(code, lang()), sub, badge, C["teal"], C["teal"], check, self.rtl, flag=code)
		if self.kind == "category":
			return row(i, category_label(code, lang()), sub, badge, C["teal"], C["teal"], check, self.rtl,
				icon=CAT_ICONS.get(code, ("tv", "violet")))
		if code == "ALL":
			return row(i, _("all_sats"), _("all_sats_s"), u"", None, C["teal"], check, self.rtl, icon=("globe", "teal"))
		return row(i, sat_name(code, lang()), orbital(code) + u"  ·  " + sub, badge, C["teal"], C["teal"], check,
			self.rtl, icon=("dish", "teal" if n else "grey"))

	def fill(self, index=None):
		self.set_rows([self._row(i) for i in range(len(self.options))], index=self["list"].cur if index is None else index)

	def _cur(self):
		i = self["list"].current_data()
		return None if i is None else self.options[i][0]

	def mark(self):
		code = self._cur()
		if code is None:
			return
		if self.kind == "scope":
			if code == "ALL":
				self.marked = ["ALL"]
			else:
				self.marked = [m for m in self.marked if m != "ALL"]
				self.marked.remove(code) if code in self.marked else self.marked.append(code)
				if not self.marked:
					self.marked = ["ALL"]
			self.fill()
			return
		self.marked.remove(code) if code in self.marked else self.marked.append(code)
		self.fill()

	def mark_all(self):
		codes = [c for c, n in self.options if n and c != "ALL"]
		if self.kind == "scope":
			self.marked = ["ALL"]
		else:
			self.marked = [] if set(self.marked) >= set(codes) else codes
		self.fill()

	def now(self):
		"""Green: sort at once with what is marked (in the marked order), on all satellites."""
		chosen = list(self.marked) or ([self._cur()] if self._cur() is not None else [])
		if chosen:
			self.apply(chosen, [])

	def go(self):
		chosen = list(self.marked) or ([self._cur()] if self._cur() is not None else [])
		if not chosen:
			return
		if self.kind == "scope":
			self.close([] if "ALL" in chosen else chosen)
		elif self.kind == "satfirst":
			self.apply(chosen, [])
		else:
			self.session.openWithCallback(lambda sats: sats is not None and self.apply(chosen, sats), T7Pick, "scope",
				self.bq)

	def apply(self, codes, sats):
		eng = e2.engine()
		self.busy()

		def run():
			if self.kind == "country":
				label = _("q_country", u"، ".join(country_label(c, lang()) for c in codes))
				r = eng.front(self.bq, countries=codes, sats=sats, label=label)
			elif self.kind == "category":
				label = u"، ".join(category_label(c, lang()) for c in codes)
				r = eng.front(self.bq, categories=codes, sats=sats, label=label)
			else:
				label = u"، ".join(sat_name(p, lang()) for p in codes)
				r = eng.front(self.bq, sats=codes, label=label)
			self.busy(False)
			show_result(self.session, r, written(self, r and r.get("target")))
			self.marked = []
			self.layout_finished()
		self.later(run)


class T7Builder(T7ListScreen):
	"""Your own order: press OK on types / countries / satellites in the order you want (1, 2, 3 ...), then Green."""
	ICON = ("sort", "teal")

	def __init__(self, session, bq=None):
		T7ListScreen.__init__(self, session, _("bd_title"), u"")
		eng = e2.engine()
		self.bq = bq or current_bouquet()
		saved = eng.store.data.get("my_order") or {}
		self.picks = [tuple(p) for p in saved.get("picks", [])]
		self.headers = bool(saved.get("headers", False))
		self.targets = None                    # None = current bouquet, "ALL" = every bouquet, else [filenames]
		self.meta = []
		self.standard_actions({"ok": self.toggle, "green": self.apply, "yellow": self.where, "blue": self.flip_headers,
			"menu": self.clear})
		self._keys()

	def _keys(self):
		self.set_keys(_("k_back"), _("bd_apply") + (u"  (%d)" % len(self.picks) if self.picks else u""), _("bd_where"),
			_("bd_on") if self.headers else _("bd_off"))

	def layout_finished(self):
		T7ListScreen.layout_finished(self)
		self["info"].setText(_("bd_hint"))
		self.fill(1)

	def _files(self):
		eng = e2.engine()
		if self.targets == "ALL":
			return [b.filename for b in eng.user_bouquets()]
		if self.targets:
			return list(self.targets)
		return [self.bq] if self.bq else []

	def _counts(self):
		eng = e2.engine()
		tot = {"country": {}, "category": {}, "sat": {}}
		for f in self._files():
			c = eng.counts(eng.view_of(f))
			for k in tot:
				for v, n in c[k].items():
					tot[k][v] = tot[k].get(v, 0) + n
		return tot

	def _subline(self):
		eng = e2.engine()
		if self.picks:
			parts = [u"%d %s" % (i + 1, self._label(p)) for i, p in enumerate(self.picks[:6])]
			line = _("bd_order", u"  ·  ".join(parts) + (u"  ..." if len(self.picks) > 6 else u""))
		else:
			line = _("bd_none")
		if self.targets == "ALL":
			where = _("bd_where_all")
		else:
			names = [eng.bouquet(f).display_name() for f in self._files() if eng.bouquet(f)]
			where = u"، ".join(names[:2]) + (u" ..." if len(names) > 2 else u"")
		self.set_sub(line + u"   ·   " + _("bd_target", where))

	@staticmethod
	def _label(p):
		kind, v = p
		if kind == "category":
			return category_label(v, lang())
		if kind == "country":
			return country_label(v, lang())
		return sat_name(v, lang())

	def fill(self, index=None):
		from ..core.classifier import CATEGORY_CODES, COUNTRY_CODES
		eng = e2.engine()
		c = self._counts()
		self.meta = []
		rows = []

		def head(t):
			self.meta.append(None)
			rows.append(row(None, t, header=True, rtl=self.rtl))

		def opt(p, n, **kw):
			i = len(self.meta)
			self.meta.append(p)
			on = p in self.picks
			badge = u"%d" % (self.picks.index(p) + 1) if on else u""
			rows.append(row(i, self._label(p), _("bd_ch", n) if n else _("none_in_list"), badge, C["gold"],
				C["gold"] if on else (C["teal"] if n else C["line"]), on, self.rtl, **kw))
		head(_("bd_types"))
		cats = sorted(CATEGORY_CODES, key=lambda x: -c["category"].get(x, 0))
		for code in cats:
			opt(("category", code), c["category"].get(code, 0), icon=CAT_ICONS.get(code, ("tv", "violet")))
		head(_("bd_countries"))
		for code in sorted(COUNTRY_CODES, key=lambda x: -c["country"].get(x, 0)):
			opt(("country", code), c["country"].get(code, 0), flag=code)
		head(_("bd_sats"))
		seen = set()
		for pos, _n in sorted(c["sat"].items(), key=lambda o: -o[1]):
			if pos is not None:
				seen.add(pos)
				opt(("sat", pos), c["sat"][pos], icon=("dish", "teal"))
		for pos, _n in eng.all_satellites():
			if pos not in seen:
				opt(("sat", pos), 0, icon=("dish", "grey"))
		self._subline()
		self._keys()
		self.set_rows(rows, index=self["list"].cur if index is None else index)

	def toggle(self):
		i = self["list"].current_data()
		if i is None or i >= len(self.meta) or self.meta[i] is None:
			return
		p = self.meta[i]
		if p in self.picks:
			self.picks.remove(p)
		else:
			self.picks.append(p)
		self.fill()

	def clear(self):
		self.picks = []
		self.fill()

	def flip_headers(self):
		self.headers = not self.headers
		self._keys()

	def where(self):
		eng = e2.engine()
		opts = [(_("bd_where_all"), "ALL")]
		src = eng.source_of(self.bq) or self.bq
		for b in eng.user_bouquets():
			opts.append(((u"• " if b.filename == src else u"") + b.display_name(), b.filename))

		def done(r):
			if not r:
				return
			self.targets = "ALL" if r[1] == "ALL" else [eng.view_of(r[1])]
			self.fill()
		self.session.openWithCallback(done, ChoiceBox, title=_("bd_where"), list=opts)

	def apply(self):
		if not self.picks:
			self.session.open(MessageBox, _("bd_need"), MessageBox.TYPE_INFO, timeout=5)
			return
		eng = e2.engine()
		eng.store.data["my_order"] = {"picks": [list(p) for p in self.picks], "headers": self.headers}
		eng.store.touch()
		files = self._files()
		label = _("bd_title") + u": " + u"، ".join(self._label(p) for p in self.picks[:5])
		self.busy()

		def run():
			r = eng.custom_order_many(files, self.picks, self.headers, label=label)
			self.busy(False)
			extra = u""
			if r["targets"] and self.targets != "ALL":
				extra = written(self, r["targets"][0])
				if self.targets:
					self.targets = [r["targets"][0]]
			elif r["targets"] and any(eng.is_copy(t) for t in r["targets"]):
				extra = u"\n\n" + _("saved_copy", u"، ".join(eng.bouquet(t).display_name() for t in r["targets"][:3]))
			msg = _("bd_done", r["bouquets"], r["front"])
			if r["names"]:
				msg += u"\n" + u"، ".join(r["names"][:6])
			self.session.open(MessageBox, msg + extra, MessageBox.TYPE_INFO, timeout=12)
			self.fill()
		self.later(run)


class T7Preview(T7ListScreen):
	"""Shows the top of the list as it will be after sorting, with logos, flags and position changes."""
	ICON = ("sort", "teal")

	def __init__(self, session, bq, res, label, summary, recipe, save_as=None):
		T7ListScreen.__init__(self, session, _("sort_preview"), label)
		self.bq, self.res, self.recipe, self.save_as, self.label = bq, res, recipe, save_as, label
		self.summary = summary
		self.standard_actions({"green": self.apply, "ok": self.apply, "yellow": self.save_recipe})
		self.set_keys(_("k_back"), _("k_apply") if res and res.changed else u"", _("k_save") if save_as else u"", u"")

	def layout_finished(self):
		T7ListScreen.layout_finished(self)
		res = self.res
		eng = e2.engine()
		rows = []
		if self.summary:
			rows.append(row(None, _("understood"), header=True, rtl=self.rtl))
		for line in self.summary:
			rows.append(row(None, line, u"", u"", None, C["orange"], None, self.rtl, icon=("chat", "orange")))
		if res is None or not res.changed:
			self.set_sub(_("sort_nochange"))
		else:
			self.set_sub(_("sort_moved", len(res.moved), res.added_markers, res.locked))
			if res.hidden:
				rows.append(row(None, _("hidden_n", len(res.hidden)), u"", u"", None, C["grey"], None, self.rtl,
					icon=("eye_off", "grey")))
			rows.append(row(None, _("preview_top"), header=True, rtl=self.rtl))
			old = {}
			n = 0
			b = eng.bouquet(self.bq)
			for e in b.entries if b else []:
				if e.kind in ("service", "iptv"):
					n += 1
					old[id(e)] = n
			n = 0
			for e in res.entries:
				if len(rows) > 160:
					break
				if e.kind == "marker":
					rows.append(row(None, e.marker_text, header=True, rtl=self.rtl))
					continue
				if e.kind not in ("service", "iptv"):
					continue
				n += 1
				was = old.get(id(e), n)
				diff = was - n
				badge = (u"+%d" % diff) if diff > 0 else ((u"%d" % diff) if diff < 0 else u"")
				rows.append(channel_row(eng, e, None, self.rtl, badge, C["green"] if diff > 0 else C["gold"],
					prefix=u"%d.  " % n))
		self.set_rows(rows, _("sort_nochange"))
		self["info"].setText(_("locks_hint"))

	def apply(self):
		if not self.res or not self.res.changed:
			return
		self.busy()

		def run():
			self.close(e2.engine().apply_sort(self.bq, self.res, _("sort_title") + u": " + self.label) or True)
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
def _ent(ref):
	from ..core.bouquets import Entry, classify_ref
	return Entry(classify_ref(ref), ref)


class T7Locks(T7ListScreen):
	ICON = ("lock", "gold")

	def __init__(self, session):
		T7ListScreen.__init__(self, session, _("locks_title"), u"")
		self.bq = current_bouquet()
		self.entries = []
		self.standard_actions({"ok": self.toggle, "yellow": self.change_bouquet, "green": self.lock_top,
			"blue": self.unlock_all})
		self.set_keys(_("k_back"), _("k_lock_top"), _("k_bouquet"), _("k_unlock_all"))

	def layout_finished(self):
		T7ListScreen.layout_finished(self)
		self.fill(0)

	def change_bouquet(self):
		def done(f):
			self.bq = f
			remember_bouquet(f)
			self.fill(0)
		pick_bouquet(self.session, done, self.bq)

	def _row(self, i):
		eng = e2.engine()
		e = self.entries[i]
		if e is None:
			return row(None, _("locks_head"), header=True, rtl=self.rtl)
		if e.kind == "marker":
			return row(i, e.marker_text, header=True, rtl=self.rtl)
		locked = eng.is_locked(self.bq, e)
		num = sum(1 for x in self.entries[:i + 1] if x is not None and x.kind in ("service", "iptv"))
		return channel_row(eng, e, i, self.rtl, _("locked") if locked else u"", C["gold"],
			C["gold"] if locked else C["line"], prefix=u"%d.  " % num)

	def fill(self, index=None):
		eng = e2.engine()
		b = eng.bouquet(self.bq) if self.bq else None
		self.entries = [None] + [e for e in (b.entries if b else []) if e.kind in ("service", "iptv", "marker")]
		self._title_line()
		self["info"].setText(_("locks_hint"))
		self.set_rows([self._row(i) for i in range(len(self.entries))],
			index=self["list"].cur if index is None else index)

	def _title_line(self):
		eng = e2.engine()
		b = eng.bouquet(self.bq) if self.bq else None
		n = len(eng.store.locks_for(self.bq)) if self.bq else 0
		self.set_sub((b.display_name() if b else u"") + u"  ·  %d %s" % (n, _("locked")))

	def toggle(self):
		i = self["list"].getSelectionIndex()
		if i is None or i >= len(self.entries) or self.entries[i] is None or self.entries[i].kind != "service":
			return
		e2.engine().toggle_lock(self.bq, self.entries[i])
		set_row(self["list"], i, self._row(i))
		self._title_line()

	def lock_top(self):
		n = e2.engine().lock_top_watched(self.bq, 10)
		self.fill()
		self.session.open(MessageBox, _("locked_n", n) if n else _("no_watch"), MessageBox.TYPE_INFO, timeout=5)

	def unlock_all(self):
		n = e2.engine().unlock_all(self.bq)
		self.fill()
		self.session.open(MessageBox, _("unlocked_n", n), MessageBox.TYPE_INFO, timeout=4)


# ====================================================================== multi edit
class T7Editor(T7ListScreen):
	"""Mark several channels, then delete them together or move them together (top, bottom, a cursor place, another bouquet)."""
	ICON = ("list", "blue")

	def __init__(self, session):
		T7ListScreen.__init__(self, session, _("ed_title"), u"")
		self.bq = current_bouquet()
		self.pos = []
		self.marked = set()
		self.moving = False
		self.standard_actions({"ok": self.ok, "cancel": self.cancel, "red": self.cancel, "green": self.delete,
			"yellow": self.move, "blue": self.mark_all, "menu": self.change_bouquet})
		self.set_keys(_("k_back"), _("k_delete"), _("k_move"), _("k_markall"))

	def layout_finished(self):
		T7ListScreen.layout_finished(self)
		self.fill(0)

	# -- data
	def fill(self, index=None):
		eng = e2.engine()
		b = eng.bouquet(self.bq) if self.bq else None
		ents = b.entries if b else []
		self.pos = [k for k, e in enumerate(ents) if e.kind in ("service", "iptv", "marker")]
		self.marked = set(m for m in self.marked if m < len(self.pos))
		self._lines()
		self.set_rows([self._row(i) for i in range(len(self.pos))], _("empty"),
			index=self["list"].cur if index is None else index)

	def _lines(self):
		self.set_sub(bouquet_label(self.bq))
		self["info"].setText(_("ed_pick_place") if self.moving else _("ed_hint"))
		n = len(self.marked)
		cnt = u"  (%d)" % n if n else u""
		self["key_green"].setText(u"" if self.moving else _("k_delete") + cnt)
		self["key_yellow"].setText(u"" if self.moving else _("k_move") + cnt)
		self["key_blue"].setText(u"" if self.moving else _("k_markall"))

	def _row(self, i):
		eng = e2.engine()
		b = eng.bouquet(self.bq)
		e = b.entries[self.pos[i]]
		chk = i in self.marked
		if e.kind == "marker":
			return row(i, e.marker_text or u"-", _("ed_marker"), u"", None, C["violet"], chk, self.rtl,
				icon=("list", "violet"))
		num = sum(1 for k in self.pos[:i + 1] if b.entries[k].kind != "marker")
		badge, col = (u"«»", C["orange"]) if (self.moving and chk) else (u"", None)
		return channel_row(eng, e, i, self.rtl, badge, col, C["orange"] if chk else C["line"], chk,
			prefix=u"%d.  " % num)

	def _redraw(self, rows=None):
		for i in (range(len(self.pos)) if rows is None else rows):
			set_row(self["list"], i, self._row(i))
		self._lines()

	def change_bouquet(self):
		if self.moving:
			return

		def done(f):
			self.bq = eng_view(f)
			remember_bouquet(f)
			self.marked = set()
			self.fill(0)
		pick_bouquet(self.session, done, e2.engine().source_of(self.bq) or self.bq)

	# -- marking
	def ok(self):
		i = self["list"].current_data()
		if i is None or i >= len(self.pos):
			return
		if self.moving:
			return self.drop(i)
		self.marked.symmetric_difference_update([i])
		self._redraw([i])

	def mark_all(self):
		if self.moving or not self.pos:
			return
		allm = set(range(len(self.pos)))
		self.marked = set() if self.marked == allm else allm
		self._redraw()

	def cancel(self):
		if self.moving:
			self.moving = False
			self._redraw(sorted(self.marked))
			return
		self.close()

	def _indices(self):
		return [self.pos[i] for i in sorted(self.marked)]

	def _done(self, fn, msg):
		extra = written(self, fn)
		self.marked = set()
		self.moving = False
		self.fill()
		self.session.open(MessageBox, msg + extra, MessageBox.TYPE_INFO, timeout=5)

	# -- delete
	def delete(self):
		if self.moving:
			return
		if not self.marked:
			self.session.open(MessageBox, _("ed_none"), MessageBox.TYPE_INFO, timeout=4)
			return
		idx = self._indices()

		def go(ans):
			if ans:
				fn, n = e2.engine().delete_entries(self.bq, idx)
				self._done(fn, _("ed_done_del", n))
		self.session.openWithCallback(go, MessageBox, _("ed_delete_q", len(idx)), MessageBox.TYPE_YESNO)

	# -- move
	def move(self):
		if self.moving:
			return
		if not self.marked:
			self.session.open(MessageBox, _("ed_none"), MessageBox.TYPE_INFO, timeout=4)
			return
		opts = [(_("ed_top"), "top"), (_("ed_bottom"), "bottom"), (_("ed_here"), "here"),
			(_("ed_other"), "other"), (_("ed_other_copy"), "copy")]
		self.session.openWithCallback(self._where, ChoiceBox, title=_("ed_where", len(self.marked)), list=opts)

	def _where(self, r):
		if not r:
			return
		how = r[1]
		eng = e2.engine()
		idx = self._indices()
		if how in ("top", "bottom"):
			fn, n = eng.move_entries(self.bq, idx, how)
			self._done(fn, _("ed_done_move", n))
		elif how == "here":
			self.moving = True
			self._redraw(sorted(self.marked))
		else:
			src = eng.source_of(self.bq) or self.bq

			def to(dest):
				if not dest or dest in (self.bq, src):
					return
				fn, n = eng.move_to_bouquet(self.bq, idx, dest, keep=(how == "copy"))
				name = eng.bouquet(eng.view_of(dest)).display_name() if eng.bouquet(eng.view_of(dest)) else dest
				self._done(fn, _("ed_to_bouquet", n, name))
			pick_bouquet(self.session, to, None)

	def drop(self, i):
		"""In move mode: put the marked channels at the cursor (before it when moving up, after it when moving down)."""
		at = self.pos[i]
		idx = self._indices()
		if at > max(idx):
			at += 1
		fn, n = e2.engine().move_entries(self.bq, idx, at)
		self.moving = False
		self._done(fn, _("ed_done_move", n))


def eng_view(f):
	return e2.engine().view_of(f) if f else f


# ====================================================================== clean-up
class T7Clean(T7ListScreen):
	ICON = ("sparkle", "teal")
	TABS = ()
	KINDS = ["dead", "dups", "hd", "new", "unstable"]

	def __init__(self, session):
		self.TABS = (_("t_dead"), _("t_dups"), _("t_hd"), _("t_new"), _("t_unstable"))
		T7ListScreen.__init__(self, session, _("clean_title"), u"")
		self.bq = current_bouquet()
		self.data = {}
		self.meta = []
		self.marked = set()
		self.standard_actions({"ok": self.mark, "green": self.do_marked, "yellow": self.clean_all,
			"blue": self.mark_all, "menu": self.change_bouquet}, tabs=True)
		self["numactions"] = ActionMap(["NumberActions"], {"1": self.junk}, -1)
		self.set_keys(_("k_back"), _("k_do_marked"), _("k_clean_all"), _("k_markall"))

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
		self.data = {"dead": eng.junk(), "dups": eng.duplicates(self.bq) if self.bq else [],
			"hd": eng.hd_upgrades(self.bq) if self.bq else [], "new": eng.recent_new(), "unstable": eng.unstable()}
		b = eng.bouquet(self.bq) if self.bq else None
		self.set_sub(u"%s  ·  %s %d  ·  %s %d  ·  HD %d  ·  %s %d" % (b.display_name() if b else u"",
			_("t_dead"), len(self.data["dead"]), _("t_dups"), len(self.data["dups"]), len(self.data["hd"]),
			_("t_new"), len(self.data["new"])))
		self.marked = set()
		self.fill()

	def switch_tab(self, delta):
		self.marked = set()
		T7ListScreen.switch_tab(self, delta)

	def _row(self, i):
		eng = e2.engine()
		tab, d = self.meta[i]
		chk = (i in self.marked) if tab != "unstable" else None
		if tab == "dead":
			sub = {"missing": _("missing"), "test": _("test_ch")}.get(d["why"]) or _("last_ok", fmt_time(d.get("last_ok")))
			return channel_row(eng, _ent(d["ref"]), i, self.rtl, u"", None, C["red"], chk, icon=("x", "red"), sub=sub)
		if tab == "dups":
			sub = u" · ".join(u"%s (%s)" % (n, sat_name(p, lang())) for _r, n, p in d["drop"])
			return channel_row(eng, _ent(d["keep"]), i, self.rtl, u"×%d" % (len(d["drop"]) + 1), C["gold"], C["gold"],
				chk, icon=("copy", "gold"), sub=_("keep", d["name"]) + u"  ·  " + sub)
		if tab == "hd":
			return channel_row(eng, _ent(d["hd_ref"]), i, self.rtl, u"HD", C["teal"], C["teal"], chk, icon=("hd", "teal"),
				sub=_("was", d["sd_name"]) + u"  ·  " + sat_name(d["pos"], lang()))
		if tab == "new":
			return channel_row(eng, _ent(d["ref"]), i, self.rtl, _("new_badge"), C["green"], C["green"], chk,
				icon=("plus", "green"))
		name, cnt = d
		return row(i, name, _("moves_n", cnt), str(cnt), C["orange"], C["orange"], None, self.rtl,
			icon=("trend", "orange"))

	def fill(self, index=0):
		tab = self.KINDS[self.tab]
		self.meta = [(tab, d) for d in self.data.get(tab, [])]
		self["info"].setText(_("t_%s_s" % tab) + (u"   ·   " + _("k_junk") if tab == "dead" else u""))
		self.set_rows([self._row(i) for i in range(len(self.meta))], _("empty"), index=index)
		can = tab != "unstable" and bool(self.meta)
		self["key_green"].setText((_("k_add_to") if tab == "new" else _("k_do_marked")) if can else u"")
		self["key_blue"].setText(_("k_markall") if can else u"")
		self._sync_pills()

	def mark(self):
		i = self["list"].current_data()
		if i is None or i >= len(self.meta) or self.meta[i][0] == "unstable":
			return
		self.marked.symmetric_difference_update([i])
		set_row(self["list"], i, self._row(i))

	def mark_all(self):
		if not self.meta or self.meta[0][0] == "unstable":
			return
		allm = set(range(len(self.meta)))
		self.marked = set() if self.marked == allm else allm
		self.fill(self["list"].cur)

	def _ops(self, items):
		ops = []
		for tab, d in items:
			if tab == "dead":
				ops.append((d["bouquet"], "remove", d["ref"], None))
			elif tab == "dups":
				ops.append((self.bq, "remove", [r for r, _n, _p in d["drop"]], None))
			elif tab == "hd":
				ops.append((self.bq, "replace", d["sd_ref"], d["hd_ref"]))
			elif tab == "new":
				ops.append((self.bq, "add", d["ref"], None))
		return ops

	def do_marked(self):
		idx = sorted(self.marked)
		if not idx:
			i = self["list"].current_data()
			idx = [i] if i is not None and i < len(self.meta) else []
		items = [self.meta[i] for i in idx if self.meta[i][0] != "unstable"]
		if not items:
			return
		if items[0][0] == "new":
			return self.add_to(items)
		ops = self._ops(items)

		def done(ans):
			if ans:
				n = e2.engine().bulk(ops, _("clean_title") + u" · %d" % len(ops))
				extra = written(self, (getattr(e2.engine(), "last_target", None) or [None])[0])
				self.load()
				if extra:
					self.session.open(MessageBox, extra.strip(), MessageBox.TYPE_INFO, timeout=6)
				self.session.open(MessageBox, _("clean_done", n), MessageBox.TYPE_INFO, timeout=4)
		self.session.openWithCallback(done, MessageBox, _("clean_marked_q", len(items)), MessageBox.TYPE_YESNO)

	def add_to(self, items):
		"""New channels: choose the bouquet they go into."""
		eng = e2.engine()
		opts = [(b.display_name(), b.filename) for b in eng.user_bouquets()]
		if not opts:
			return

		def done(r):
			if not r:
				return
			dest = r[1]
			ops = [(dest, "add", d["ref"], None) for _t, d in items]
			n = eng.bulk(ops, _("k_add_to") + u" · %d" % len(ops))
			self.load()
			self.session.open(MessageBox, _("added_to", n, r[0]), MessageBox.TYPE_INFO, timeout=6)
		self.session.openWithCallback(done, ChoiceBox, title=_("add_to_t", len(items)), list=opts)

	def junk(self):
		"""Key 1: delete every stopped and test channel from every bouquet at once."""
		eng = e2.engine()
		items = eng.junk()
		if not items:
			self.session.open(MessageBox, _("junk_none"), MessageBox.TYPE_INFO, timeout=4)
			return
		nt = sum(1 for d in items if d["why"] == "test")

		def go(ans):
			if ans:
				n = eng.purge_junk(_("sm_junk"))
				self.load()
				self.session.open(MessageBox, _("junk_done", n), MessageBox.TYPE_INFO, timeout=5)
		self.session.openWithCallback(go, MessageBox, _("junk_q", len(items) - nt, nt), MessageBox.TYPE_YESNO)

	def clean_all(self):
		dead = [("dead", d) for d in self.data.get("dead", [])]
		dups = [("dups", d) for d in self.data.get("dups", [])]
		ndup = sum(len(d["drop"]) for _t, d in dups)
		if not dead and not dups:
			self.session.open(MessageBox, _("empty"), MessageBox.TYPE_INFO, timeout=3)
			return
		ops = self._ops(dead + dups)

		def done(ans):
			if ans:
				n = e2.engine().bulk(ops, _("k_clean_all"))
				written(self, (getattr(e2.engine(), "last_target", None) or [None])[0])
				self.load()
				self.session.open(MessageBox, _("clean_done", n), MessageBox.TYPE_INFO, timeout=4)
		self.session.openWithCallback(done, MessageBox, _("clean_all_q", len(dead), ndup), MessageBox.TYPE_YESNO)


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
		eng.record_lock(pos, locked, snr if locked else None)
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


def quality(snr, locked=True):
	"""(word key, colour) for a SNR in dB."""
	if not locked:
		return "nolock", "red"
	if snr is None:
		return "unknown", "grey"
	if snr >= 12:
		return "excellent", "green"
	if snr >= 9:
		return "good", "teal"
	if snr >= 6:
		return "weak", "gold"
	return "bad", "red"


def read_frontend(session):
	"""Current tuner values: dict(locked, snr dB, pct 0-100, ber) or None."""
	try:
		svc = session.nav.getCurrentService()
		st = svc.frontendInfo().getFrontendStatus()
	except Exception:
		return None
	if not st:
		return None
	q = st.get("tuner_signal_quality_db")
	snr = None
	if q is not None and q > 0:
		snr = q / 100.0 if q > 100 else float(q)
	pct = st.get("tuner_signal_quality")
	if pct is not None:
		pct = int(pct * 100 / 65535) if pct > 100 else int(pct)
	elif snr is not None:
		pct = max(0, min(100, int(snr * 100 / 16.0)))
	name = u""
	try:
		name = svc.info().getName()
	except Exception:
		pass
	return {"locked": bool(st.get("tuner_locked", 0)), "snr": snr, "pct": pct, "ber": st.get("tuner_bit_error_rate"),
		"name": name}


class T7Signal(T7ListScreen):
	ICON = ("dish", "blue")
	TABS = ()

	def __init__(self, session):
		self.TABS = (_("t_sats"), _("t_tps"), _("t_live"))
		T7ListScreen.__init__(self, session, _("signal_title"), u"")
		self.sats = []
		self.details = []
		self.meter = None
		self.live = []
		self.best = None
		self.live_timer = None
		self.standard_actions({"ok": self.measure_one, "yellow": self.measure_one, "green": self.measure_all,
			"blue": self.blue, "cancel": self.back, "red": self.back}, tabs=True)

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
		measured = sum(1 for d in self.sats if d["avg"] is not None or eng.sat_lock(d["pos"]))
		lost = len(eng.lost_sats())
		head = _("sig_" + worst) if verdicts else _("sig_empty").split(".")[0]
		if lost:
			head = _("q_nolock") + u": %d" % lost + u"  ·  " + head
		self.set_sub(_("sats_count", len(self.sats), measured) + u"  ·  " + head)
		self.fill()

	def _sat_state(self, d):
		"""(snr, locked, word, colour) for one satellite from the history and the last measurement."""
		eng = e2.engine()
		lk = eng.sat_lock(d["pos"])
		snr = d["avg"]
		locked = True
		if lk and lk.get("t", 0) >= (d.get("last") or 0):
			locked = lk.get("ok", True)
			snr = lk.get("snr") if lk.get("snr") is not None else snr
		word, col = quality(snr, locked)
		if d["status"] in ("dish", "lnb", "partial") and locked:
			col = "red"
		return snr, locked, word, col

	def fill(self):
		rows = []
		if self.tab == 0:
			self["info"].setText(_("sig_help_sats"))
			for i, d in enumerate(self.sats):
				snr, locked, word, col = self._sat_state(d)
				advice = _("adv_" + word) if word != "unknown" else _("sat_sub", orbital(d["pos"]), d["channels"], d["tps"])
				if d["status"] in ("dish", "lnb", "partial", "weather") and locked:
					advice = _("sig_" + d["status"])
				sub = _("sat_sub2", advice, d["channels"])
				badge = _("q_" + word) + ((u"  %.1f dB" % snr) if (snr is not None and locked) else u"")
				rows.append(row(i, sat_name(d["pos"], lang()), sub, badge, C[col], C[col], None, self.rtl,
					spark=d["series"] if d["avg"] is not None else None, spark_color=C[col], icon=("dish", col)))
			self.set_rows(rows, _("sig_empty"))
			self.set_keys(_("k_back"), _("k_measure_all"), _("k_measure_one"), _("k_hide_bad"))
			self.stop_live()
		elif self.tab == 1:
			self["info"].setText(_("sig_help_tps"))
			for d in self.details:
				word, _c = quality(d["avg"])
				col = {"ok": "teal", "weather": "blue"}.get(d["status"], "red")
				sub = (_("avg_db", d["avg"]) if d["avg"] is not None else u"--") + u"  ·  " + _("change_db", d["change"]) + \
					u"  ·  " + _("sig_" + d["status"])
				rows.append(row(None, sat_name(d["pos"], lang()) + u"  ·  " + (d["label"] or d["tp"]), sub,
					_("q_" + word), C[col], C[col], None, self.rtl, spark=d["series"], spark_color=C[col], icon=("chart", col)))
			self.set_rows(rows, _("sig_empty"))
			self.set_keys(_("k_back"), _("k_measure_all"), u"", u"")
			self.stop_live()
		else:
			self["info"].setText(_("sig_help_live"))
			self.set_keys(_("k_back"), u"", u"", _("k_reset_best"))
			self.live_rows()
			self.start_live()

	# ---- live dish alignment
	def start_live(self):
		if self.live_timer is None:
			from enigma import eTimer
			from .anim import _connect
			self.live_timer = eTimer()
			_connect(self.live_timer, self.tick)
		self.live_timer.start(1000, False)

	def stop_live(self):
		if self.live_timer is not None:
			self.live_timer.stop()

	def tick(self):
		if self.tab != 2:
			return self.stop_live()
		v = read_frontend(self.session)
		if v is not None:
			self.live.append(v)
			self.live = self.live[-40:]
			if v["locked"] and v["snr"] is not None and (self.best is None or v["snr"] > self.best):
				self.best = v["snr"]
		self.live_rows()

	def live_rows(self):
		v = self.live[-1] if self.live else read_frontend(self.session)
		rows = []
		if v is None:
			self.set_rows([], _("sig_empty"))
			return
		word, col = quality(v["snr"], v["locked"])
		series = [x["snr"] or 0 for x in self.live] if len(self.live) > 1 else None
		rows.append(row(None, _("live_now", v["name"] or u"-"), header=True, rtl=self.rtl))
		rows.append(row(0, _("live_q"), _("adv_" + word) if word != "unknown" else u"", (u"%d%%" % v["pct"]) if v["pct"]
			is not None else u"--", C[col], C[col], None, self.rtl, spark=series, spark_color=C[col], icon=("dish", col)))
		rows.append(row(1, _("live_snr"), _("q_" + word) + u"  ·  " + (_("live_locked") if v["locked"] else _("live_nolock")),
			(u"%.1f dB" % v["snr"]) if v["snr"] is not None else u"--", C[col], C[col], None, self.rtl,
			icon=("chart", col)))
		trend, tcol = "same", "teal"
		if len(self.live) >= 3 and self.live[-1]["snr"] is not None and self.live[-3]["snr"] is not None:
			dlt = self.live[-1]["snr"] - self.live[-3]["snr"]
			if dlt > 0.15:
				trend, tcol = "up", "green"
			elif dlt < -0.15:
				trend, tcol = "down", "red"
		dtxt = u"="
		if trend != "same":
			dtxt = u"%+.1f dB" % dlt
		rows.append(row(2, _("live_trend_" + trend), u"", dtxt, C[tcol], C[tcol],
			None, self.rtl, icon=("up", "green") if trend == "up" else (("down", "gold") if trend == "down" else ("trend", "gold"))))
		rows.append(row(3, _("live_best"), u"", (u"%.1f dB" % self.best) if self.best is not None else u"--", C["gold"],
			C["gold"], None, self.rtl, icon=("star", "gold")))
		ber = v.get("ber")
		rows.append(row(4, _("live_ber"), _("live_ber_ok") if not ber else u"", u"%s" % (ber if ber is not None else u"--"),
			C["teal"] if not ber else C["red"], C["line"], None, self.rtl, icon=("warn", "gold") if ber else ("check", "green")))
		self.set_rows(rows, index=self["list"].cur or 1)

	def blue(self):
		if self.tab == 2:
			self.best = None
			self.live = []
			self.live_rows()
		elif self.tab == 0:
			self.hide_bad()

	def hide_bad(self):
		eng = e2.engine()
		lost = eng.lost_sats()
		bq = current_bouquet()
		if not lost or not bq:
			self.session.open(MessageBox, _("hide_bad_none"), MessageBox.TYPE_INFO, timeout=6)
			return

		def go(ans):
			if ans:
				n = eng.sink_sats(bq, lost, _("k_hide_bad"))
				extra = written(None, eng.view_of(bq)) if n else u""
				self.session.open(MessageBox, _("hide_bad_done", n) + extra, MessageBox.TYPE_INFO, timeout=6)
		names = u"، ".join(sat_name(p, lang()) for p in lost[:4])
		self.session.openWithCallback(go, MessageBox, _("hide_bad_q", len(lost), names), MessageBox.TYPE_YESNO)

	# ---- measuring
	def measure_all(self):
		if self.tab == 2:
			return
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
		self.stop_live()
		self.close()


# ====================================================================== smart
class T7Smart(T7ListScreen):
	ICON = ("bulb", "pink")

	def __init__(self, session):
		T7ListScreen.__init__(self, session, _("smart_title"), u"")
		self.events = []
		self.actions_meta = {}
		self.standard_actions({"ok": self.ok, "green": self.rebuild, "yellow": self.season})
		self.set_keys(_("k_back"), _("now_for_you"), _("s_season")[:14], u"")

	def layout_finished(self):
		T7ListScreen.layout_finished(self)
		self.later(self.load, 80)

	def load(self):
		eng = e2.engine()
		try:
			self.events = eng.events_from_rows(e2.epg_rows(eng))
		except Exception:
			self.events = []
		quick = [("builder", _("bd_entry"), _("bd_entry_s"), ("sort", "teal")),
			("editor", _("ed_entry"), _("ed_entry_s"), ("list", "blue")),
			("junk", _("sm_junk"), _("sm_junk_s"), ("x", "red")),
			("watch", _("sm_sort_watch"), _("q_watch_s"), ("trend", "gold")),
			("lock10", _("sm_lock10"), _("locks_hint"), ("lock", "gold")),
			("now", _("sm_now"), _("c_smart_s"), ("tv", "violet")),
			("season", _("sm_season"), eng.season_status(), ("calendar", "pink"))]
		rows = [row(None, _("sm_quick"), header=True, rtl=self.rtl)]
		self.actions_meta = {}
		for key, title, sub, ic in quick:
			self.actions_meta[len(rows)] = key
			rows.append(row(len(rows), title, sub, u"", None, C[ic[1]], None, self.rtl, icon=ic))
		rows += [row(None, _("s_season"), header=True, rtl=self.rtl),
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
		self.set_rows(rows, index=self["list"].cur or 1)

	def ok(self):
		key = self.actions_meta.get(self["list"].getSelectionIndex())
		bq = current_bouquet()
		if not key or not bq:
			return
		eng = e2.engine()
		if key == "builder":
			self.session.open(T7Builder, bq)
		elif key == "junk":
			items = eng.junk()
			if not items:
				self.session.open(MessageBox, _("junk_none"), MessageBox.TYPE_INFO, timeout=4)
				return
			nt = sum(1 for d in items if d["why"] == "test")

			def go(ans):
				if ans:
					self.session.open(MessageBox, _("junk_done", eng.purge_junk(_("sm_junk"))), MessageBox.TYPE_INFO, timeout=5)
			self.session.openWithCallback(go, MessageBox, _("junk_q", len(items) - nt, nt), MessageBox.TYPE_YESNO)
		elif key == "editor":
			self.session.open(T7Editor)
		elif key == "watch":
			r = eng.sort_by_watching(bq)
			show_result(self.session, r, written(None, r and r.get("target")))
		elif key == "lock10":
			n = eng.lock_top_watched(bq, 10)
			self.session.open(MessageBox, _("locked_n", n) if n else _("no_watch"), MessageBox.TYPE_INFO, timeout=5)
		elif key == "now":
			self.rebuild()
		elif key == "season":
			self.season()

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
			getConfigListEntry(_("s_output"), c.output),
			getConfigListEntry(_("s_output_name"), c.output_name),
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
		self.set_sub(u"v" + e2.plugin_version() + u"  ·  " + comm)

	def ok(self):
		cur = self["config"].getCurrent()
		if cur and cur[1] in (e2.CFG.community_url, e2.CFG.report_url, e2.CFG.peer, e2.CFG.peer_pin, e2.CFG.output_name):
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
