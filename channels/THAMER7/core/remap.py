# -*- coding: utf-8 -*-
"""Detect broken channels and repair them everywhere: bouquets, picons, EPG, timers."""
import glob
import os
import re
import shutil
import time

from .arabic import similarity, normalize
from .lamedb import parse_ref, make_ref, key_str, ns_pos, ref_type, _read, _write

AUTO_CONFIDENCE = 0.85
MIN_CONFIDENCE = 0.6


def find_orphans(bouquets, db):
	"""Bouquet entries whose service no longer exists in lamedb."""
	out = []
	for b in bouquets:
		for i, e in enumerate(b.entries):
			if e.kind != "service":
				continue
			k = e.key
			if k and k not in db.services:
				out.append((b, i, e, k))
	return out


def remember_names(store, db):
	"""Keep name/provider/position of every known service so orphans can be identified later."""
	names = store["names"]
	for k, s in db.services.items():
		ks = key_str(k)
		v = [s.name, s.provider, s.pos, s.stype]
		if names.get(ks) != v:
			names[ks] = v
			store.touch()


VARIANT_WORDS = set(normalize(w) for w in u"""news sport sports drama kids junior plus cinema movies movie max
	action series music life quran live extra mubasher documentary hd2 اخبار الاخباريه رياضيه الرياضيه دراما
	اطفال سينما افلام مباشر الاولى الثانيه""".split())


def _variant_penalty(a, b):
	"""'Al Sharqiya News' is a different channel from 'Al Sharqiya'."""
	ta, tb = set(normalize(a).split()), set(normalize(b).split())
	extra = (ta - tb) | (tb - ta)
	return 0.6 if extra & VARIANT_WORDS else 1.0


def _score(old_name, old_prov, old_pos, old_key, svc, radio):
	if svc.is_radio != radio:
		return 0.0
	s_name = similarity(old_name, svc.name) * _variant_penalty(old_name, svc.name)
	if s_name < 0.55:
		return 0.0
	score = s_name * 0.72
	if old_pos is not None:
		score += 0.15 if svc.pos == old_pos else -0.12
	if svc.sid == old_key[0]:
		score += 0.08
	if svc.onid == old_key[2]:
		score += 0.04
	if old_prov and svc.provider and similarity(old_prov, svc.provider) > 0.8:
		score += 0.04
	return min(score, 1.0)


def build_plan(orphans, db, names_cache, community=None):
	plan = []
	seen = set()
	in_bouquets = {}
	for b, _i, _e, _k in orphans:
		in_bouquets[b.filename] = set(x for x in b.service_keys() if x)
	by_pos = {}
	for s in db.services.values():
		by_pos.setdefault(s.pos, []).append(s)
	for b, idx, e, k in orphans:
		ks = key_str(k)
		if ks in seen:
			continue
		seen.add(ks)
		info = names_cache.get(ks) or []
		old_name = info[0] if info else (e.desc or "")
		old_prov = info[1] if len(info) > 1 else ""
		old_pos = info[2] if len(info) > 2 and info[2] is not None else ns_pos(k[3])
		radio = ref_type(e.ref) in (2, 10)
		item = {"old_key": k, "old_ref": e.ref, "name": old_name, "bouquet": b.filename,
			"new_key": None, "new_ref": None, "new_name": "", "confidence": 0.0, "source": None,
			"reason": "", "insert": None}
		if not old_name:
			item["reason"] = "no-name"
			plan.append(item)
			continue
		cands = []
		pool = by_pos.get(old_pos) or []
		full = len(pool) < 3
		if full:
			pool = list(db.services.values())
		for svc in pool:
			sc = _score(old_name, old_prov, old_pos, k, svc, radio)
			if sc > 0:
				if svc.key in in_bouquets.get(b.filename, ()):
					sc -= 0.15
				cands.append((sc, svc))
		if not cands and not full:
			for svc in db.services.values():
				sc = _score(old_name, old_prov, old_pos, k, svc, radio)
				if sc > 0:
					cands.append((sc, svc))
		cands.sort(key=lambda x: -x[0])
		if cands:
			sc, svc = cands[0]
			if len(cands) > 1 and cands[1][0] > sc - 0.04 and cands[1][1].name != svc.name:
				sc *= 0.85
			item.update(new_key=svc.key, new_ref=make_ref(svc.stype, svc.key), new_name=svc.name,
				confidence=round(sc, 3), source="scan")
		if (not cands or item["confidence"] < MIN_CONFIDENCE) and community is not None:
			ch = community.lookup(old_name, fuzzy=True)
			conv = community.to_service(ch) if ch else None
			if conv:
				tp, svc = conv
				item.update(new_key=svc.key, new_ref=make_ref(svc.stype, svc.key), new_name=svc.name,
					confidence=0.9, source="community", insert=(tp, svc))
		if item["new_key"] is None:
			item["reason"] = "not-found"
		elif item["confidence"] < MIN_CONFIDENCE:
			item["reason"] = "low"
		plan.append(item)
	plan.sort(key=lambda it: -it["confidence"])
	return plan


def picon_name(ref, force_type1=False):
	f = ref.split(":")[:10]
	if len(f) < 10:
		return None
	if force_type1:
		f[2] = "1"
	return "_".join(x.upper() for x in f)


def fix_picons(mapping, picon_dirs, created_cb=None):
	"""mapping: old_ref -> new_ref. Copies picon files to the new name."""
	count = 0
	for old, new in mapping.items():
		for d in picon_dirs:
			for t1 in (False, True):
				src = os.path.join(d, picon_name(old, t1) + ".png")
				if os.path.exists(src):
					dst = os.path.join(d, picon_name(new, t1) + ".png")
					if not os.path.exists(dst):
						shutil.copy2(src, dst)
						count += 1
						if created_cb:
							created_cb(dst)
	return count


def _ref_regex(old_ref):
	f = old_ref.split(":")
	core = ":".join(re.escape(x) for x in f[3:7])
	return re.compile(r"1:0:[0-9A-Fa-f]+:" + core + r":0:0:0:?", re.I)


def epg_files(epg_dir):
	if not os.path.isdir(epg_dir):
		return []
	return sorted(glob.glob(os.path.join(epg_dir, "*.channels.xml")) + glob.glob(os.path.join(epg_dir, "*custom*.xml")))


def fix_epg(mapping, epg_dir):
	count = 0
	files = epg_files(epg_dir)
	for path in files:
		text = _read(path)
		orig = text
		for old, new in mapping.items():
			text, n = _ref_regex(old).subn(new, text)
			count += n
		if text != orig:
			_write(path, text)
	return count


def fix_timers_xml(mapping, path):
	if not os.path.exists(path):
		return 0
	text = _read(path)
	count = 0
	for old, new in mapping.items():
		text, n = _ref_regex(old).subn(new, text)
		count += n
	if count:
		_write(path, text)
	return count


def apply_plan(items, bouquets, db, store, picon_dirs=(), epg_dir=None, created_cb=None):
	"""Apply accepted plan items. Returns (mapping old_ref->new_ref, stats)."""
	stats = {"entries": 0, "inserted": 0, "picons": 0, "epg": 0, "bouquets": 0}
	key_map = {}
	for it in items:
		if not it.get("new_key"):
			continue
		if it.get("insert"):
			tp, svc = it["insert"]
			if tp.key not in db.transponders:
				db.add_transponder(tp)
			if svc.key not in db.services:
				db.add_service(svc)
				stats["inserted"] += 1
		key_map[it["old_key"]] = it
	if stats["inserted"]:
		db.save()
	ref_map = {}
	for b in bouquets:
		changed = False
		for e in b.entries:
			if e.kind != "service":
				continue
			k = e.key
			if k in key_map:
				it = key_map[k]
				svc = db.get(it["new_key"])
				new_ref = make_ref(svc.stype if svc else ref_type(e.ref), it["new_key"])
				ref_map[e.ref] = new_ref
				e.ref = new_ref
				if e.desc is not None and svc:
					e.desc = svc.name
				changed = True
				stats["entries"] += 1
		if changed:
			b.save()
			stats["bouquets"] += 1
	for it in key_map.values():
		store.migrate_key(key_str(it["old_key"]), key_str(it["new_key"]))
		store["remaps"].append({"name": it.get("name"), "old": key_str(it["old_key"]),
			"new": key_str(it["new_key"]), "src": it.get("source")})
	now = time.time()
	for r in store["remaps"][-len(key_map):] if key_map else []:
		r.setdefault("t", now)
	stats["picons"] = fix_picons(ref_map, picon_dirs, created_cb)
	if epg_dir:
		stats["epg"] = fix_epg(ref_map, epg_dir)
	store.touch()
	return ref_map, stats
