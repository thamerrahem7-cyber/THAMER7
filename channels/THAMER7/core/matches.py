# -*- coding: utf-8 -*-
"""Today's matches from the programme guide: which channel shows them and whether it is free."""
import re
import time

from .arabic import normalize
from .smart import is_event_title

VS = re.compile(u"\\s(vs\\.?|v|x|×|ضد|-|–)\\s", re.I)
REPLAY = re.compile(u"(إعادة|اعادة|ملخص|أهداف|اهداف|replay|highlights|rerun|best of|studio|استوديو|تحليل|برنامج)", re.I)
SPORTS_WORDS = (u"football", u"soccer", u"كرة", u"كره", u"الدوري", u"دوري", u"كأس", u"كاس", u"league", u"cup", u"liga",
	u"serie a", u"bundesliga", u"premier", u"champions", u"أبطال", u"ابطال", u"nba", u"tennis", u"تنس", u"ufc", u"f1",
	u"فورمولا", u"moto", u"مصارعة", u"wwe", u"basket", u"سلة")


def is_match(title, sports_channel=True):
	"""A live game: "Team A vs Team B", "الهلال ضد النصر", a cup/league fixture... but not replays or studio shows."""
	t = (title or u"").strip()
	if not t or REPLAY.search(t):
		return False
	m = VS.search(u" " + t + u" ")
	if m:
		sep = m.group(1)
		left, right = (u" " + t + u" ")[:m.start()].strip(), (u" " + t + u" ")[m.end():].strip()
		if left and right and len(left.split()) <= 6 and len(right.split()) <= 6:
			if sep not in (u"-", u"–") or sports_channel:
				return True
	if sports_channel and is_event_title(t):
		return True
	n = normalize(t)
	return sports_channel and any(normalize(w) in n for w in SPORTS_WORDS)


def build(rows, now=None, hours=24):
	"""rows: [{ref, key, channel, begin, dur, title, fta, pos}] -> grouped matches sorted by start.
	Each match: {title, begin, dur, live, channels: [{ref, channel, fta, pos}], free}"""
	now = now or time.time()
	groups = {}
	for r in rows:
		if r["begin"] + r["dur"] < now or r["begin"] > now + hours * 3600:
			continue
		if not is_match(r["title"], r.get("sports", True)):
			continue
		key = (normalize(r["title"])[:40], int(r["begin"] // 900))
		g = groups.get(key)
		if g is None:
			g = groups[key] = {"title": r["title"], "begin": r["begin"], "dur": r["dur"], "channels": []}
		if not any(c["ref"] == r["ref"] for c in g["channels"]):
			g["channels"].append({"ref": r["ref"], "channel": r["channel"], "fta": r.get("fta", False), "pos": r.get("pos")})
	out = []
	for g in groups.values():
		g["channels"].sort(key=lambda c: (not c["fta"], c["channel"].lower()))
		g["free"] = any(c["fta"] for c in g["channels"])
		g["live"] = g["begin"] <= now <= g["begin"] + g["dur"]
		out.append(g)
	out.sort(key=lambda g: (not g["live"], g["begin"]))
	return out
