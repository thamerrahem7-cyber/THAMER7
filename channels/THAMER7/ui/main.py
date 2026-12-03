# -*- coding: utf-8 -*-
"""THAMER 7 dashboard: animated health ring, stat chips and eight glass cards with a pulsing glow selector."""
from enigma import ePoint
from Components.ActionMap import ActionMap
from Components.Label import Label
from Components.Pixmap import Pixmap

from .base import T7Screen, set_color, set_pixmap
from .theme import C, s
from .anim import ease_out_back, ease_out_cubic
from . import spec
from .. import e2
from ..core.i18n import _

CARDS = spec.CARDS
COLS, ROWS = 4, 2
CW, CH = spec.CW, spec.CH
GAPX, GAPY = 40, 30
GX, GY = 80, 404
PAD = 18          # selection ring glow padding
TPAD = 16         # big tile glow padding
TILE = spec.TILE_BIG + 2 * TPAD

BODY = u"""
	<ePixmap pixmap="{img:panel}" position="80,212" size="1760,170" alphatest="blend" zPosition="1" />
	<widget name="ring" pixmap="{img:ring00}" position="%(rx)d,222" size="150,150" alphatest="blend" zPosition="3" />
	<widget name="score" position="%(rx)d,256" size="150,56" font="Display;46" foregroundColor="{text}" backgroundColor="{panel}" transparent="1" halign="center" valign="center" zPosition="4" />
	<widget name="score_lbl" position="%(rx)d,310" size="150,30" font="Regular;20" foregroundColor="{muted}" backgroundColor="{panel}" transparent="1" halign="center" valign="center" zPosition="4" />
	<widget name="health_title" position="%(hx)d,226" size="1080,54" font="Bold;38" foregroundColor="{text}" backgroundColor="{panel}" transparent="1" halign="%(al)s" valign="center" zPosition="3" />
	%(chips)s
	<widget source="global.CurrentTime" render="Label" position="%(cx)d,234" size="260,72" font="Display;60" foregroundColor="{text}" backgroundColor="{panel}" transparent="1" halign="center" valign="center" zPosition="3">
		<convert type="ClockToText">Format:%%H:%%M</convert>
	</widget>
	<widget source="global.CurrentTime" render="Label" position="%(cx)d,306" size="260,36" font="Regular;24" foregroundColor="{muted}" backgroundColor="{panel}" transparent="1" halign="center" valign="center" zPosition="3">
		<convert type="ClockToText">Format:%%d.%%m.%%Y</convert>
	</widget>
	%(cards)s
	<widget name="sel" pixmap="{img:sel3}" position="0,0" size="%(selw)d,%(selh)d" alphatest="blend" zPosition="6" />
	<widget name="hint" position="80,950" size="1760,26" font="Regular;22" foregroundColor="{muted}" backgroundColor="{bg}" transparent="1" halign="center" valign="center" zPosition="3" />
"""

CHIP = u"""
	<ePixmap pixmap="{img:chip}" position="%(x)d,298" size="250,64" alphatest="blend" zPosition="2" />
	<ePixmap pixmap="{img:tc_%(icon)s}" position="%(ix)d,310" size="40,40" alphatest="blend" zPosition="3" />
	<widget name="chip%(i)d_v" position="%(tx)d,299" size="170,34" font="Display;30" foregroundColor="{text}" backgroundColor="{panel}" transparent="1" halign="%(al)s" valign="center" zPosition="3" />
	<widget name="chip%(i)d_l" position="%(tx)d,331" size="170,26" font="Regular;19" foregroundColor="{muted}" backgroundColor="{panel}" transparent="1" halign="%(al)s" valign="center" zPosition="3" />
"""

CARD = u"""
	<widget name="c%(i)d_bg" pixmap="{img:card_%(col)s_%(side)s}" position="%(x)d,%(y)d" size="%(w)d,%(h)d" alphatest="blend" zPosition="5" />
	<widget name="c%(i)d_icon" pixmap="{img:tb_%(glyph)s_%(col)s}" position="%(tx)d,%(ty)d" size="%(ts)d,%(ts)d" alphatest="blend" zPosition="7" />
	<widget name="c%(i)d_num" position="%(nx)d,%(ny)d" size="190,80" font="Display;62" foregroundColor="{%(col)s}" backgroundColor="{card}" transparent="1" halign="%(nal)s" valign="center" zPosition="7" />
	<widget name="c%(i)d_title" position="%(x2)d,%(tty)d" size="%(w2)d,50" font="Bold;35" foregroundColor="{text}" backgroundColor="{card}" transparent="1" halign="%(al)s" valign="center" zPosition="7" />
	<widget name="c%(i)d_sub" position="%(x2)d,%(sy)d" size="%(w2)d,56" font="Regular;23" foregroundColor="{muted}" backgroundColor="{card}" transparent="1" halign="%(al)s" valign="top" zPosition="7" />
"""


class T7Dashboard(T7Screen):
	ICON = ("sparkle", "teal")

	def __init__(self, session):
		T7Screen.__init__(self, session, _("tagline"), u"")
		self.sel_r, self.sel_c = 0, (COLS - 1 if self.rtl else 0)
		self.pulse_i, self.pulse_d = 3, 1
		self.lifted = None
		self["sel"] = Pixmap()
		self["ring"] = Pixmap()
		self["score"] = Label(u"--")
		self["score_lbl"] = Label(_("health_short"))
		self["health_title"] = Label(u"")
		self["hint"] = Label(u"")
		for i, cap in enumerate((_("channels"), _("broken"), _("dead"), _("dups"))):
			self["chip%d_v" % i] = Label(u"0")
			self["chip%d_l" % i] = Label(cap)
		for i, (cid, _g, _c) in enumerate(CARDS):
			self["c%d_bg" % i] = Pixmap()
			self["c%d_icon" % i] = Pixmap()
			self["c%d_num" % i] = Label(u"")
			self["c%d_title" % i] = Label(_("c_" + cid))
			self["c%d_sub" % i] = Label(_("c_" + cid + "_s"))
		self.intro_widgets = []
		self["actions"] = ActionMap(["OkCancelActions", "DirectionActions", "MenuActions", "ColorActions"], {
			"ok": self.open_selected, "cancel": self.close, "menu": lambda: self.open_card("settings"),
			"left": lambda: self.nav(0, -1), "right": lambda: self.nav(0, 1),
			"up": lambda: self.nav(-1, 0), "down": lambda: self.nav(1, 0),
			"red": lambda: self.open_card("repair"), "green": lambda: self.open_card("sort"),
			"yellow": lambda: self.open_card("clean"), "blue": lambda: self.open_card("smart"),
		}, -1)
		self.set_keys(_("c_repair"), _("c_sort"), _("c_clean"), _("c_smart"))

	# ---------- layout ----------
	def card_xy(self, r, c):
		"""Visual column c (0 = left) -> design position."""
		return GX + c * (CW + GAPX), GY + r * (CH + GAPY)

	def index_of(self, r, c):
		col = (COLS - 1 - c) if self.rtl else c
		return r * COLS + col

	def tile_xy(self, i):
		r, col = divmod(i, COLS)
		vc = (COLS - 1 - col) if self.rtl else col
		x, y = self.card_xy(r, vc)
		tx = (x + CW - 26 - spec.TILE_BIG - TPAD) if self.rtl else (x + 26 - TPAD)
		return tx, y + 24 - TPAD

	def body(self):
		al = "right" if self.rtl else "left"
		nal = "left" if self.rtl else "right"
		side = "r" if self.rtl else "l"
		cards = []
		for i, (cid, glyph, col) in enumerate(CARDS):
			r, c = divmod(i, COLS)
			vc = (COLS - 1 - c) if self.rtl else c
			x, y = self.card_xy(r, vc)
			pad = 30
			tx, ty = self.tile_xy(i)
			cards.append(CARD % {"i": i, "x": x, "y": y, "w": CW, "h": CH, "col": col, "side": side, "glyph": glyph,
				"al": al, "nal": nal, "tx": tx, "ty": ty, "ts": TILE,
				"nx": (x + pad) if self.rtl else (x + CW - pad - 190), "ny": y + 26,
				"x2": x + pad, "w2": CW - 2 * pad, "tty": y + 138, "sy": y + 186})
		chips = []
		icons = ["%s_%s" % p for p in spec.CHIP_ICONS]
		for i in range(4):
			# chips run from the ring side towards the clock
			x = (1390 - i * 270) if self.rtl else (280 + i * 270)
			if self.rtl:
				ix, tx = x + 250 - 14 - 40, x + 250 - 66 - 170
			else:
				ix, tx = x + 14, x + 66
			chips.append(CHIP % {"i": i, "x": x, "ix": ix, "tx": tx, "icon": icons[i], "al": al})
		return BODY % {"cards": u"\n".join(cards), "chips": u"\n".join(chips), "al": al,
			"rx": 1666 if self.rtl else 104, "hx": 560 if self.rtl else 280,
			"cx": 100 if self.rtl else 1560, "selw": CW + 2 * PAD, "selh": CH + 2 * PAD}

	def layout_finished(self):
		sel_idx = self.index_of(self.sel_r, self.sel_c)
		rise = s(70)
		for i in range(len(CARDS)):
			for part in ("bg", "icon", "num", "title", "sub"):
				inst = self["c%d_%s" % (i, part)].instance
				if inst is None or not self.anim.enabled:
					continue
				p = inst.position()
				inst.move(ePoint(p.x(), p.y() + rise))
				self.anim.move(inst, p.x(), p.y() + rise, p.x(), p.y(), dur=420, delay=40 + i * 35,
					ease=ease_out_cubic)
		self.place_selector(animate=False)
		inst = self["sel"].instance
		if inst is not None and self.anim.enabled:
			# the glow frame travels up together with the card it surrounds
			p = inst.position()
			inst.move(ePoint(p.x(), p.y() + rise))
			self.anim.move(inst, p.x(), p.y() + rise, p.x(), p.y(), dur=420, delay=40 + sel_idx * 35,
				ease=ease_out_cubic, jid="sel")
		if self.anim.enabled:
			self.every(self._pulse, 160)
		self.later(self.load_metrics, 90)
		self.later(self._first_open, 1500)

	def _first_open(self):
		"""After a fresh flash offer the backup found on USB/HDD once; once a week show the report."""
		from . import services
		try:
			services.offer_restore(self.session)
		except Exception as ex:
			print("[THAMER7] offer restore: %s" % ex)

	def _pulse(self):
		self.pulse_i += self.pulse_d
		if self.pulse_i >= len(spec.PULSE) - 1 or self.pulse_i <= 0:
			self.pulse_d = -self.pulse_d
		set_pixmap(self["sel"], "sel%d" % self.pulse_i)

	def _lift(self, idx):
		"""Selected card's icon floats up; the previous one settles back."""
		if not self.anim.enabled:
			return
		if self.lifted is not None and self.lifted != idx:
			inst = self["c%d_icon" % self.lifted].instance
			if inst is not None:
				tx, ty = self.tile_xy(self.lifted)
				self.anim.move(inst, s(tx), s(ty) - s(12), s(tx), s(ty), dur=300, jid="lift%d" % self.lifted)
		inst = self["c%d_icon" % idx].instance
		if inst is not None:
			tx, ty = self.tile_xy(idx)
			delay = 120 if self.lifted is not None else 700
			self.anim.move(inst, s(tx), s(ty), s(tx), s(ty) - s(12), dur=420, delay=delay, ease=ease_out_back,
				jid="lift%d" % idx)
		self.lifted = idx

	def place_selector(self, animate=True, old=None):
		inst = self["sel"].instance
		if inst is None:
			return
		x, y = self.card_xy(self.sel_r, self.sel_c)
		tx, ty = s(x - PAD), s(y - PAD)
		idx = self.index_of(self.sel_r, self.sel_c)
		for i in range(len(CARDS)):
			set_color(self["c%d_title" % i], fg=(0xFFFFFF if i == idx else C["text"]))
			set_color(self["c%d_sub" % i], fg=(0xC9CEE6 if i == idx else C["muted"]))
		if animate and old is not None:
			ox, oy = self.card_xy(*old)
			self.anim.move(inst, s(ox - PAD), s(oy - PAD), tx, ty, dur=340, jid="sel", ease=ease_out_back)
		else:
			inst.move(ePoint(tx, ty))
		self._lift(idx)
		self["hint"].setText(_("c_" + CARDS[idx][0] + "_s"))

	def nav(self, dr, dc):
		old = (self.sel_r, self.sel_c)
		self.sel_r = (self.sel_r + dr) % ROWS
		self.sel_c = (self.sel_c + dc) % COLS
		self.place_selector(True, old)

	# ---------- data ----------
	def load_metrics(self):
		eng = e2.engine()
		try:
			eng.reload_data()
			stamp = eng.stamp()
			if stamp == getattr(self, "_stamp", None):
				return
			self._stamp = stamp
			h = eng.health()
		except Exception as e:
			self["health_title"].setText(_("error", e))
			return
		score = h["score"]

		def ring(v):
			self["score"].setText(u"%d%%" % int(round(v)))
			set_pixmap(self["ring"], "ring%02d" % int(round(v / 5.0)))
		self.anim.value(ring, 0, score, dur=1300, jid="ring")
		set_color(self["score"], fg=(C["green"] if score >= 85 else (C["gold"] if score >= 60 else C["red"])))
		self["health_title"].setText(_("healthy", score))
		for i, v in enumerate((h["total"], h["broken"], h["dead"], h["duplicates"])):
			w = self["chip%d_v" % i]
			self.anim.value(lambda x, w=w: w.setText(str(int(round(x)))), 0, v, dur=900, delay=150 + i * 80,
				jid="chip%d" % i)
		locks = sum(len(v) for v in eng.store["locks"].values())
		verdicts, _d = eng.signal_report()
		bad = [v for v in verdicts if v["status"] in ("dish", "lnb", "partial")]
		peak = eng.peak_hour()
		mb = eng.main_bouquet()
		nums = {
			"repair": (str(h["broken"]), C["red"] if h["broken"] else C["green"]),
			"sort": (str(sum(1 for e in mb.entries if e.kind == "service")) if mb else "0", None),
			"locks": (str(locks), None),
			"clean": (str(h["dead"] + h["duplicates"]), None),
			"signal": (u"!" if bad else u"OK", C["red"] if bad else C["green"]),
			"smart": ((u"%02d:00" % peak) if peak is not None else u"--", None),
			"history": (str(len(eng.snapshots())), None),
			"services": ((_("up_badge", u"").strip(), C["orange"])
				if e2.update_known().get("available") else (u"10", None)),
			"settings": (u":%d" % e2.CFG.port.value if e2.CFG.web.value else u"--", None),
		}
		for i, (cid, _g, _c) in enumerate(CARDS):
			txt, colr = nums[cid]
			if colr is not None:
				set_color(self["c%d_num" % i], fg=colr)
			self._count(i, txt)
		if e2.CFG.web.value:
			self.set_sub(_("web_info", e2.local_ip(), e2.CFG.port.value, eng.store["pin"]))
		else:
			self.set_sub(_("tagline"))

	def _count(self, i, txt):
		w = self["c%d_num" % i]
		if txt.isdigit():
			self.anim.value(lambda v, w=w: w.setText(str(int(round(v)))), 0, int(txt), dur=1000, delay=250 + i * 60,
				jid="num%d" % i)
		else:
			w.setText(txt)

	# ---------- navigation ----------
	def open_selected(self):
		self.open_card(CARDS[self.index_of(self.sel_r, self.sel_c)][0])

	def open_card(self, cid):
		from . import screens, services
		cls = {"repair": screens.T7Repair, "sort": screens.T7Sort, "locks": screens.T7Locks,
			"clean": screens.T7Clean, "signal": screens.T7Signal, "smart": screens.T7Smart,
			"history": screens.T7History, "settings": screens.T7Settings, "services": services.T7Services}[cid]
		self.session.openWithCallback(lambda *a: self.load_metrics(), cls)
