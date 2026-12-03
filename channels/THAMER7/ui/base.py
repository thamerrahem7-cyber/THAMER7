# -*- coding: utf-8 -*-
"""Shared screen frame, glass list rows with icons, animated tabs and helpers."""
from enigma import (eListboxPythonMultiContent, gFont, gRGB, eTimer, RT_HALIGN_LEFT, RT_HALIGN_RIGHT,
	RT_HALIGN_CENTER, RT_VALIGN_CENTER, ePoint)
from Screens.Screen import Screen
from Components.ActionMap import ActionMap
from Components.Label import Label
from Components.MenuList import MenuList
from Components.Pixmap import Pixmap
from Components.MultiContent import MultiContentEntryText, MultiContentEntryPixmapAlphaBlend

from .theme import C, s, build, key_pills, pix, has_img, color_name, font_name, register_fonts
from . import spec
from .anim import Animator, _connect, ease_out_back
from .. import e2
from ..core.i18n import _

LIST_W = 1760
ROW_H = spec.ROW_H


def set_color(widget, fg=None, bg=None):
	inst = getattr(widget, "instance", None)
	if inst is None:
		return
	try:
		if fg is not None:
			inst.setForegroundColor(gRGB(fg))
		if bg is not None:
			inst.setBackgroundColor(gRGB(bg))
		inst.invalidate()
	except Exception:
		pass


def set_pixmap(widget, name):
	inst = getattr(widget, "instance", None)
	if inst is None:
		return
	try:
		inst.setPixmap(pix(name))
	except Exception:
		pass


class T7List(MenuList):
	def __init__(self, entries=None, row_h=ROW_H):
		MenuList.__init__(self, entries or [], False, eListboxPythonMultiContent)
		register_fonts()
		self.l.setFont(0, gFont(font_name("bold"), s(31)))
		self.l.setFont(1, gFont(font_name("regular"), s(23)))
		self.l.setFont(2, gFont(font_name("bold"), s(25)))
		self.l.setFont(3, gFont(font_name("display"), s(29)))
		self.l.setItemHeight(s(row_h))

	def current_data(self):
		cur = self.getCurrent()
		return cur[0] if cur else None


def _png(pos, size, name):
	return MultiContentEntryPixmapAlphaBlend(pos=pos, size=size, png=pix(name))


def row(data, title, sub=u"", badge=u"", badge_color=None, stripe=None, check=None, rtl=True,
		w=LIST_W, h=ROW_H, spark=None, spark_color=None, header=False, icon=None):
	"""Glass row: rounded card, icon tile, title/subtitle, optional checkbox, badge pill and sparkline.

	icon: (glyph, colour) - see spec.ROW_ICONS. The selection glow comes from the list's selectionPixmap."""
	W, H = s(w), s(h)

	def mx(x, ww):
		return W - x - ww if rtl else x
	align = RT_HALIGN_RIGHT if rtl else RT_HALIGN_LEFT
	out = [data]
	if header:
		bw, bh = max(4, s(6)), s(30)
		out.append(_png((mx(s(10), bw), (H - bh) // 2 + s(6)), (bw, bh), "hdr_bar"))
		out.append(MultiContentEntryText(pos=(mx(s(30), W - s(40)), s(6)), size=(W - s(40), H - s(6)), font=3,
			flags=align | RT_VALIGN_CENTER, text=title, color=C["teal"], color_sel=0xFFFFFF))
		return out
	out.append(_png((0, 0), (W, H), "row"))
	x = s(22)
	if check is not None:
		cs = s(40)
		out.append(_png((mx(x, cs), (H - cs) // 2), (cs, cs), "chk_on" if check else "chk_off"))
		x += cs + s(18)
	col = color_name(stripe if stripe is not None else C["violet"])
	if icon:
		name = "ti_%s_%s" % (icon[0], icon[1])
		if not has_img(name):
			name = None
	else:
		name = None
	if name:
		ts = s(spec.TILE_ROW)
		out.append(_png((mx(x, ts), (H - ts) // 2), (ts, ts), name))
		x += ts + s(22)
	else:
		bar_w = max(4, s(6))
		out.append(_png((mx(x, bar_w), (H - s(30)) // 2 + s(6)), (bar_w, s(30)), "hdr_bar"))
		x += s(24)
	bw = s(spec.BADGE[0]) if badge else 0
	sw = s(14 * 9) if spark else 0
	tw = W - x - bw - sw - s(60)
	if sub:
		out.append(MultiContentEntryText(pos=(mx(x, tw), s(15)), size=(tw, s(42)), font=0,
			flags=align | RT_VALIGN_CENTER, text=title, color=C["text"], color_sel=0xFFFFFF))
		out.append(MultiContentEntryText(pos=(mx(x, tw), s(55)), size=(tw, s(32)), font=1,
			flags=align | RT_VALIGN_CENTER, text=sub, color=C["muted"], color_sel=0xD8DCF0))
	else:
		out.append(MultiContentEntryText(pos=(mx(x, tw), s(6)), size=(tw, H - s(12)), font=0,
			flags=align | RT_VALIGN_CENTER, text=title, color=C["text"], color_sel=0xFFFFFF))
	if badge:
		bc = badge_color if badge_color is not None else C["teal"]
		bh = s(spec.BADGE[1])
		bx = mx(W - bw - s(26), bw)
		out.append(_png((bx, (H - bh) // 2), (bw, bh), "badge_" + color_name(bc, "teal")))
		out.append(MultiContentEntryText(pos=(bx, (H - bh) // 2), size=(bw, bh), font=2,
			flags=RT_HALIGN_CENTER | RT_VALIGN_CENTER, text=badge, color=bc, color_sel=0xFFFFFF))
	if spark:
		vals = [v for v in spark if v is not None]
		lo, hi = (min(vals), max(vals)) if vals else (0, 1)
		rng = max(0.5, hi - lo)
		bx0 = W - bw - s(50) - sw
		scol = spark_color if spark_color is not None else C["teal"]
		for i, v in enumerate(spark):
			if v is None:
				continue
			hh = s(8) + int((v - lo) / rng * s(44))
			xx = bx0 + i * s(9)
			out.append(MultiContentEntryText(pos=(mx(xx, s(6)), H - s(24) - hh), size=(s(6), hh), font=1, text=u"",
				backcolor=scol, backcolor_sel=0xFFFFFF))
	return out


FRAME = u"""
<screen name="%(name)s" position="0,0" size="1920,1080" flags="wfNoBorder" backgroundColor="{bg}" title="THAMER 7">
	<ePixmap pixmap="{img:bg}" position="0,0" size="1920,1080" zPosition="-10" />
	<ePixmap pixmap="{img:logo}" position="%(lx)d,52" size="330,96" alphatest="blend" zPosition="3" />
	<widget name="hicon" pixmap="{img:%(icon)s}" position="%(ix)d,38" size="96,96" alphatest="blend" zPosition="3" />
	<widget name="title" position="%(tx)d,40" size="1240,72" font="Display;54" foregroundColor="{text}" backgroundColor="{bg2}" transparent="1" halign="%(al)s" valign="center" zPosition="3" />
	<widget name="subtitle" position="%(tx)d,112" size="1240,44" font="Regular;27" foregroundColor="{muted}" backgroundColor="{bg2}" transparent="1" halign="%(al)s" valign="center" zPosition="3" />
	%(body)s
	%(keys)s
</screen>"""


class T7Screen(Screen):
	BODY = u""
	ICON = ("sort", "violet")

	def __init__(self, session, title=u"", subtitle=u""):
		self.rtl = e2.is_rtl()
		register_fonts()
		self.skin = build(self.frame())
		Screen.__init__(self, session)
		self.anim = Animator(e2.CFG.animations.value)
		self["title"] = Label(title)
		self["subtitle"] = Label(subtitle)
		self["hicon"] = Pixmap()
		for k in ("red", "green", "yellow", "blue"):
			self["key_" + k] = Label(u"")
			self["kp_" + k] = Pixmap()
		self._title = title
		self._sub = subtitle
		self._timers = []
		self.intro_widgets = ["list"]
		self.onLayoutFinish.append(self._layout_done)
		self.onClose.append(self._cleanup)

	def frame(self):
		al = "right" if self.rtl else "left"
		icon = "th_%s_%s" % self.ICON
		if self.rtl:
			ix, tx, lx = 1744, 1744 - 1250, 72
		else:
			ix, tx, lx = 80, 190, 1518
		return FRAME % {"name": self.__class__.__name__, "icon": icon, "ix": ix, "tx": tx, "lx": lx, "al": al,
			"body": self.body(), "keys": key_pills(1000, rtl=self.rtl)}

	def body(self):
		return self.BODY

	def _layout_done(self):
		try:
			self.setTitle(u"THAMER 7 - " + self._title)
		except Exception:
			pass
		widgets = [self[n] for n in ["title", "subtitle"] + self.intro_widgets if n in self]
		self.anim.slide_in(widgets[:2], dx=(-60 if self.rtl else 60), dy=0, dur=450, stagger=70)
		self.anim.slide_in(widgets[2:], dx=0, dy=80, dur=500, stagger=55)
		inst = self["hicon"].instance
		if inst is not None and self.anim.enabled:
			p = inst.position()
			self.anim.move(inst, p.x(), p.y() - s(60), p.x(), p.y(), dur=650, delay=80, ease=ease_out_back)
		self._sync_pills()
		self.layout_finished()

	def layout_finished(self):
		pass

	def _cleanup(self):
		self.anim.stop()
		for t in self._timers:
			t.stop()

	def later(self, fn, ms=60):
		t = eTimer()
		self._timers.append(t)

		def run():
			t.stop()
			fn()
		_connect(t, run)
		t.start(ms, True)

	def every(self, fn, ms):
		t = eTimer()
		self._timers.append(t)
		_connect(t, fn)
		t.start(ms, False)
		return t

	def keys(self, red=u"", green=u"", yellow=u"", blue=u""):
		for k, v in (("red", red), ("green", green), ("yellow", yellow), ("blue", blue)):
			self["key_" + k].setText(v)
		self._sync_pills()

	def _sync_pills(self):
		for k in ("red", "green", "yellow", "blue"):
			try:
				self["kp_" + k].show() if self["key_" + k].getText() else self["kp_" + k].hide()
			except Exception:
				pass

	def busy(self, on=True):
		self["subtitle"].setText(_("working") if on else self._sub)

	def set_sub(self, text):
		self._sub = text
		self["subtitle"].setText(text)


LIST_BODY = u"""
	<widget name="list" position="80,%(y)d" size="1760,%(h)d" backgroundColor="{bg}" foregroundColor="{text}" foregroundColorSelected="#00FFFFFF" selectionPixmap="{img:row_sel}" scrollbarMode="showOnDemand" scrollbarWidth="5" transparent="1" enableWrapAround="1" zPosition="2" />
	<widget name="info" position="80,925" size="1760,44" font="Regular;25" foregroundColor="{muted}" backgroundColor="{bg}" transparent="1" halign="%(al)s" valign="center" zPosition="3" />
"""


class T7ListScreen(T7Screen):
	TABS = ()

	def __init__(self, session, title, subtitle=u""):
		T7Screen.__init__(self, session, title, subtitle)
		self["list"] = T7List()
		self["info"] = Label(u"")
		self.tab = 0
		for i in range(len(self.TABS)):
			self["tab%d" % i] = Label(self.TABS[i])
		if self.TABS:
			self["tabsel"] = Pixmap()
			self.intro_widgets = ["tab%d" % i for i in range(len(self.TABS))] + ["list"]

	def body(self):
		al = "right" if self.rtl else "left"
		y, h = 212, 700
		tabs = u""
		if self.TABS:
			n = len(self.TABS)
			tw = 1760 // n
			parts = []
			vi0 = (n - 1) if self.rtl else 0
			parts.append(u'<widget name="tabsel" pixmap="{img:tab%d}" position="%d,206" size="%d,64" alphatest="blend" zPosition="2" />'
				% (n, 80 + vi0 * tw + 12, tw - 24))
			for i in range(n):
				vi = (n - 1 - i) if self.rtl else i
				parts.append(u'<widget name="tab%d" position="%d,206" size="%d,64" font="Bold;29" '
					u'foregroundColor="{muted}" backgroundColor="{bg}" transparent="1" halign="center" valign="center" zPosition="3" />'
					% (i, 80 + vi * tw, tw))
			tabs = u"\n".join(parts)
			y, h = 284, 630
		return tabs + LIST_BODY % {"y": y, "h": h, "al": al}

	def layout_finished(self):
		if self.TABS:
			self._paint_tabs()

	def _tab_x(self, i):
		n = len(self.TABS)
		tw = s(1760) // n
		vi = (n - 1 - i) if self.rtl else i
		return s(80) + vi * tw + s(12)

	def _paint_tabs(self, old=None):
		for i in range(len(self.TABS)):
			set_color(self["tab%d" % i], fg=(0xFFFFFF if i == self.tab else C["muted"]))
		inst = self["tabsel"].instance
		if inst is None:
			return
		y = inst.position().y()
		x1 = self._tab_x(self.tab)
		x0 = self._tab_x(old) if old is not None else x1
		self.anim.move(inst, x0, y, x1, y, dur=360, jid="tabsel", ease=ease_out_back)

	def switch_tab(self, delta):
		if not self.TABS:
			return
		old = self.tab
		self.tab = (self.tab + delta) % len(self.TABS)
		self._paint_tabs(old)
		self.fill()
		inst = self["list"].instance
		if inst is not None:
			p = inst.position()
			self.anim.move(inst, p.x() + (s(50) if (delta > 0) != self.rtl else -s(50)), p.y(), p.x(), p.y(),
				dur=300, jid="listslide")

	def fill(self):
		pass

	def set_rows(self, rows, empty_text=None):
		if not rows and empty_text:
			rows = [row(None, empty_text, rtl=self.rtl, stripe=C["green"], icon=("check", "green"))]
		self["list"].setList(rows)

	def standard_actions(self, extra=None, tabs=False):
		acts = {"cancel": self.close, "red": self.close}
		acts.update(extra or {})
		self["actions"] = ActionMap(["OkCancelActions", "ColorActions", "MenuActions"], acts, -1)
		if tabs:
			self["tabactions"] = ActionMap(["DirectionActions", "ChannelSelectBaseActions"], {
				"left": lambda: self.switch_tab(1 if self.rtl else -1),
				"right": lambda: self.switch_tab(-1 if self.rtl else 1),
				"nextBouquet": lambda: self.switch_tab(1),
				"prevBouquet": lambda: self.switch_tab(-1)}, -1)
