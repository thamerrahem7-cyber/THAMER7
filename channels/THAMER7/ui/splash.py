# -*- coding: utf-8 -*-
"""Opening intro: a satellite dish sends signal waves, channel categories fly in and orbit it in 3D,
then THAMER 7 drops in letter by letter with a glow. OK / EXIT skips."""
import json
import math
import os
import time

from enigma import ePoint
from Screens.Screen import Screen
from Components.ActionMap import ActionMap
from Components.Label import Label
from Components.Pixmap import Pixmap
from Components.ProgressBar import ProgressBar

from .theme import s, build, register_fonts, IMG_DIR, img
from .anim import Animator, _connect, ease_out_back, ease_out_cubic
from .base import set_pixmap
from . import spec
from .. import e2
from ..core.i18n import _

TICK = 40            # ms per frame (25 fps)
DURATION = 3.4       # seconds until the dashboard opens
ORBIT_SPEED = 0.55   # radians per second
FLY_START, FLY_STAGGER, FLY_DUR = 0.25, 0.09, 0.9
LETTER_START, LETTER_STAGGER = 1.05, 0.085


def _layout():
	try:
		with open(os.path.join(IMG_DIR, "splash.json")) as f:
			return json.load(f)
	except Exception:
		return []


class T7Splash(Screen):
	def __init__(self, session, clock=None):
		self.rtl = e2.is_rtl()
		register_fonts()
		self.clock = clock or time.time
		self.letters = _layout()
		self.skin = build(self._skin())
		Screen.__init__(self, session)
		self.anim = Animator(True)
		self.anim.clock = self.clock
		self["dish"] = Pixmap()
		self["wave"] = Pixmap()
		self["glow"] = Pixmap()
		for i in range(len(spec.SPLASH_ORBIT)):
			self["of%d" % i] = Pixmap()
			self["ob%d" % i] = Pixmap()
		for i in range(len(self.letters)):
			self["l%d" % i] = Pixmap()
		self["tagline"] = Label(_("tagline"))
		self["status"] = Label(_("loading"))
		self["hint"] = Label(_("skip_hint"))
		self["bar"] = ProgressBar()
		self["actions"] = ActionMap(["OkCancelActions", "ColorActions"], {
			"ok": self.finish, "cancel": self.finish, "red": self.finish, "green": self.finish}, -2)
		self.t0 = None
		self.done = False
		self.wave_i = 0
		self.glow_i = -1
		self.tag_shown = False
		self.home = {}
		self.timer = None
		self.onLayoutFinish.append(self.start)
		self.onClose.append(self.stop)

	# ------------------------------------------------------------------ skin
	def _skin(self):
		cx, cy = spec.SPLASH_CENTER
		w = spec.SPLASH_WAVE
		d = spec.SPLASH_DISH + 2 * spec.SPLASH_DISH_PAD
		fs = spec.SPLASH_TILE_F + 2 * spec.SPLASH_TILE_F_PAD
		bs = spec.SPLASH_TILE_B
		parts = [
			u'<screen name="T7Splash" position="0,0" size="1920,1080" flags="wfNoBorder" backgroundColor="{bg}" title="THAMER 7">',
			u'<ePixmap pixmap="{img:sp_bg}" position="0,0" size="1920,1080" zPosition="-10" />',
			u'<widget name="wave" pixmap="{img:sp_wave0}" position="%d,%d" size="%d,%d" alphatest="blend" zPosition="1" />'
			% (cx - w // 2, cy - w // 2, w, w),
		]
		for i, (glyph, _c) in enumerate(spec.SPLASH_ORBIT):
			parts.append(u'<widget name="ob%d" pixmap="{img:sp_b_%s}" position="0,0" size="%d,%d" alphatest="blend" zPosition="2" />'
				% (i, glyph, bs, bs))
		parts.append(u'<widget name="dish" pixmap="{img:sp_dish}" position="%d,%d" size="%d,%d" alphatest="blend" zPosition="3" />'
			% (cx - d // 2, cy - d // 2, d, d))
		for i, (glyph, _c) in enumerate(spec.SPLASH_ORBIT):
			parts.append(u'<widget name="of%d" pixmap="{img:sp_f_%s}" position="0,0" size="%d,%d" alphatest="blend" zPosition="4" />'
				% (i, glyph, fs, fs))
		parts.append(u'<widget name="glow" pixmap="{img:sp_glow0}" position="460,492" size="1000,300" alphatest="blend" zPosition="5" />')
		for i, L in enumerate(self.letters):
			parts.append(u'<widget name="l%d" pixmap="{img:sp_l%d}" position="%d,%d" size="%d,%d" alphatest="blend" zPosition="6" />'
				% (i, i, L["x"], L["y"], L["w"], L["h"]))
		bw, bh = spec.SPLASH_BAR
		parts += [
			u'<widget name="tagline" position="360,738" size="1200,60" font="Bold;38" foregroundColor="#00C9CEE6" backgroundColor="{bg}" transparent="1" halign="center" valign="center" zPosition="6" />',
			u'<ePixmap pixmap="{img:sp_track}" position="%d,830" size="%d,%d" alphatest="blend" zPosition="6" />' % (960 - bw // 2, bw, bh),
			u'<widget name="bar" pixmap="{img:sp_fill}" position="%d,830" size="%d,%d" transparent="1" borderWidth="0" zPosition="7" />' % (960 - bw // 2, bw, bh),
			u'<widget name="status" position="560,852" size="800,40" font="Regular;24" foregroundColor="{muted}" backgroundColor="{bg}" transparent="1" halign="center" valign="center" zPosition="6" />',
			u'<widget name="hint" position="560,996" size="800,40" font="Regular;22" foregroundColor="{dim}" backgroundColor="{bg}" transparent="1" halign="center" valign="center" zPosition="6" />',
			u'</screen>',
		]
		return u"\n".join(parts)

	# ------------------------------------------------------------------ run
	def start(self):
		for i in range(len(self.letters)):
			inst = self["l%d" % i].instance
			if inst is not None:
				p = inst.position()
				self.home[i] = (p.x(), p.y())
				inst.move(ePoint(p.x(), -s(400)))
		for n in ("tagline", "status", "glow"):
			self[n].hide()
		inst = self["dish"].instance
		if inst is not None:
			p = inst.position()
			self.anim.move(inst, p.x(), p.y() + s(160), p.x(), p.y(), dur=700, ease=ease_out_back)
		self["bar"].setValue(0)
		self.t0 = self.clock()
		from enigma import eTimer
		self.timer = eTimer()
		_connect(self.timer, self.tick)
		self.timer.start(TICK, False)
		self.tick()

	def stop(self):
		if self.timer:
			self.timer.stop()
		self.anim.stop()

	def tick(self):
		if self.done:
			return
		t = self.clock() - self.t0
		self._waves(t)
		self._orbit(t)
		self._letters(t)
		self["bar"].setValue(int(min(100, max(0, (t - 0.3) / (DURATION - 0.6) * 100))))
		if t >= DURATION:
			self.finish()

	def _waves(self, t):
		if t < 0.15:
			self["wave"].hide()
			return
		self["wave"].show()
		self.wave_i = (self.wave_i + 1) % spec.SPLASH_WAVE_FRAMES
		set_pixmap(self["wave"], "sp_wave%d" % self.wave_i)

	def _orbit(self, t):
		cx, cy = s(spec.SPLASH_CENTER[0]), s(spec.SPLASH_CENTER[1])
		rx, ry = s(spec.SPLASH_RX), s(spec.SPLASH_RY)
		n = len(spec.SPLASH_ORBIT)
		fh = s(spec.SPLASH_TILE_F + 2 * spec.SPLASH_TILE_F_PAD) // 2
		bh = s(spec.SPLASH_TILE_B) // 2
		base = t * ORBIT_SPEED
		for i in range(n):
			p = (t - FLY_START - i * FLY_STAGGER) / FLY_DUR
			front, back = self["of%d" % i], self["ob%d" % i]
			if p <= 0:
				front.hide()
				back.hide()
				continue
			k = 1.0 + 1.8 * (1 - ease_out_cubic(min(1.0, p)))   # flies in from far away
			a = base + i * 2 * math.pi / n
			x = cx + rx * k * math.cos(a)
			y = cy + ry * k * math.sin(a)
			if math.sin(a) >= -0.05:
				front.show()
				back.hide()
				if front.instance is not None:
					front.instance.move(ePoint(int(x - fh), int(y - fh)))
			else:
				back.show()
				front.hide()
				if back.instance is not None:
					back.instance.move(ePoint(int(x - bh), int(y - bh)))

	def _letters(self, t):
		last = len(self.letters) - 1
		for i in range(len(self.letters)):
			inst = self["l%d" % i].instance
			if inst is None or i not in self.home:
				continue
			hx, hy = self.home[i]
			start = LETTER_START + i * LETTER_STAGGER + (0.12 if i == last else 0)
			p = (t - start) / (0.75 if i == last else 0.55)
			if p <= 0:
				continue
			e = ease_out_back(min(1.0, p))
			drop = s(240 if i == last else 170)
			inst.move(ePoint(hx, int(hy - drop * (1 - e))))
		land = LETTER_START + last * LETTER_STAGGER + 0.5
		if t >= land:
			gi = min(3, int((t - land) / 0.08))
			if gi != self.glow_i:
				self.glow_i = gi
				self["glow"].show()
				set_pixmap(self["glow"], "sp_glow%d" % gi)
		if t >= land + 0.15 and not self.tag_shown:
			self.tag_shown = True
			self["tagline"].show()
			self["status"].show()
			inst = self["tagline"].instance
			if inst is not None:
				p = inst.position()
				self.anim.move(inst, p.x(), p.y() + s(40), p.x(), p.y(), dur=500)

	def finish(self):
		if self.done:
			return
		self.done = True
		self.stop()
		self.close(True)
