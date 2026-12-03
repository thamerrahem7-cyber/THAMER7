# -*- coding: utf-8 -*-
"""Tiny tween engine on top of eTimer: slides, glides and counters that work on every image."""
import time

from enigma import eTimer, ePoint


def ease_out_cubic(t):
	return 1 - (1 - t) ** 3


def ease_out_back(t):
	c1 = 1.25
	c3 = c1 + 1
	return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2


def ease_in_out(t):
	return 4 * t * t * t if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2


def _connect(timer, fn):
	try:
		timer.callback.append(fn)
		return lambda: timer.callback.remove(fn) if fn in timer.callback else None
	except AttributeError:
		conn = timer.timeout.connect(fn)
		return lambda: conn and None


class Animator(object):
	INTERVAL = 30

	def __init__(self, enabled=True):
		self.enabled = enabled
		self.clock = time.time
		self.jobs = []
		self.timer = eTimer()
		self._disc = _connect(self.timer, self._tick)
		self.running = False

	def _add(self, job):
		self.jobs = [j for j in self.jobs if j.get("id") is None or j.get("id") != job.get("id")]
		self.jobs.append(job)
		if not self.running:
			self.running = True
			self.timer.start(self.INTERVAL, False)

	def value(self, apply_fn, v0, v1, dur=300, delay=0, ease=ease_out_cubic, done=None, jid=None):
		if not self.enabled or dur <= 0:
			apply_fn(v1)
			if done:
				done()
			return
		if delay <= 0:
			apply_fn(v0)    # a delayed job takes its first position when it starts, not before
		self._add({"id": jid, "t0": self.clock() + delay / 1000.0, "dur": dur / 1000.0, "v0": v0, "v1": v1,
			"fn": apply_fn, "ease": ease, "done": done})

	def move(self, widget, x0, y0, x1, y1, dur=300, delay=0, ease=ease_out_cubic, done=None, jid=None):
		inst = getattr(widget, "instance", widget)
		if inst is None:
			return

		def apply(p):
			inst.move(ePoint(int(x0 + (x1 - x0) * p), int(y0 + (y1 - y0) * p)))
		self.value(apply, 0.0, 1.0, dur, delay, ease, done, jid)

	def slide_in(self, widgets, dx=0, dy=60, dur=380, stagger=35, ease=ease_out_cubic):
		"""Move each widget from (pos + offset) to its skin position, one after another."""
		for i, w in enumerate(widgets):
			inst = getattr(w, "instance", None)
			if inst is None:
				continue
			p = inst.position()
			x, y = p.x(), p.y()
			if not self.enabled:
				continue
			inst.move(ePoint(x + dx, y + dy))
			self.move(inst, x + dx, y + dy, x, y, dur, i * stagger, ease)

	def _tick(self):
		now = self.clock()
		keep = []
		for j in self.jobs:
			if now < j["t0"]:
				keep.append(j)
				continue
			p = min(1.0, (now - j["t0"]) / j["dur"]) if j["dur"] > 0 else 1.0
			try:
				j["fn"](j["v0"] + (j["v1"] - j["v0"]) * j["ease"](p))
			except Exception:
				p = 1.0
			if p >= 1.0:
				if j.get("done"):
					try:
						j["done"]()
					except Exception:
						pass
			else:
				keep.append(j)
		self.jobs = keep
		if not self.jobs:
			self.timer.stop()
			self.running = False

	def stop(self):
		self.timer.stop()
		self.jobs = []
		self.running = False
