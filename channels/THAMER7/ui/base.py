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

from .theme import C, s, build, key_pills, pix, pix_file, has_img, color_name, font_name, register_fonts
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


class RowSpec(object):
	"""What a row shows; it is turned into drawing entries when it is on screen."""
	__slots__ = ("args", "kw")

	def __init__(self, args, kw):
		self.args, self.kw = args, kw

	@property
	def data(self):
		return self.args[0] if self.args else None

	@property
	def selectable(self):
		return not self.kw.get("header")


class T7List(MenuList):
	"""Paged list that draws its own highlighted row and scrollbar.

	The listbox's own selection is switched off, so no skin can paint its colour over the rows,
	and the keys are handled by the screen, so the cursor moves the same way on every image."""

	def __init__(self, per_page=7, row_h=ROW_H):
		MenuList.__init__(self, [], False, eListboxPythonMultiContent)
		register_fonts()
		self.l.setFont(0, gFont(font_name("bold"), s(31)))
		self.l.setFont(1, gFont(font_name("regular"), s(23)))
		self.l.setFont(2, gFont(font_name("bold"), s(25)))
		self.l.setFont(3, gFont(font_name("display"), s(29)))
		self.l.setItemHeight(s(row_h))
		self.specs = []
		self.cur = 0
		self.per_page = per_page
		self.start = 0
		self.on_page = []      # callbacks(start, total, per_page)
		self.on_move = []      # callbacks(old_page_start, new_page_start)

	def postWidgetCreate(self, instance):
		MenuList.postWidgetCreate(self, instance)
		try:
			instance.setSelectionEnable(0)
		except Exception:
			pass

	# ---- content
	def set_specs(self, specs, index=None):
		self.specs = list(specs)
		if index is None:
			index = self.cur
		self.cur = self._fix(max(0, min(index, len(self.specs) - 1)), 1)
		self._render(force=True)

	def _fix(self, i, direction):
		n = len(self.specs)
		if n == 0:
			return 0
		for _k in range(n):
			if self.specs[i].selectable:
				return i
			i = (i + direction) % n
		return i

	def _build(self, i):
		sp = self.specs[i]
		return _build_row(sel=(i == self.cur), *sp.args, **sp.kw)

	def _render(self, force=False):
		pp = self.per_page
		start = (self.cur // pp) * pp if self.specs else 0
		if not force and start == self.start and len(self.list) == min(pp, len(self.specs) - start):
			return False
		old = self.start
		self.start = start
		self.list = [self._build(i) for i in range(start, min(start + pp, len(self.specs)))]
		self.l.setList(self.list)
		for cb in self.on_page:
			cb(start, len(self.specs), pp)
		if old != start:
			for cb in self.on_move:
				cb(old, start)
		return True

	def _refresh(self, i):
		j = i - self.start
		if 0 <= j < len(self.list):
			self.list[j] = self._build(i)
			try:
				self.l.invalidateEntry(j)
			except Exception:
				self.l.setList(self.list)

	def update_row(self, i, spec):
		if 0 <= i < len(self.specs):
			self.specs[i] = spec
			self._refresh(i)

	# ---- movement
	def _go(self, new):
		old = self.cur
		self.cur = new
		if not self._render():
			self._refresh(old)
			self._refresh(new)

	def move(self, step):
		n = len(self.specs)
		if n == 0:
			return
		d = 1 if step > 0 else -1
		self._go(self._fix((self.cur + step) % n, d))

	def page(self, d):
		n = len(self.specs)
		if n == 0:
			return
		new = max(0, min(n - 1, self.cur + d * self.per_page))
		self._go(self._fix(new, 1 if d > 0 else -1))

	# ---- MenuList compatible API used by the screens
	def getSelectionIndex(self):
		return self.cur

	def moveToIndex(self, i):
		if self.specs:
			self._go(self._fix(max(0, min(i, len(self.specs) - 1)), 1))

	def getCurrent(self):
		return self._build(self.cur) if self.specs else None

	def current_data(self):
		return self.specs[self.cur].data if self.specs else None


try:
	from enigma import BT_SCALE, BT_KEEP_ASPECT_RATIO, BT_HALIGN_CENTER, BT_VALIGN_CENTER
	_FIT = BT_SCALE | BT_KEEP_ASPECT_RATIO | BT_HALIGN_CENTER | BT_VALIGN_CENTER
except ImportError:
	_FIT = None


def _png(pos, size, name):
	return MultiContentEntryPixmapAlphaBlend(pos=pos, size=size, png=pix(name))


def _picon(pos, size, path):
	png = pix_file(path)
	if _FIT is not None:
		return MultiContentEntryPixmapAlphaBlend(pos=pos, size=size, png=png, flags=_FIT)
	return MultiContentEntryPixmapAlphaBlend(pos=pos, size=size, png=png)


def row(*args, **kw):
	"""Glass row: rounded card, icon tile, title/subtitle, optional checkbox, badge pill and sparkline.

	Arguments: data, title, sub, badge, badge_color, stripe, check, rtl, ... icon=(glyph, colour), header=True."""
	return RowSpec(args, kw)


def _build_row(data, title, sub=u"", badge=u"", badge_color=None, stripe=None, check=None, rtl=True,
		w=LIST_W, h=ROW_H, spark=None, spark_color=None, header=False, icon=None, sel=False, flag=None,
		picon=None, small_flag=None):
	W, H = s(w), s(h)

	def mx(x, ww):
		return W - x - ww if rtl else x
	align = RT_HALIGN_RIGHT if rtl else RT_HALIGN_LEFT
	out = [data]
	if header:
		bw, bh = max(4, s(6)), s(30)
		out.append(_png((mx(s(10), bw), (H - bh) // 2 + s(6)), (bw, bh), "hdr_bar"))
		out.append(MultiContentEntryText(pos=(mx(s(30), W - s(40)), s(6)), size=(W - s(40), H - s(6)), font=3,
			flags=align | RT_VALIGN_CENTER, text=title, color=C["teal"], color_sel=C["teal"]))
		return out
	out.append(_png((0, 0), (W, H), "row_sel" if sel else "row"))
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
	if picon:
		pw, ph = s(spec.PICON[0]), s(spec.PICON[1])
		out.append(_png((mx(x - s(4), pw + s(8)), (H - ph) // 2 - s(4)), (pw + s(8), ph + s(8)), "picon_bg"))
		out.append(_picon((mx(x, pw), (H - ph) // 2), (pw, ph), picon))
		x += pw + s(24)
	elif flag and has_img("flag_" + flag):
		fw, fh = s(spec.FLAG[0]), s(spec.FLAG[1])
		out.append(_png((mx(x, fw), (H - fh) // 2), (fw, fh), "flag_" + flag))
		x += fw + s(22)
	elif name:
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
		tc = 0xFFFFFF if sel else C["text"]
		sc = 0xD8DCF0 if sel else C["muted"]
		out.append(MultiContentEntryText(pos=(mx(x, tw), s(15)), size=(tw, s(42)), font=0,
			flags=align | RT_VALIGN_CENTER, text=title, color=tc, color_sel=tc))
		sx, sw2 = x, tw
		if small_flag and has_img("flags_" + small_flag):
			fw, fh = s(spec.FLAG_S[0]), s(spec.FLAG_S[1])
			out.append(_png((mx(x, fw), s(59)), (fw, fh), "flags_" + small_flag))
			sx, sw2 = x + fw + s(10), tw - fw - s(10)
		out.append(MultiContentEntryText(pos=(mx(sx, sw2), s(55)), size=(sw2, s(32)), font=1,
			flags=align | RT_VALIGN_CENTER, text=sub, color=sc, color_sel=sc))
	else:
		tc = 0xFFFFFF if sel else C["text"]
		out.append(MultiContentEntryText(pos=(mx(x, tw), s(6)), size=(tw, H - s(12)), font=0,
			flags=align | RT_VALIGN_CENTER, text=title, color=tc, color_sel=tc))
	if badge:
		bc = badge_color if badge_color is not None else C["teal"]
		bh = s(spec.BADGE[1])
		bx = mx(W - bw - s(26), bw)
		out.append(_png((bx, (H - bh) // 2), (bw, bh), "badge_" + color_name(bc, "teal")))
		bt = 0xFFFFFF if sel else bc
		out.append(MultiContentEntryText(pos=(bx, (H - bh) // 2), size=(bw, bh), font=2,
			flags=RT_HALIGN_CENTER | RT_VALIGN_CENTER, text=badge, color=bt, color_sel=bt))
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
			bcol = 0xFFFFFF if sel else scol
			out.append(MultiContentEntryText(pos=(mx(xx, s(6)), H - s(24) - hh), size=(s(6), hh), font=1, text=u"",
				backcolor=bcol, backcolor_sel=bcol))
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

	def set_keys(self, red=u"", green=u"", yellow=u"", blue=u""):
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
	<widget name="list" position="80,%(y)d" size="1760,%(h)d" backgroundColor="{bg}" foregroundColor="{text}" scrollbarMode="showNever" selectionDisabled="1" transparent="1" zPosition="2" />
	<widget name="sb_track" position="%(sbx)d,%(y)d" size="5,%(h)d" backgroundColor="{line}" zPosition="2" />
	<widget name="sb_thumb" position="%(sbx)d,%(y)d" size="5,80" backgroundColor="{teal}" zPosition="3" />
	<widget name="info" position="80,925" size="1760,44" font="Regular;25" foregroundColor="{muted}" backgroundColor="{bg}" transparent="1" halign="%(al)s" valign="center" zPosition="3" />
"""


class T7ListScreen(T7Screen):
	TABS = ()

	def __init__(self, session, title, subtitle=u""):
		T7Screen.__init__(self, session, title, subtitle)
		self["list"] = T7List(per_page=6 if self.TABS else 7)
		self["info"] = Label(u"")
		self["sb_track"] = Label(u"")
		self["sb_thumb"] = Label(u"")
		self["list"].on_page.append(self._scrollbar)
		self["list"].on_move.append(self._page_slide)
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
		self._list_box = (y, h)
		sbx = 66 if self.rtl else 1849
		return tabs + LIST_BODY % {"y": y, "h": h, "al": al, "sbx": sbx}

	def layout_finished(self):
		if self.TABS:
			self._paint_tabs()
		lst = self["list"]
		self._scrollbar(lst.start, len(lst.specs), lst.per_page)

	def _scrollbar(self, start, total, per_page):
		track, thumb = self["sb_track"], self["sb_thumb"]
		if total <= per_page:
			track.hide()
			thumb.hide()
			return
		track.show()
		thumb.show()
		inst = thumb.instance
		if inst is None:
			return
		y, h = self._list_box
		th = max(s(40), int(s(h) * per_page / float(total)))
		pages = max(1, (total + per_page - 1) // per_page - 1)
		ty = s(y) + int((s(h) - th) * (start // per_page) / float(pages))
		try:
			from enigma import eSize
			inst.resize(eSize(s(5), th))
		except Exception:
			pass
		x = inst.position().x()
		self.anim.move(inst, x, inst.position().y(), x, ty, dur=220, jid="thumb")

	def _page_slide(self, old, new):
		inst = self["list"].instance
		if inst is None:
			return
		p = inst.position()
		d = s(40) if new > old else -s(40)
		self.anim.move(inst, p.x(), p.y() + d, p.x(), p.y(), dur=240, jid="pageslide")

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

	def set_rows(self, rows, empty_text=None, index=0):
		if not rows and empty_text:
			rows = [row(None, empty_text, rtl=self.rtl, stripe=C["green"], icon=("check", "green"))]
		self["list"].set_specs(rows, index)

	def standard_actions(self, extra=None, tabs=False):
		acts = {"cancel": self.close, "red": self.close}
		acts.update(extra or {})
		self["actions"] = ActionMap(["OkCancelActions", "ColorActions", "MenuActions"], acts, -1)
		lst = self["list"]
		nav = {"up": lambda: lst.move(-1), "down": lambda: lst.move(1),
			"nextBouquet": lambda: lst.page(-1), "prevBouquet": lambda: lst.page(1)}
		if tabs:
			nav["left"] = lambda: self.switch_tab(1 if self.rtl else -1)
			nav["right"] = lambda: self.switch_tab(-1 if self.rtl else 1)
		else:
			nav["left"] = lambda: lst.page(-1)
			nav["right"] = lambda: lst.page(1)
		self["navactions"] = ActionMap(["DirectionActions", "ChannelSelectBaseActions"], nav, -1)
