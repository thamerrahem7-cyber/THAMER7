# -*- coding: utf-8 -*-
"""Smart bouquet ordering with recipes, locks, markers and a preview diff."""
from .bouquets import Entry, make_marker, T7_MARKER_BASE
from .classifier import CATEGORY_CODES, COUNTRY_CODES, category_label, country_label, lang_label
from .lamedb import key_str, sat_name

PRESETS = {
	"sat_cat": {"levels": ["sat", "category"], "markers": "all"},
	"country_cat": {"levels": ["country", "category"], "markers": "top"},
	"cat_only": {"levels": ["category"], "markers": "top"},
	"sports_first": {"sections": [{"category": "sports"}, {"rest": True, "levels": ["sat", "category"]}],
		"markers": "top"},
	"mixed": {"sections": [{"category": "sports"}, {"country": "$first"}, {"rest": True, "levels": ["category"]}],
		"markers": "top"},
	"popular": {"levels": [], "inner": "popular", "markers": "none"},
}

PRESET_LABELS = {
	"sat_cat": (u"حسب القمر ثم النوع", "By satellite, then type"),
	"country_cat": (u"حسب الدولة ثم النوع", "By country, then type"),
	"cat_only": (u"حسب النوع فقط", "By type only"),
	"sports_first": (u"الرياضة أولاً من كل الأقمار", "Sports first from all satellites"),
	"mixed": (u"مختلط: الرياضة ثم دولتك ثم الباقي", "Mixed: sports, your country, rest"),
	"popular": (u"حسب الأكثر مشاهدة", "Most watched first"),
}

DEFAULT_COUNTRY_ORDER = ["IQ", "SA", "AE", "KW", "QA", "BH", "OM", "EG", "JO", "SY", "LB", "PS", "YE",
	"LY", "TN", "DZ", "MA", "SD", "INT", "TR", "IR"]


class Item(object):
	__slots__ = ("entry", "idx", "name", "tags", "pos", "keystr", "watch", "marker")


def _order_index(value, order):
	try:
		return order.index(value)
	except ValueError:
		return len(order) + 1


def _level_value(item, level, recipe):
	t = item.tags
	if t is None:
		return None, 10 ** 6
	if level == "category":
		return t.category, _order_index(t.category, recipe.get("category_order") or CATEGORY_CODES)
	if level == "country":
		return t.country, _order_index(t.country, recipe.get("country_order") or DEFAULT_COUNTRY_ORDER)
	if level == "sat":
		order = recipe.get("sat_order") or []
		return item.pos, _order_index(item.pos, order) if order else recipe["_satrank"].get(item.pos, 999)
	if level == "lang":
		order = recipe.get("lang_order") or ["ar", "ku", "tk", "en", "tr", "fa"]
		return t.lang, _order_index(t.lang, order)
	if level == "hd":
		return bool(t.hd), 0 if t.hd else 1
	return None, 0


def _label(level, value, lang):
	if level == "category":
		return category_label(value, lang)
	if level == "country":
		return country_label(value, lang)
	if level == "sat":
		return sat_name(value, lang)
	if level == "lang":
		return lang_label(value, lang)
	if level == "hd":
		return "HD" if value else "SD"
	return u"%s" % value


def _match_section(item, sec):
	if sec.get("rest"):
		return True
	if item.marker:
		return False
	t = item.tags
	for field in ("category", "country", "lang"):
		if field in sec and getattr(t, field) != sec[field]:
			return False
	if "sat" in sec and item.pos != sec["sat"]:
		return False
	if sec.get("sats") and item.pos not in sec["sats"]:
		return False
	if "hd" in sec and bool(t.hd) != bool(sec["hd"]):
		return False
	return True


def _section_label(sec, lang):
	parts = []
	if "category" in sec:
		parts.append(category_label(sec["category"], lang))
	if "country" in sec:
		parts.append(country_label(sec["country"], lang))
	if "lang" in sec:
		parts.append(lang_label(sec["lang"], lang))
	if "sat" in sec:
		parts.append(sat_name(sec["sat"], lang))
	if sec.get("rest"):
		parts.append(u"باقي القنوات" if lang == "ar" else "Other channels")
	return u" · ".join(parts)


def _inner_sort(items, recipe):
	mode = recipe.get("inner", "original")
	if mode == "name":
		items.sort(key=lambda it: it.name.lower())
	elif mode == "popular":
		items.sort(key=lambda it: (-it.watch, it.idx))
	else:
		items.sort(key=lambda it: it.idx)
	return items


def _group(items, levels, recipe, lang, path, depth, out, mode):
	"""Recursive grouping. Appends ('marker', text) or ('item', it) to out.

	mode: none = no markers, top = one marker per first-level group,
	all = one marker per final group labelled with the full path."""
	if not levels:
		for it in _inner_sort(items, recipe):
			out.append(("item", it))
		return
	level = levels[0]
	groups = {}
	order = {}
	for it in items:
		v, rank = _level_value(it, level, recipe)
		groups.setdefault(v, []).append(it)
		order[v] = (rank, min(order.get(v, (0, 10 ** 9))[1], it.idx))
	for v in sorted(groups, key=lambda x: order[x]):
		newpath = path + [_label(level, v, lang)]
		if mode == "top" and depth == 0:
			out.append(("marker", newpath[-1]))
		elif mode == "all" and len(levels) == 1:
			out.append(("marker", u" · ".join(newpath)))
		_group(groups[v], levels[1:], recipe, lang, newpath, depth + 1, out, mode)


class SortResult(object):
	def __init__(self):
		self.entries = []
		self.hidden = []
		self.moved = []  # (name, old_pos, new_pos)
		self.removed_markers = 0
		self.added_markers = 0
		self.locked = 0
		self.front = []   # names of the channels placed at the front by "X first" sections

	@property
	def changed(self):
		return bool(self.moved or self.hidden or self.removed_markers or self.added_markers)


def sort_bouquet(bouquet, db, classifier, recipe, locks=(), watch=None, lang="ar"):
	recipe = dict(recipe)
	if "preset" in recipe and recipe["preset"] in PRESETS:
		base = dict(PRESETS[recipe["preset"]])
		base.update({k: v for k, v in recipe.items() if k != "preset"})
		recipe = base
	watch = watch or {}
	markers_mode = recipe.get("markers", "top")
	hide = set(recipe.get("hide", []))
	res = SortResult()

	kept = []          # entries that participate (after dropping markers)
	for e in bouquet.entries:
		if e.kind == "marker":
			if e.is_t7_marker or markers_mode != "none":
				res.removed_markers += 1
				continue
		kept.append(e)

	locks = set(locks)
	fixed = {}          # position -> entry (locked or non-sortable)
	items = []
	for idx, e in enumerate(kept):
		ks = key_str(e.key) if e.kind == "service" and e.key else None
		if e.kind == "marker" and recipe.get("markers_flow"):
			it = Item()
			it.entry, it.idx, it.name, it.tags, it.pos, it.keystr, it.watch, it.marker = e, idx, e.marker_text, None, None, None, -1, True
			items.append(it)
			continue
		if e.kind in ("other", "bouquet", "marker") or (ks and ks in locks):
			fixed[idx] = e
			if ks and ks in locks:
				res.locked += 1
			continue
		it = Item()
		it.entry, it.idx, it.marker = e, idx, False
		svc = db.get(e.key) if e.kind == "service" else None
		if svc:
			it.name, it.pos = svc.name, svc.pos
			it.tags = classifier.classify(svc.name, svc.provider, svc.stype, e.key)
		else:
			it.name = e.desc or e.iptv_name or u""
			it.pos = None
			it.tags = classifier.classify(it.name, "", 1, None)
		it.keystr = ks
		it.watch = watch.get(ks, {}).get("t", 0) if ks else 0
		if it.tags.category in hide:
			res.hidden.append(e)
			continue
		items.append(it)

	satrank = {}
	cnt = {}
	for it in items:
		cnt[it.pos] = cnt.get(it.pos, 0) + 1
	for r, p in enumerate(sorted(cnt, key=lambda p: (-cnt[p], p is None, p))):
		satrank[p] = r
	recipe["_satrank"] = satrank

	out = []
	if recipe.get("sections"):
		remaining = list(items)
		for sec in recipe["sections"]:
			sec = dict(sec)
			if sec.get("country") == "$first":
				sec["country"] = (recipe.get("country_order") or DEFAULT_COUNTRY_ORDER)[0]
			taken = [it for it in remaining if _match_section(it, sec)]
			if not taken:
				continue
			remaining = [it for it in remaining if it not in taken]
			if not sec.get("rest"):
				res.front.extend(it.name for it in _inner_sort(list(taken), recipe))
			lv = sec.get("levels", [])
			if sec.get("rest") and lv:
				_group(taken, lv, recipe, lang, [], 0, out, markers_mode)
			else:
				if markers_mode != "none":
					out.append(("marker", _section_label(sec, lang)))
				_group(taken, lv, recipe, lang, [], 1, out, "none")
	else:
		_group(items, recipe.get("levels", []), recipe, lang, [], 0, out, markers_mode)

	seq = []
	mnum = T7_MARKER_BASE
	for kind, v in out:
		if kind == "marker":
			seq.append(make_marker(mnum, v))
			mnum += 1
			res.added_markers += 1
		else:
			seq.append(v.entry)

	total = len(seq) + len(fixed)
	final = [None] * total
	for pos, e in fixed.items():
		final[min(pos, total - 1)] = e
	# collisions when clamped: fall back to appending
	placed = set(id(e) for e in final if e is not None)
	for e in fixed.values():
		if id(e) not in placed:
			seq.append(e)
	it_seq = iter(seq)
	for i in range(total):
		if final[i] is None:
			final[i] = next(it_seq, None)
	final.extend(list(it_seq))
	res.entries = [e for e in final if e is not None]

	old_pos = {}
	n = 0
	for e in bouquet.entries:
		if e.kind in ("service", "iptv"):
			old_pos[id(e)] = n
			n += 1
	n = 0
	names = dict((id(it.entry), it.name) for it in items)
	for e in res.entries:
		if e.kind in ("service", "iptv"):
			op = old_pos.get(id(e))
			if op is not None and op != n:
				res.moved.append((names.get(id(e), e.desc or u""), op + 1, n + 1))
			n += 1
	return res


def reorder_to(bouquet, keystr_order):
	"""Restore a remembered order (used when a season ends). Unknown entries keep relative order at the end."""
	rank = dict((k, i) for i, k in enumerate(keystr_order))
	big = len(rank) + 1

	def k(pair):
		i, e = pair
		ks = key_str(e.key) if e.kind == "service" and e.key else None
		return (rank.get(ks, big), i)
	entries = [e for e in bouquet.entries if not e.is_t7_marker]
	bouquet.entries = [e for _i, e in sorted(enumerate(entries), key=k)]
	return bouquet
