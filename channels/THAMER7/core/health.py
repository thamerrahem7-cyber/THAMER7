# -*- coding: utf-8 -*-
"""Bouquet health: dead channels, duplicates, HD upgrades, new channels, stability, score."""
import time

from .arabic import normalize, is_hd, digits_of
from .lamedb import key_str, make_ref
from .remap import find_orphans

DEAD_FAILS = 3
DEAD_DAYS = 30


def _base_name(name):
	n = normalize(name)
	return n


def dead_channels(bouquets, db, store):
	"""Entries that are orphans, or fail repeatedly and haven't worked in DEAD_DAYS."""
	now = time.time()
	out = []
	orphan_keys = set(k for _b, _i, _e, k in find_orphans(bouquets, db))
	fails = store["fails"]
	verified = store["verified"]
	for b in bouquets:
		for e in b.entries:
			if e.kind != "service" or not e.key:
				continue
			ks = key_str(e.key)
			svc = db.get(e.key)
			name = svc.name if svc else (store["names"].get(ks, [e.desc or ks])[0])
			if e.key in orphan_keys:
				out.append({"bouquet": b.filename, "key": ks, "ref": e.ref, "name": name, "why": "missing",
					"last_ok": verified.get(ks)})
				continue
			f = fails.get(ks)
			if f and f.get("c", 0) >= DEAD_FAILS:
				last_ok = verified.get(ks) or f.get("ok") or 0
				if now - last_ok > DEAD_DAYS * 86400:
					out.append({"bouquet": b.filename, "key": ks, "ref": e.ref, "name": name, "why": "fails",
						"last_ok": last_ok or None, "fails": f.get("c")})
	return out


def duplicates(bouquet, db, store):
	"""Groups of the same channel inside one bouquet; first item is the recommended keeper."""
	groups = {}
	for e in bouquet.entries:
		if e.kind != "service" or not e.key:
			continue
		svc = db.get(e.key)
		if not svc:
			continue
		base = _base_name(svc.name)
		if not base:
			continue
		groups.setdefault(base, []).append((e, svc))
	out = []
	sig = store["signal"]
	for base, members in groups.items():
		if len(members) < 2:
			continue

		def rank(m):
			e, svc = m
			hd = is_hd(svc.name) or svc.stype in (0x19, 0x1F, 0x11)
			tp = sig.get(key_str(svc.tp_key), {})
			days = tp.get("days", {})
			snr = (sum(v[0] for v in days.values()) / max(1, sum(v[1] for v in days.values()))) if days else 0
			return (0 if hd else 1, 0 if svc.fta else 1, -snr)
		members.sort(key=rank)
		out.append({"name": members[0][1].name, "keep": members[0][0].ref,
			"drop": [(e.ref, svc.name, svc.pos) for e, svc in members[1:]]})
	return out


def hd_upgrades(bouquet, db):
	"""SD channels in the bouquet that have an HD twin in lamedb that isn't in the bouquet."""
	present = set(k for k in bouquet.service_keys() if k)
	hd_index = {}
	for svc in db.services.values():
		if svc.is_radio:
			continue
		if is_hd(svc.name) or svc.stype in (0x19, 0x1F, 0x11):
			hd_index.setdefault(_base_name(svc.name), []).append(svc)
	out = []
	for e in bouquet.entries:
		if e.kind != "service" or not e.key:
			continue
		svc = db.get(e.key)
		if not svc or is_hd(svc.name) or svc.stype in (0x19, 0x1F, 0x11):
			continue
		for cand in hd_index.get(_base_name(svc.name), []):
			if cand.key not in present and digits_of(normalize(cand.name)) == digits_of(normalize(svc.name)):
				out.append({"sd_ref": e.ref, "sd_name": svc.name, "hd_ref": make_ref(cand.stype, cand.key),
					"hd_name": cand.name, "pos": cand.pos})
				break
	return out


def new_channels(db, store, classifier, countries=(), categories=(), first_run_silent=True):
	"""Services that appeared since the last check and match the user's interests."""
	seen = set(store["seen"])
	cur = set(key_str(k) for k in db.services)
	fresh = cur - seen if seen else set()
	store["seen"] = sorted(cur)
	store.touch()
	if not seen and first_run_silent:
		return []
	notified = set(store["notified"])
	out = []
	for ks in fresh:
		if ks in notified:
			continue
		k = tuple(int(x, 16) for x in ks.split(":"))
		svc = db.get(k)
		if not svc or svc.is_radio or not svc.name.strip() or svc.name.strip() == ".":
			continue
		t = classifier.classify(svc.name, svc.provider, svc.stype, k)
		if (countries and t.country in countries) or (categories and t.category in categories):
			out.append({"key": ks, "ref": make_ref(svc.stype, k), "name": svc.name, "country": t.country,
				"category": t.category, "pos": svc.pos, "fta": svc.fta})
			store["notified"].append(ks)
	return out


def stability(store, name):
	"""How many times a channel moved in the last 365 days."""
	cutoff = time.time() - 365 * 86400
	n = normalize(name)
	return sum(1 for r in store["remaps"] if r.get("t", 0) >= cutoff and normalize(r.get("name") or "") == n)


def unstable_channels(store, min_moves=2):
	cutoff = time.time() - 365 * 86400
	cnt = {}
	for r in store["remaps"]:
		if r.get("t", 0) >= cutoff and r.get("name"):
			cnt[r["name"]] = cnt.get(r["name"], 0) + 1
	return sorted([(n, c) for n, c in cnt.items() if c >= min_moves], key=lambda x: -x[1])


def health_report(bouquets, db, store):
	orphans = find_orphans(bouquets, db)
	dead = [d for d in dead_channels(bouquets, db, store) if d["why"] == "fails"]
	dups = 0
	total = 0
	for b in bouquets:
		dups += sum(len(g["drop"]) for g in duplicates(b, db, store))
		total += sum(1 for e in b.entries if e.kind == "service")
	broken = len(set(k for _b, _i, _e, k in orphans))
	if total == 0:
		score = 100
	else:
		penalty = (broken * 6 + len(dead) * 3 + dups * 1) * 100.0 / max(total, 40)
		score = max(0, min(100, int(round(100 - penalty))))
	return {"score": score, "total": total, "broken": broken, "dead": len(dead), "duplicates": dups,
		"bouquets": len(bouquets)}
