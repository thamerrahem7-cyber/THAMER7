# -*- coding: utf-8 -*-
"""THAMER 7 services (1.9): backup/restore, today's matches, kids mode, family profiles, sharing,
channel logos, phone panel QR, weekly report and the receiver check."""
import os
import time

from Components.ActionMap import ActionMap
from Components.Label import Label
from Components.Pixmap import Pixmap
from Screens.MessageBox import MessageBox
from Screens.ChoiceBox import ChoiceBox

from .base import T7ListScreen, T7Screen, row
from .theme import C, s
from .screens import (fmt_time, current_bouquet, written, show_result, _ent, channel_row, set_row, T7Builder,
	T7History, T7Locks, CAT_ICONS)
from .. import e2
from ..core.i18n import _, lang
from ..core.lamedb import sat_name
from ..core.classifier import category_label, CATEGORY_CODES


def keyboard(session, cb, title, text=u""):
	from Screens.VirtualKeyBoard import VirtualKeyBoard
	session.openWithCallback(cb, VirtualKeyBoard, title=title, text=text)


# ====================================================================== hub
class T7Services(T7ListScreen):
	ICON = ("star", "green")

	def __init__(self, session):
		T7ListScreen.__init__(self, session, _("sv_title"), _("sv_sub"))
		self.meta = []
		self.standard_actions({"ok": self.ok, "green": self.ok})
		self.set_keys(_("k_back"), _("k_apply"), u"", u"")

	def layout_finished(self):
		T7ListScreen.layout_finished(self)
		self.fill()

	def fill(self):
		eng = e2.engine()
		rows = []
		self.meta = []

		def head(t):
			self.meta.append(None)
			rows.append(row(None, t, header=True, rtl=self.rtl))

		def add(key, title, sub, badge, col, icon):
			self.meta.append(key)
			rows.append(row(len(rows), title, sub, badge, C[col] if badge else None, C[col], None, self.rtl, icon=icon))
		from ..core import extras
		k = extras.kids_cfg(eng.store)
		last = eng.store["last"].get("vault")
		head(_("sv_daily"))
		add("matches", _("mt_title"), _("mt_entry_s"), u"", "red", ("ball", "red"))
		add("phone", _("ph_title"), _("ph_entry_s"), u":%d" % e2.CFG.port.value if e2.CFG.web.value else _("off"),
			"violet", ("phone", "violet"))
		add("report", _("rp_title"), _("rp_entry_s"), u"", "gold", ("report", "gold"))
		head(_("sv_family"))
		add("kids", _("kd_title"), _("kd_entry_s"), _("on") if k["on"] else _("off"), "pink" if k["on"] else "grey",
			("child", "pink"))
		pf = eng.profiles
		act = [p["name"] for p in pf.items() if p["active"]]
		add("profiles", _("pf_title"), _("pf_entry_s"), act[0] if act else u"", "violet", ("users", "violet"))
		add("share", _("sh_title"), _("sh_entry_s"), u"", "teal", ("share", "teal"))
		head(_("sv_tools"))
		up = e2.update_known()
		add("update", _("up_title"), _("up_entry_s"), _("up_badge", up["version"]) if up.get("available") else
			u"v" + e2.plugin_version(), "orange" if up.get("available") else "grey", ("save", "green"))
		add("vault", _("vt_title"), _("vt_entry_s"), fmt_time(last) if last else u"", "green", ("shield", "green"))
		add("picons", _("pc_title"), _("pc_entry_s"), u"", "blue", ("image", "blue"))
		add("check", _("ck_title"), _("ck_entry_s"), u"", "green", ("check", "green"))
		add("history", _("sv_history"), _("sv_history_s"), u"", "green", ("clock", "green"))
		add("locks", _("sv_locks"), _("sv_locks_s"), u"", "gold", ("lock", "gold"))
		self.set_rows(rows, index=self["list"].cur or 1)

	def ok(self):
		i = self["list"].getSelectionIndex()
		if i is None or i >= len(self.meta) or not self.meta[i]:
			return
		cls = {"update": T7Update, "matches": T7Matches, "phone": T7Phone, "report": T7Report, "kids": T7Kids, "profiles": T7Profiles,
			"share": T7Share, "vault": T7Vault, "picons": T7Picons, "check": T7Check, "history": T7History,
			"locks": T7Locks}[self.meta[i]]
		self.session.openWithCallback(lambda *a: self.fill(), cls)


# ====================================================================== backup / restore
class T7Vault(T7ListScreen):
	ICON = ("shield", "green")

	def __init__(self, session):
		T7ListScreen.__init__(self, session, _("vt_title"), u"")
		self.meta = []
		self.standard_actions({"ok": self.ok, "green": self.backup, "yellow": self.toggle_auto})
		self.set_keys(_("k_back"), _("vt_now"), _("vt_auto"), u"")

	def layout_finished(self):
		T7ListScreen.layout_finished(self)
		self["info"].setText(_("vt_hint"))
		self.later(self.fill, 60)

	def fill(self):
		from ..core import vault
		rows, self.meta = [], []
		media = vault.media_dirs()
		self.set_sub(u"  ·  ".join(os.path.basename(m) for m in media) if media else _("vt_nomedia"))
		self.meta.append(("now",))
		rows.append(row(0, _("vt_now"), _("vt_now_s"), u"", None, C["green"], None, self.rtl, icon=("save", "green")))
		on = e2.CFG.auto_backup.value
		self.meta.append(("auto",))
		rows.append(row(1, _("vt_auto"), _("vt_auto_s"), _("on") if on else _("off"), C["green"] if on else C["grey"],
			C["green"] if on else C["line"], None, self.rtl, icon=("clock", "green")))
		self.meta.append(None)
		rows.append(row(None, _("vt_list"), header=True, rtl=self.rtl))
		found = vault.find_all()
		for b in found:
			self.meta.append(("restore", b))
			size = u"%.1f MB" % (b["size"] / 1048576.0)
			sub = _("vt_item", b.get("bouquets", 0), b.get("media", u""), size)
			if b.get("has_tuner"):
				sub += u"  ·  " + _("vt_tuner")
			rows.append(row(len(rows), fmt_time(b.get("t")), sub, _("vt_restore"), C["teal"], C["teal"], None, self.rtl,
				icon=("shield", "green")))
		if not found:
			self.meta.append(None)
			rows.append(row(None, _("vt_none"), u"", u"", None, C["line"], None, self.rtl, icon=("warn", "grey")))
		self.set_rows(rows, index=self["list"].cur or 0)

	def ok(self):
		i = self["list"].getSelectionIndex()
		m = self.meta[i] if i is not None and i < len(self.meta) else None
		if not m:
			return
		if m[0] == "now":
			self.backup()
		elif m[0] == "auto":
			self.toggle_auto()
		else:
			self.restore(m[1])

	def toggle_auto(self):
		e2.CFG.auto_backup.value = not e2.CFG.auto_backup.value
		e2.CFG.auto_backup.save()
		self.fill()

	def backup(self):
		self.busy()

		def run():
			try:
				p = e2.engine().vault_backup(_("vt_now"))
				msg = _("vt_done", p) if p else _("vt_nomedia")
			except Exception as ex:
				msg = _("error", ex)
			self.busy(False)
			self.session.open(MessageBox, msg, MessageBox.TYPE_INFO, timeout=8)
			self.fill()
		self.later(run)

	def restore(self, b):
		desc = u"%s  ·  %s" % (fmt_time(b.get("t")), b.get("media", u""))

		def go(ans):
			if not ans:
				return
			try:
				written, settings = e2.engine().vault_restore(b["path"])
			except Exception as ex:
				self.session.open(MessageBox, _("error", ex), MessageBox.TYPE_ERROR)
				return
			if settings:
				self.session.openWithCallback(lambda yes: yes and e2.hard_restart(settings), MessageBox,
					_("vt_restored", len(written)) + u"\n\n" + _("vt_restart_q"), MessageBox.TYPE_YESNO)
			else:
				self.session.open(MessageBox, _("vt_restored", len(written)), MessageBox.TYPE_INFO, timeout=6)
			self.fill()
		self.session.openWithCallback(go, MessageBox, _("vt_restore_q", desc), MessageBox.TYPE_YESNO)


def offer_restore(session):
	"""After a fresh flash: a backup exists but this receiver has never been set up -> offer to restore once."""
	eng = e2.engine()
	last = eng.store["last"]
	if last.get("vault_asked"):
		return
	last["vault_asked"] = time.time()
	eng.store.save(force=True)
	try:
		from ..core import vault
		found = vault.find_all()
	except Exception:
		return
	if not found:
		return
	b = found[0]
	if b.get("t", 0) <= last.get("vault", 0):
		return

	def go(ans):
		if ans:
			session.open(T7Vault)
	session.openWithCallback(go, MessageBox, _("vt_found_q", b.get("media", u""), fmt_time(b.get("t"))),
		MessageBox.TYPE_YESNO)


# ====================================================================== matches
class T7Matches(T7ListScreen):
	ICON = ("ball", "red")

	def __init__(self, session):
		T7ListScreen.__init__(self, session, _("mt_title"), _("mt_loading"))
		self.matches = []
		self.shown = []
		self.only_free = False
		self.standard_actions({"ok": self.watch, "green": self.remind, "yellow": self.record, "blue": self.toggle_free})
		self.set_keys(_("k_back"), _("mt_reminder"), _("mt_record"), _("mt_only_free"))

	def layout_finished(self):
		T7ListScreen.layout_finished(self)
		self["info"].setText(_("mt_hint"))
		self.later(self.load, 80)

	def load(self):
		from ..core.matches import build
		eng = e2.engine()
		try:
			self.matches = build(e2.match_rows(eng))
		except Exception as ex:
			print("[THAMER7] matches: %s" % ex)
			self.matches = []
		self.fill()

	def fill(self):
		eng = e2.engine()
		ms = [m for m in self.matches if m["free"]] if self.only_free else list(self.matches)
		self.shown = ms
		live = sum(1 for m in self.matches if m["live"])
		free = sum(1 for m in self.matches if m["free"])
		self.set_sub(_("mt_count", len(self.matches), live, free))
		rows = []
		for i, m in enumerate(ms):
			ch = [c for c in m["channels"] if c["fta"]] if self.only_free else m["channels"]
			first = ch[0]
			when = time.strftime("%H:%M", time.localtime(m["begin"]))
			sub = when + u"  ·  " + first["channel"] + u"  ·  " + (_("mt_free") if first["fta"] else _("mt_enc"))
			if len(ch) > 1:
				sub += u"  ·  " + _("mt_also", u"، ".join(c["channel"] for c in ch[1:3]))
			badge = _("mt_live") if m["live"] else when
			col = C["red"] if m["live"] else (C["green"] if m["free"] else C["gold"])
			rows.append(self._row(eng, i, m, first, sub, badge, col))
		self["key_blue"].setText(_("mt_all") if self.only_free else _("mt_only_free"))
		self.set_rows(rows, _("mt_none"))

	def _row(self, eng, i, m, first, sub, badge, col):
		e = _ent(first["ref"])
		pic = eng.picon_for(e, first["channel"])
		return row(i, m["title"], sub, badge, col, col, None, self.rtl, picon=pic,
			icon=("ball", "green" if first["fta"] else "gold"))

	def _cur(self):
		i = self["list"].current_data()
		return self.shown[i] if i is not None and i < len(self.shown) else None

	def _ref(self, m):
		ch = [c for c in m["channels"] if c["fta"]] if self.only_free else m["channels"]
		return ch[0]["ref"], ch[0]["channel"]

	def watch(self):
		m = self._cur()
		if m:
			e2.zap(self._ref(m)[0])

	def _timer(self, justplay):
		m = self._cur()
		if not m:
			return
		ref, ch = self._ref(m)
		err = e2.add_timer(ref, m["begin"], m["begin"] + m["dur"], m["title"], justplay)
		when = time.strftime("%H:%M", time.localtime(m["begin"]))
		if err:
			self.session.open(MessageBox, _("mt_timer_bad", err), MessageBox.TYPE_ERROR, timeout=8)
		else:
			self.session.open(MessageBox, _("mt_timer_ok", _("mt_reminder") if justplay else _("mt_record"),
				m["title"], when + u"  ·  " + ch), MessageBox.TYPE_INFO, timeout=6)

	def remind(self):
		self._timer(True)

	def record(self):
		self._timer(False)

	def toggle_free(self):
		self.only_free = not self.only_free
		self.fill()


# ====================================================================== kids mode
LIMITS = [0, 30, 60, 90, 120, 180, 240]


class T7Kids(T7ListScreen):
	ICON = ("child", "pink")

	def __init__(self, session):
		T7ListScreen.__init__(self, session, _("kd_title"), u"")
		from ..core import extras
		k = extras.kids_cfg(e2.engine().store)
		self.on = k["on"]
		self.pin = k["pin"]
		self.limit = k["limit"]
		self.blocked = list(k["blocked"])
		self.meta = []
		self.unlocked = not k["on"] or not k["pin"]
		self.standard_actions({"ok": self.ok, "green": self.save})
		self.set_keys(_("k_back"), _("k_save_apply"), u"", u"")

	def layout_finished(self):
		T7ListScreen.layout_finished(self)
		self["info"].setText(_("kd_hint"))
		if not self.unlocked:
			self.later(self.ask_pin, 50)
		self.fill(0)

	def ask_pin(self, then=None):
		def got(t):
			if t is not None and t.strip() == self.pin:
				self.unlocked = True
				if then:
					then()
			elif t is not None:
				self.session.open(MessageBox, _("kd_wrong"), MessageBox.TYPE_ERROR, timeout=4)
				self.close()
			else:
				self.close()
		keyboard(self.session, got, _("kd_ask_pin"))

	def fill(self, index=None):
		from ..core import extras
		used = extras.kids_used_today(e2.engine().store) // 60
		lim = _("kd_min", self.limit) if self.limit else _("kd_unlimited")
		self.set_sub(_("kd_used", used, lim))
		rows, self.meta = [], []

		def add(key, title, sub, badge, col, icon, check=None):
			self.meta.append(key)
			rows.append(row(len(rows), title, sub, badge, C[col], C[col] if badge else C["line"], check, self.rtl, icon=icon))
		add("on", _("kd_state"), _("kd_entry_s"), _("on") if self.on else _("off"), "pink" if self.on else "grey",
			("child", "pink"))
		add("pin", _("kd_pin"), u"", u"****" if self.pin else u"--", "violet", ("lock", "gold"))
		add("limit", _("kd_limit"), u"", lim, "teal", ("clock", "teal"))
		self.meta.append(None)
		rows.append(row(None, _("kd_blocked"), header=True, rtl=self.rtl))
		for code in CATEGORY_CODES:
			if code == "kids":
				continue
			add(("cat", code), category_label(code, lang()), u"", u"", "line", CAT_ICONS.get(code, ("tv", "violet")),
				check=code in self.blocked)
		self.set_rows(rows, index=self["list"].cur if index is None else index)

	def ok(self):
		if not self.unlocked:
			return self.ask_pin()
		i = self["list"].getSelectionIndex()
		m = self.meta[i] if i is not None and i < len(self.meta) else None
		if not m:
			return
		if m == "on":
			self.on = not self.on
		elif m == "pin":
			def got(t):
				t = (t or u"").strip()
				if t.isdigit() and len(t) == 4:
					self.pin = t
					self.fill()
			keyboard(self.session, got, _("kd_pin"), self.pin)
			return
		elif m == "limit":
			self.limit = LIMITS[(LIMITS.index(self.limit) + 1) % len(LIMITS)] if self.limit in LIMITS else 120
		elif m[0] == "cat":
			self.blocked.remove(m[1]) if m[1] in self.blocked else self.blocked.append(m[1])
		self.fill()

	def save(self):
		if not self.unlocked:
			return self.ask_pin(self.save)
		if self.on and not (self.pin.isdigit() and len(self.pin) == 4):
			self.session.open(MessageBox, _("kd_need_pin"), MessageBox.TYPE_INFO, timeout=5)
			return
		from ..core import extras
		eng = e2.engine()
		k = extras.kids_cfg(eng.store)
		k.update(on=self.on, pin=self.pin, limit=self.limit, blocked=list(self.blocked))
		n, locked = eng.kids_apply()
		e2.set_parental(self.on, self.pin)
		msg = _("kd_on_done", n, locked) if self.on else _("kd_off_done")
		self.session.open(MessageBox, msg, MessageBox.TYPE_INFO, timeout=8)
		self.fill()


# ====================================================================== family profiles
class T7Profiles(T7ListScreen):
	ICON = ("users", "violet")

	def __init__(self, session):
		T7ListScreen.__init__(self, session, _("pf_title"), _("pf_entry_s"))
		self.items_ = []
		self.standard_actions({"ok": self.switch, "green": self.new, "yellow": self.rename, "blue": self.delete})
		self.set_keys(_("k_back"), _("k_new"), _("k_rename"), _("k_delete1"))

	def layout_finished(self):
		T7ListScreen.layout_finished(self)
		self["info"].setText(_("pf_hint"))
		self.fill()

	def fill(self):
		self.items_ = e2.engine().profiles.items()
		rows = []
		for i, p in enumerate(self.items_):
			rows.append(row(i, p["name"], _("pf_saved", fmt_time(p["t"])), _("pf_active") if p["active"] else u"",
				C["green"], C["green"] if p["active"] else C["violet"], None, self.rtl, icon=("users", "violet")))
		self.set_rows(rows, _("pf_none"))

	def _cur(self):
		i = self["list"].current_data()
		return self.items_[i] if i is not None and i < len(self.items_) else None

	def switch(self):
		p = self._cur()
		if not p or p["active"]:
			return
		try:
			e2.engine().profile_switch(p["id"])
			self.session.open(MessageBox, _("pf_switched", p["name"]), MessageBox.TYPE_INFO, timeout=4)
		except Exception as ex:
			self.session.open(MessageBox, _("error", ex), MessageBox.TYPE_ERROR)
		self.fill()

	def new(self):
		def got(t):
			t = (t or u"").strip()
			if t:
				e2.engine().profiles.create(t)
				e2.engine().store.save(force=True)
				self.fill()
		keyboard(self.session, got, _("pf_name"))

	def rename(self):
		p = self._cur()
		if not p:
			return

		def got(t):
			t = (t or u"").strip()
			if t:
				e2.engine().profiles.rename(p["id"], t)
				self.fill()
		keyboard(self.session, got, _("pf_name"), p["name"])

	def delete(self):
		p = self._cur()
		if not p or p["active"]:
			return
		self.session.openWithCallback(lambda a: a and (e2.engine().profiles.delete(p["id"]), self.fill()), MessageBox,
			_("pf_delete_q", p["name"]), MessageBox.TYPE_YESNO)


# ====================================================================== QR screens
QR_BODY = u"""
	<widget name="qr" pixmap="%(qr)s" position="%(qx)d,232" size="560,560" alphatest="off" scale="1" zPosition="2" />
	<widget name="big" position="%(tx)d,232" size="1090,110" font="Display;66" foregroundColor="{teal}" backgroundColor="{bg}" transparent="1" halign="%(al)s" valign="center" zPosition="3" />
	<widget name="l1" position="%(tx)d,360" size="1090,60" font="Bold;34" foregroundColor="{text}" backgroundColor="{bg}" transparent="1" halign="%(al)s" valign="center" zPosition="3" />
	<widget name="l2" position="%(tx)d,430" size="1090,60" font="Regular;29" foregroundColor="{muted}" backgroundColor="{bg}" transparent="1" halign="%(al)s" valign="center" zPosition="3" />
	<widget name="l3" position="%(tx)d,500" size="1090,140" font="Regular;29" foregroundColor="{text}" backgroundColor="{bg}" transparent="1" halign="%(al)s" valign="top" zPosition="3" />
	<widget name="l4" position="%(tx)d,660" size="1090,150" font="Regular;27" foregroundColor="{muted}" backgroundColor="{bg}" transparent="1" halign="%(al)s" valign="top" zPosition="3" />
	<widget name="info" position="80,925" size="1760,44" font="Regular;25" foregroundColor="{muted}" backgroundColor="{bg}" transparent="1" halign="%(al)s" valign="center" zPosition="3" />
"""


class T7QRScreen(T7Screen):
	QR_FILE = "/tmp/thamer7_qr.png"

	def __init__(self, session, title, sub, qr_text):
		import zlib
		# one file per content: enigma2 caches skin pixmaps by path
		self.qr_path = "/tmp/thamer7_qr_%08x.png" % (zlib.crc32((qr_text or u"").encode("utf-8")) & 0xFFFFFFFF)
		try:
			e2.qr_png(qr_text or u"THAMER 7", self.qr_path, s(560))
		except Exception as ex:
			print("[THAMER7] qr: %s" % ex)
		T7Screen.__init__(self, session, title, sub)
		self["qr"] = Pixmap()
		for n in ("big", "l1", "l2", "l3", "l4", "info"):
			self[n] = Label(u"")
		self.intro_widgets = ["qr", "big", "l1", "l2", "l3", "l4"]

	def body(self):
		rtl = getattr(self, "rtl", True)
		px = 80 if rtl else 1240
		return QR_BODY % {"px": px, "qx": px + 20, "tx": 750 if rtl else 80, "al": "right" if rtl else "left",
			"qr": self.qr_path}


class T7Phone(T7QRScreen):
	ICON = ("phone", "violet")

	def __init__(self, session):
		eng = e2.engine()
		url = e2.panel_url()
		self.url = url
		T7QRScreen.__init__(self, session, _("ph_title"), _("ph_entry_s"), url + "#pin=" + eng.store["pin"])
		self["actions"] = ActionMap(["OkCancelActions", "ColorActions"], {"cancel": self.close, "red": self.close,
			"ok": self.close}, -1)
		self.set_keys(_("k_back"), u"", u"", u"")

	def layout_finished(self):
		eng = e2.engine()
		if not e2.CFG.web.value:
			self["big"].setText(_("ph_off"))
			return
		self["big"].setText(_("ph_scan"))
		self["l1"].setText(_("ph_same_net"))
		self["l2"].setText(_("ph_addr", self.url, eng.store["pin"]))
		self["l3"].setText(_("ph_can"))


class T7Share(T7QRScreen):
	ICON = ("share", "teal")

	def __init__(self, session):
		from ..core import extras
		mo = e2.engine().store.data.get("my_order") or {}
		self.code = extras.order_code([tuple(p) for p in mo.get("picks", [])], mo.get("headers")) if mo.get("picks") else u""
		T7QRScreen.__init__(self, session, _("sh_title"), _("sh_entry_s"), self.code or u"THAMER 7")
		self["actions"] = ActionMap(["OkCancelActions", "ColorActions"], {"cancel": self.close, "red": self.close,
			"green": self.enter, "ok": self.enter, "yellow": self.mine}, -1)
		self.set_keys(_("k_back"), _("sh_enter"), _("bd_title"), u"")

	def layout_finished(self):
		mo = e2.engine().store.data.get("my_order") or {}
		if self.code:
			self["big"].setText(self.code)
			self["l1"].setText(_("sh_code"))
			self["l2"].setText(_("sh_scan"))
			self["l3"].setText(u"  ·  ".join(u"%d %s" % (i + 1, T7Builder._label(tuple(p)))
				for i, p in enumerate(mo["picks"][:8])))
		else:
			self["big"].setText(u"--")
			self["l1"].setText(_("sh_none"))
		self["l4"].setText(_("sh_enter_s") + u"\n" + _("sh_full_s"))

	def mine(self):
		self.session.open(T7Builder)

	def enter(self):
		from ..core import extras

		def got(t):
			if not t:
				return
			try:
				picks, headers = extras.parse_order_code(t)
			except ValueError:
				self.session.open(MessageBox, _("sh_bad"), MessageBox.TYPE_ERROR, timeout=5)
				return
			desc = u"  ·  ".join(u"%d %s" % (i + 1, T7Builder._label(p)) for i, p in enumerate(picks[:8]))

			def apply(ans):
				if not ans:
					return
				eng = e2.engine()
				bq = current_bouquet()
				eng.store.data["my_order"] = {"picks": [list(p) for p in picks], "headers": headers}
				r = eng.custom_order(bq, picks, headers, label=_("sh_title"))
				show_result(self.session, r, written(None, r and r.get("target")))
			self.session.openWithCallback(apply, MessageBox, _("sh_got", desc), MessageBox.TYPE_YESNO)
		keyboard(self.session, got, _("sh_enter"), u"T7-")


# ====================================================================== picons
class T7Picons(T7ListScreen):
	ICON = ("image", "blue")

	def __init__(self, session):
		T7ListScreen.__init__(self, session, _("pc_title"), u"")
		self.missing = []
		self.running = False
		self.standard_actions({"ok": self.go, "green": self.go, "yellow": self.set_url})
		self.set_keys(_("k_back"), _("pc_go"), _("pc_url"), u"")

	def layout_finished(self):
		T7ListScreen.layout_finished(self)
		self["info"].setText(_("pc_hint"))
		self.later(self.fill, 60)

	def fill(self):
		eng = e2.engine()
		eng.picons_reset()
		self.missing = eng.picons_missing()
		total = sum(1 for b in eng.active_bouquets() for e in b.entries if e.kind == "service")
		self.set_sub(_("pc_missing", len(self.missing), total) if self.missing else _("pc_all_ok"))
		url = e2.CFG.picon_url.value.strip()
		rows = [row(0, _("pc_url"), url or _("pc_url_s"), u"", None, C["blue"], None, self.rtl, icon=("image", "blue")),
			row(None, _("pc_dest", e2.picon_dest()), header=True, rtl=self.rtl)]
		for i, (ref, name) in enumerate(self.missing[:80]):
			rows.append(channel_row(eng, _ent(ref), i + 2, self.rtl, u"", None, C["line"]))
		self.set_rows(rows, index=self["list"].cur or 0)

	def set_url(self):
		def got(t):
			if t is not None:
				e2.CFG.picon_url.value = t.strip()
				e2.CFG.picon_url.save()
				self.fill()
		keyboard(self.session, got, _("pc_url") + u"  ({ref} / {snp})", e2.CFG.picon_url.value or u"http://")

	def go(self):
		if self.running:
			return
		url = e2.CFG.picon_url.value.strip()
		if not self.missing:
			self.session.open(MessageBox, _("pc_all_ok"), MessageBox.TYPE_INFO, timeout=4)
			return
		if not url or ("{ref}" not in url and "{snp}" not in url):
			self.session.open(MessageBox, _("pc_no_url") + u"\n" + _("pc_url_s"), MessageBox.TYPE_INFO)
			return
		from ..core import extras
		items = list(self.missing)
		dest = e2.picon_dest()
		self.running = True
		state = {"i": 0, "n": len(items), "name": u""}

		def progress(i, n, name):
			state.update(i=i, n=n, name=name)

		def done(res):
			self.running = False
			self.session.open(MessageBox, _("pc_done", res[0], res[1]), MessageBox.TYPE_INFO, timeout=8)
			self.fill()

		def fail(f):
			self.running = False
			self.session.open(MessageBox, _("error", f.value), MessageBox.TYPE_ERROR)

		def tick():
			if self.running:
				self.set_sub(_("pc_progress", state["i"], state["n"], state["name"]))
		self.every(tick, 700)
		try:
			from twisted.internet import threads
			threads.deferToThread(extras.download_picons, items, url, dest, progress).addCallbacks(done, fail)
		except Exception:
			done(extras.download_picons(items, url, dest, progress))


# ====================================================================== weekly report
class T7Report(T7ListScreen):
	ICON = ("report", "gold")

	def __init__(self, session):
		T7ListScreen.__init__(self, session, _("rp_title"), u"")
		self.standard_actions({})
		self.set_keys(_("k_back"), u"", u"", u"")

	def layout_finished(self):
		T7ListScreen.layout_finished(self)
		self.later(self.fill, 60)

	def fill(self):
		eng = e2.engine()
		r = eng.weekly_report()
		eng.store["last"]["report_seen"] = time.time()
		t0 = time.strftime("%d.%m", time.localtime(time.time() - 6 * 86400))
		self.set_sub(u"%s - %s" % (t0, time.strftime("%d.%m")))
		rows = []

		def add(title, sub, badge, col, icon, spark=None):
			rows.append(row(len(rows), title, sub, badge, C[col], C[col], None, self.rtl, icon=icon, spark=spark,
				spark_color=C[col] if spark else None))
		add(_("wr_hours"), _("wr_per_day"), _("wr_hours_v", r["hours"]), "violet", ("tv", "violet"),
			spark=r["per_day"] if any(r["per_day"]) else None)
		add(_("wr_fixed"), u"", str(r["fixed"]), "green" if r["fixed"] else "teal", ("wrench", "violet"))
		add(_("wr_new"), u"، ".join(r["new_names"][:4]), str(r["new"]), "teal", ("plus", "teal"))
		hc = "green" if r["health"] >= 85 else ("gold" if r["health"] >= 60 else "red")
		add(_("wr_health"), _("wr_dead") + u": %d" % r["dead"], u"%d%%" % r["health"], hc, ("check", "green"))
		add(_("wr_changes"), u"", str(r["changes"]), "blue", ("clock", "green"))
		bad = []
		for p in [p for p, st in r["signal"] if st in ("dish", "lnb", "partial")] + r["lost"]:
			if p not in bad:
				bad.append(p)
		sig = u"، ".join(sat_name(p, lang()) for p in bad[:3]) if bad else _("wr_ok_all")
		add(_("wr_signal"), sig, u"!" if bad else u"OK", "red" if bad else "green", ("dish", "red" if bad else "green"))
		if r["top"]:
			rows.append(row(None, _("wr_top"), header=True, rtl=self.rtl))
			for name, hrs in r["top"]:
				add(name, u"", _("wr_hours_v", hrs), "gold", ("star", "gold"))
		self.set_rows(rows)


# ====================================================================== receiver check
class T7Check(T7ListScreen):
	ICON = ("check", "green")

	def __init__(self, session):
		T7ListScreen.__init__(self, session, _("ck_title"), u"")
		self.results = []
		self.standard_actions({"ok": self.fix, "green": self.run})
		self.set_keys(_("k_back"), _("k_check"), u"", u"")

	def layout_finished(self):
		T7ListScreen.layout_finished(self)
		self["info"].setText(_("ck_hint"))
		self.later(self.run, 60)

	def run(self):
		from ..core import extras
		eng = e2.engine()
		eng.reload_data()
		plugin_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
		self.results = extras.checks(eng, plugin_dir, e2.CFG.port.value, e2.CFG.web.value)
		eng.store["last"]["check"] = {"t": int(time.time()), "bad": sum(1 for _k, ok, _d in self.results if ok is False)}
		bad = sum(1 for _k, ok, _d in self.results if ok is False)
		self.set_sub(extras.image_name() + u"  ·  " + (_("ck_bad", bad) if bad else _("ck_ok")))
		rows = []
		for i, (key, ok, detail) in enumerate(self.results):
			if ok is None:
				badge, col, icon = _("ck_optional"), "grey", ("warn", "grey")
			elif ok:
				badge, col, icon = u"OK", "green", ("check", "green")
			else:
				badge, col, icon = u"!", "red", ("x", "red")
			sub = detail
			if ok is False and key == "chk_tuner":
				sub = _("ck_fix_tuner")
			if ok is False and key == "chk_backup":
				sub = _("ck_fix_backup")
			rows.append(row(i, _(key), sub, badge, C[col], C[col], None, self.rtl, icon=icon))
		self.set_rows(rows)

	def fix(self):
		i = self["list"].current_data()
		if i is None or i >= len(self.results):
			return
		key, ok, _d = self.results[i]
		if key == "chk_backup" and not ok:
			self.session.openWithCallback(lambda *a: self.run(), T7Vault)
		elif key == "chk_web":
			self.session.open(T7Phone)
		elif key == "chk_picons":
			self.session.open(T7Picons)


# ====================================================================== updater
class T7Update(T7ListScreen):
	ICON = ("save", "green")

	def __init__(self, session):
		T7ListScreen.__init__(self, session, _("up_title"), _("up_checking"))
		self.info = None
		self.err = None
		self.working = False
		self.standard_actions({"ok": self.update, "green": self.update, "yellow": self.check, "blue": self.toggle_auto,
			"cancel": self.back, "red": self.back})
		self.set_keys(_("k_back"), _("up_now"), _("up_check"), _("up_auto"))

	def layout_finished(self):
		T7ListScreen.layout_finished(self)
		self["info"].setText(_("up_hint"))
		self.fill()
		self.later(self.check, 100)

	def check(self):
		if self.working:
			return
		self.set_sub(_("up_checking"))

		def got(info, err):
			self.info, self.err = info, err
			self.fill()
		e2.check_update(got)

	def fill(self):
		cur = e2.plugin_version()
		known = e2.update_known()
		latest = (self.info or {}).get("version") or known.get("version") or u"--"
		avail = bool(self.info and self.info.get("available")) or (not self.info and known.get("available"))
		if self.err and not self.working:
			self.set_sub(_("up_fail", self.err))
		elif self.info and not self.working:
			self.set_sub(_("up_new", latest) if avail else _("up_none"))
		rows = [row(0, _("up_current"), u"THAMER 7 Channels", u"v" + cur, C["teal"], C["teal"], None, self.rtl,
				icon=("check", "green")),
			row(1, _("up_latest"), _("up_last", fmt_time(known.get("t"))) if known.get("t") else u"",
				u"v" + latest, C["orange"] if avail else C["green"], C["orange"] if avail else C["line"], None, self.rtl,
				icon=("save", "green"))]
		on = e2.CFG.auto_update.value
		rows.append(row(2, _("up_auto"), _("up_auto_s"), _("on") if on else _("off"), C["green"] if on else C["grey"],
			C["line"], None, self.rtl, icon=("clock", "green")))
		notes = (self.info or known).get("notes_ar" if lang() == "ar" else "notes_en") or []
		if notes and avail:
			rows.append(row(None, _("up_notes"), header=True, rtl=self.rtl))
			for n in notes[:12]:
				rows.append(row(len(rows), n, u"", u"", None, C["violet"], None, self.rtl, icon=("star", "violet")))
		self["key_green"].setText(_("up_now") if avail else u"")
		self._sync_pills()
		self.set_rows(rows, index=self["list"].cur or 0)

	def toggle_auto(self):
		e2.CFG.auto_update.value = not e2.CFG.auto_update.value
		e2.CFG.auto_update.save()
		self.fill()

	def update(self):
		if self.working or not self.info or not self.info.get("available"):
			return
		info = self.info

		def go(ans):
			if not ans:
				return
			self.working = True
			self.set_sub(_("up_download", 0))

			def progress(stage, pct):
				self.set_sub(_("up_download", pct) if stage == "download" else _("up_installing"))

			def done(ok, text):
				self.working = False
				if ok:
					self.session.openWithCallback(lambda yes: yes and e2.restart_gui(self.session), MessageBox,
						_("up_done", info["version"]), MessageBox.TYPE_YESNO)
				else:
					self.session.open(MessageBox, _("up_error", text[-600:]), MessageBox.TYPE_ERROR)
				self.fill()
			e2.run_update(info, progress, done)
		self.session.openWithCallback(go, MessageBox, _("up_q", e2.plugin_version(), info["version"]),
			MessageBox.TYPE_YESNO)

	def back(self):
		if not self.working:
			self.close()
