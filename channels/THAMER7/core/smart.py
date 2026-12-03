# -*- coding: utf-8 -*-
"""Viewing habits, 'Now for you' bouquet, seasons (Ramadan, tournaments) and today's events."""
import math
import time

from .arabic import normalize

EVENT_WORDS = [u"مباراه", u"مباراة", u"ضد", u"نهائي", u"كاس", u"كأس", u"دوري", u"كلاسيكو", u"ديربي",
	u"مباشر", u"vs", u"v", u"final", u"cup", u"league", u"derby", u"clasico", u"live"]


# ---------- viewing habits ----------
def add_watch(store, keystr, name, seconds, ts=None):
	if seconds < 10 or not keystr:
		return
	seconds = min(seconds, 6 * 3600)
	ts = ts or time.time()
	w = store["watch"].setdefault(keystr, {"t": 0, "h": [0] * 24, "n": name})
	w["t"] = w.get("t", 0) + seconds
	w["n"] = name or w.get("n", "")
	h = time.localtime(ts - seconds / 2.0).tm_hour
	hours = w.setdefault("h", [0] * 24)
	hours[h] = round(hours[h] + seconds / 60.0, 1)
	store.touch()


def now_for_you(store, hour=None, limit=20, exclude=()):
	"""Rank channels for the current hour from the user's own habits."""
	hour = time.localtime().tm_hour if hour is None else hour
	scored = []
	for ks, w in store["watch"].items():
		if ks in exclude:
			continue
		h = w.get("h") or [0] * 24
		near = h[hour] + 0.5 * (h[(hour - 1) % 24] + h[(hour + 1) % 24])
		total_min = w.get("t", 0) / 60.0
		score = near * 3 + math.log(1 + total_min)
		if score > 0.5:
			scored.append((score, ks, w.get("n", "")))
	scored.sort(reverse=True)
	return scored[:limit]


def top_watched(store, limit=10):
	items = sorted(store["watch"].items(), key=lambda kv: -kv[1].get("t", 0))[:limit]
	return [(ks, w.get("n", ""), w.get("t", 0)) for ks, w in items]


def peak_hour(store):
	tot = [0.0] * 24
	for w in store["watch"].values():
		for i, v in enumerate(w.get("h") or []):
			tot[i] += v
	return max(range(24), key=lambda i: tot[i]) if any(tot) else None


# ---------- Hijri calendar (tabular; may differ by a day from moon sighting) ----------
def _greg_to_jd(y, m, d):
	if m <= 2:
		y -= 1
		m += 12
	a = y // 100
	b = 2 - a + a // 4
	return int(365.25 * (y + 4716)) + int(30.6001 * (m + 1)) + d + b - 1524.5


def _islamic_to_jd(y, m, d):
	return d + math.ceil(29.5 * (m - 1)) + (y - 1) * 354 + (3 + 11 * y) // 30 + 1948439.5 - 1


def to_hijri(y, m, d):
	jd = math.floor(_greg_to_jd(y, m, d)) + 0.5
	hy = int((30 * (jd - 1948439.5) + 10646) // 10631)
	hm = int(min(12, math.ceil((jd - (29 + _islamic_to_jd(hy, 1, 1))) / 29.5) + 1))
	hd = int(jd - _islamic_to_jd(hy, hm, 1) + 1)
	return hy, hm, hd


def is_ramadan(ts=None):
	t = time.localtime(ts or time.time())
	return to_hijri(t.tm_year, t.tm_mon, t.tm_mday)[1] == 9


def active_season(events=(), ts=None, ramadan_enabled=True):
	"""Returns (code, label, boost_category) or None."""
	ts = ts or time.time()
	if ramadan_enabled and is_ramadan(ts):
		return ("ramadan", u"رمضان", "series")
	today = time.strftime("%Y-%m-%d", time.localtime(ts))
	for ev in events or ():
		try:
			if ev["start"] <= today <= ev["end"]:
				return ("event:" + ev.get("name", "?"), ev.get("name", ""), ev.get("boost", "sports"))
		except (KeyError, TypeError):
			continue
	return None


# ---------- today's events from EPG ----------
def is_event_title(title):
	n = u" " + normalize(title) + u" "
	for w in EVENT_WORDS:
		wn = normalize(w)
		if not wn:
			continue
		if len(wn) <= 2:
			if (u" " + wn + u" ") in n:
				return True
		elif wn in n:
			return True
	return False


def pick_events(epg_rows, now=None, hours=6):
	"""epg_rows: [(keystr, channel_name, begin_ts, duration_s, title)] -> sorted list of matches."""
	now = now or time.time()
	out = []
	for ks, ch, begin, dur, title in epg_rows:
		if begin + dur < now or begin > now + hours * 3600:
			continue
		if is_event_title(title):
			out.append({"key": ks, "channel": ch, "begin": begin, "dur": dur, "title": title,
				"live": begin <= now <= begin + dur})
	out.sort(key=lambda e: (not e["live"], e["begin"]))
	return out
