# -*- coding: utf-8 -*-
"""THAMER 7 engine: one object used by the receiver UI, the background monitor and the web panel."""
import os
import re
import time

from . import paths
from .backup import Backups
from .bouquets import load_all, Bouquet, Entry, ensure_in_index, make_marker, T7_MARKER_BASE
from .classifier import Classifier, category_label
from .community import CommunityDB, build_report
from .health import (health_report, dead_channels, duplicates, hd_upgrades, new_channels,
	unstable_channels)
from .lamedb import LameDB, key_str, parse_ref, make_ref, sat_name
from .remap import find_orphans, build_plan, apply_plan, remember_names, epg_files, AUTO_CONFIDENCE
from .signal import analyze, record as record_signal, by_satellite
from .smart import add_watch, now_for_you, active_season, pick_events, top_watched, peak_hour
from .sorter import sort_bouquet, reorder_to, PRESETS
from .store import Store
from . import nlcmd, sync
from .i18n import _, lang

NOW_FILE = "userbouquet.thamer7_now.tv"
HIDDEN_FILE = "userbouquet.thamer7_hidden.tv"

DEFAULT_SETTINGS = {
	"auto_fix": True, "notify_new": True, "countries": ["IQ"], "interest_categories": [],
	"community_url": "", "report": False, "report_url": "", "now_bouquet": True, "seasonal": True,
	"events": True, "keep": 15, "main_bouquet": "",
	"output": "inplace",            # "new": sorting/cleaning goes to a THAMER 7 copy, the original stays untouched
	"output_name": u"مرتبة - THAMER 7",
}
COPY_PREFIX = "userbouquet.thamer7_sorted_"

_TEST_RE = re.compile(u"(^|[^a-z])(test|testing|tst|demo|dummy|feed)([^a-z]|$)|تجرب|تجريبي|اختبار|بث تجريبي|"
	u"^(service|sid|ch|channel|unknown|n/?a)[ _-]*\\d*$|^[\\d\\s._-]*$", re.I)


def is_test_name(name):
	"""Test / placeholder channel names: "TEST", "Test 1", "بث تجريبي", "Service 12", "1234", ".", empty."""
	n = (name or u"").strip()
	return not n or n in (u".", u"?", u"-") or bool(_TEST_RE.search(n))


class Hooks(object):
	"""Replaced by the Enigma2 layer; the defaults make the engine usable in tests."""

	def reload(self):
		pass

	def fix_timers(self, ref_map):
		from .remap import fix_timers_xml
		return fix_timers_xml(ref_map, os.path.join(paths.etc_dir(), "timers.xml"))

	def notify(self, text):
		pass

	def service_name(self, ref):
		return None

	def report(self, url, payload):
		pass


class Engine(object):
	def __init__(self, etc=None, data=None, settings=None, hooks=None):
		self.etc = etc or paths.etc_dir()
		self.data = data or paths.data_dir()
		self.settings = dict(DEFAULT_SETTINGS)
		self.settings.update(settings or {})
		self.hooks = hooks or Hooks()
		self.store = Store(os.path.join(self.data, "state.json"))
		self.backups = Backups(self.etc, self.data, int(self.settings.get("keep", 15)))
		self.community_path = os.path.join(self.data, "community.json")
		self.community = CommunityDB.from_file(self.community_path)
		self.db = None
		self.tv = []
		self.radio = []
		self.reload_data()

	# ---------------- data ----------------
	def _signature(self):
		sig = []
		try:
			names = sorted(os.listdir(self.etc))
		except OSError:
			names = []
		for fn in names:
			if fn in ("lamedb", "lamedb5", "bouquets.tv", "bouquets.radio") or fn.startswith("userbouquet."):
				try:
					st = os.stat(os.path.join(self.etc, fn))
					sig.append((fn, getattr(st, "st_mtime_ns", int(st.st_mtime * 1e9)), st.st_size))
				except OSError:
					pass
		return tuple(sig)

	def reload_data(self, force=False):
		"""Re-read lamedb and bouquets, but only when one of the files changed."""
		sig = self._signature()
		if not force and self.db is not None and sig == getattr(self, "_sig", None):
			return False
		self._sig = sig
		self._picons = None
		self.db = LameDB.load(self.etc)
		self.tv = load_all(self.etc, "tv")
		self.radio = load_all(self.etc, "radio")
		self.classifier = Classifier(self.community, self.store["langs"], self.store["overrides"])
		self._health = None
		if self.db.services:
			remember_names(self.store, self.db)
		return True

	def stamp(self):
		return (getattr(self, "_sig", None), self.store.rev)

	def set_community(self, cdb):
		self.community = cdb
		self.classifier = Classifier(self.community, self.store["langs"], self.store["overrides"])
		self._health = None

	@property
	def all_bouquets(self):
		return self.tv + self.radio

	def user_bouquets(self):
		return [b for b in self.tv if not b.filename.startswith("userbouquet.thamer7_")]

	def bouquet(self, filename):
		for b in self.all_bouquets:
			if b.filename == filename:
				return b
		return None

	def main_bouquet(self):
		mb = self.settings.get("main_bouquet")
		b = self.bouquet(mb) if mb else None
		if b:
			return b
		ub = self.user_bouquets()
		return ub[0] if ub else None

	def name_of(self, entry):
		if entry.kind == "service":
			svc = self.db.get(entry.key) if entry.key else None
			if svc:
				return svc.name
			info = self.store["names"].get(key_str(entry.key)) if entry.key else None
			name = (info[0] if info else None) or entry.desc
			return name or self.hooks.service_name(entry.ref) or u"?"
		if entry.kind == "marker":
			return entry.marker_text
		if entry.kind == "iptv":
			return entry.iptv_name or self.hooks.service_name(entry.ref) or u""
		return entry.desc or self.hooks.service_name(entry.ref) or u""

	# ---------------- channel logos (picons)
	def _picon_index(self):
		idx = getattr(self, "_picons", None)
		if idx is None:
			idx = {}
			for d in paths.picon_dirs():
				try:
					for fn in os.listdir(d):
						if fn.endswith(".png"):
							idx.setdefault(fn[:-4].lower(), os.path.join(d, fn))
				except OSError:
					pass
			self._picons = idx
		return idx

	def picon_for(self, entry, name=None):
		"""Path of the channel's picon on the receiver (by service reference, then by name), or None."""
		idx = self._picon_index()
		if not idx or not entry.ref:
			return None
		from .remap import picon_name
		for t1 in (False, True):
			pn = picon_name(entry.ref, t1)
			if pn and pn.lower() in idx:
				return idx[pn.lower()]
		nm = name or self.name_of(entry)
		if nm:
			snp = nm.lower().replace("&", "and").replace("+", "plus").replace("*", "star")
			snp = "".join(c for c in snp if c.isalnum() and ord(c) < 128)
			if snp and snp in idx:
				return idx[snp]
		return None

	def tags_of(self, entry):
		"""(category, country, lang, hd, position) for a bouquet entry."""
		if entry.kind == "service" and entry.key:
			svc = self.db.get(entry.key)
			if svc:
				t = self.classifier.classify(svc.name, svc.provider, svc.stype, entry.key)
				return t, svc.pos
		t = self.classifier.classify(self.name_of(entry), "", 1, None)
		return t, None

	def _finish(self, action, summary, sid, details=None):
		self.store.save(force=True)
		self.backups.log(action, summary, sid, details)
		self.hooks.reload()
		self.reload_data(force=True)

	# ---------------- health ----------------
	def health(self):
		st = self.stamp()
		cached = getattr(self, "_health", None)
		if cached and cached[0] == st:
			return cached[1]
		h = health_report(self.all_bouquets, self.db, self.store)
		self._health = (st, h)
		return h

	# ---------------- repair ----------------
	def repair_plan(self):
		orphans = find_orphans(self.active_bouquets(), self.db)
		return build_plan(orphans, self.db, self.store["names"], self.community)

	def sink_refs(self, by_bouquet, label=None):
		"""Move the given channels to the end of their bouquets. by_bouquet: {filename: set(refs)}."""
		if not by_bouquet:
			return 0
		sid = self.backups.snapshot(label or _("q_sink"))
		n = 0
		for fn, refs in by_bouquet.items():
			b = self.bouquet(self.target(fn))
			if not b:
				continue
			bad = [e for e in b.entries if e.ref in refs]
			n += len(bad)
			b.entries = [e for e in b.entries if e.ref not in refs] + bad
			b.save()
		self._finish("sort", (label or _("q_sink")) + u" · %d" % n, sid)
		return n

	def snapshot_before_scan(self):
		sid = self.backups.snapshot(_("k_scan"), epg_files(paths.epgimport_dir()))
		self.store["last"]["prescan"] = sid
		self.store.save(force=True)
		return sid

	def apply_repair(self, items, label=None):
		items = [it for it in items if it.get("new_key")]
		if not items:
			return None
		sid = self.backups.snapshot(label or _("repair_title"), epg_files(paths.epgimport_dir()))
		ref_map, stats = apply_plan(items, self.all_bouquets, self.db, self.store, paths.picon_dirs(),
			paths.epgimport_dir(), lambda p: self.backups.add_created(sid, p))
		try:
			stats["timers"] = self.hooks.fix_timers(ref_map) or 0
		except Exception:
			stats["timers"] = 0
		stats["fixed"] = len(items)
		self._maybe_report(items)
		names = [it.get("name") for it in items][:30]
		self._finish("repair", _("repair_done", stats["fixed"], stats["entries"], stats["picons"], stats["epg"],
			stats["timers"]), sid, {"channels": names})
		return stats

	def auto_repair(self):
		if not self.settings.get("auto_fix"):
			return None
		plan = self.repair_plan()
		sure = [it for it in plan if it.get("new_key") and it["confidence"] >= AUTO_CONFIDENCE]
		if not sure:
			return None
		return self.apply_repair(sure, _("n_autofixed", len(sure)))

	def _maybe_report(self, items):
		if not (self.settings.get("report") and self.settings.get("report_url")):
			return
		scan_items = [it for it in items if it.get("source") == "scan"]
		if not scan_items:
			return
		payload = build_report(self.store["install_id"], scan_items, self.db)
		try:
			self.hooks.report(self.settings["report_url"], payload)
		except Exception:
			pass

	# ---------------- sort ----------------
	def presets(self):
		return list(PRESETS.keys())

	def sort_preview(self, filename, recipe):
		b = self.bouquet(filename)
		if not b:
			return None
		r = dict(recipe)
		if not r.get("country_order"):
			saved = self.store.data.get("country_order")
			r["country_order"] = saved or _country_order(self.settings.get("countries"))
		return sort_bouquet(b, self.db, self.classifier, r, self.store.locks_for(filename), self.store["watch"], lang())

	# ---------------- "save to a new bouquet" mode
	def is_copy(self, filename):
		return bool(filename) and filename.startswith(COPY_PREFIX)

	def copy_of(self, filename):
		"""Filename of the THAMER 7 copy of a bouquet (whether it exists yet or not)."""
		base = filename[len("userbouquet."):] if filename.startswith("userbouquet.") else filename
		base = base.rsplit(".", 1)[0]
		slug = "".join(c if c.isalnum() or c in "_-" else "_" for c in base)[:40] or "list"
		return COPY_PREFIX + slug + ".tv"

	def source_of(self, copy_filename):
		return self.store.data.get("copies", {}).get(copy_filename)

	def _make_copy(self, filename, refresh=False):
		src = self.bouquet(filename)
		target = self.copy_of(filename)
		if self.bouquet(target) is not None and not refresh:
			return target
		if src is None:
			return filename
		name = self.settings.get("output_name") or DEFAULT_SETTINGS["output_name"]
		main = self.main_bouquet()
		if main is not None and main.filename != filename:
			name = u"%s - %s" % (name, src.display_name())
		path = os.path.join(self.etc, target)
		Bouquet(target, name + u" (TV)", [e.clone() for e in src.entries], path).save(path)
		ensure_in_index(self.etc, target, top=True)
		copies = self.store.data.setdefault("copies", {})
		copies[target] = filename
		for ks in self.store.locks_for(filename):
			self.store.set_lock(target, ks, True)
		self.store.save(force=True)
		self.hooks.reload()
		self.reload_data(force=True)
		return target

	def target(self, filename):
		"""Where an edit of this bouquet is written: itself, or its copy in "new bouquet" mode."""
		if self.settings.get("output") != "new" or not filename or self.is_copy(filename) or \
				filename.startswith("userbouquet.thamer7_"):
			return filename
		return self._make_copy(filename)

	def refresh_copy(self, copy_filename):
		"""Rebuild a copy from its original bouquet (keeps its locks)."""
		src = self.source_of(copy_filename)
		if not src or self.bouquet(src) is None:
			return False
		sid = self.backups.snapshot(_("refresh_copy"))
		self._make_copy(src, refresh=True)
		self._finish("sort", _("refresh_copy"), sid)
		return True

	def apply_sort(self, filename, result, label=None):
		"""Writes the sorted order. Returns the filename that was written (the copy in "new" mode)."""
		if self.bouquet(filename) is None or result is None:
			return False
		sid = self.backups.snapshot(label or _("sort_title"))
		filename = self.target(filename)
		b = self.bouquet(filename)
		b.entries = result.entries
		b.save()
		if result.hidden:
			self._add_to_hidden(result.hidden)
		self._finish("sort", (label or _("sort_title")) + u" · " + b.display_name(), sid,
			{"moved": len(result.moved), "hidden": len(result.hidden)})
		return filename

	def _add_to_hidden(self, entries):
		path = os.path.join(self.etc, HIDDEN_FILE)
		hb = Bouquet.load(path) if os.path.exists(path) else Bouquet(HIDDEN_FILE, u"THAMER7 - مخفية", [], path)
		have = set(e.ref for e in hb.entries)
		for e in entries:
			if e.ref not in have:
				hb.entries.append(e.clone())
		hb.save(path)
		ensure_in_index(self.etc, HIDDEN_FILE, top=False)

	# ---------------- one-press sorting
	def counts(self, filename):
		"""How many channels of each country / type / satellite the bouquet has."""
		key = (filename, self.stamp())
		if getattr(self, "_counts", (None,))[0] == key:
			return self._counts[1]
		b = self.bouquet(filename)
		out = {"country": {}, "category": {}, "sat": {}}
		for e in (b.entries if b else []):
			if e.kind not in ("service", "iptv"):
				continue
			t, pos = self.tags_of(e)
			for k, v in (("country", t.country), ("category", t.category), ("sat", pos)):
				out[k][v] = out[k].get(v, 0) + 1
		self._counts = (key, out)
		return out

	def front(self, filename, countries=(), categories=(), sats=(), label=None, inner="original"):
		"""Move the chosen countries / types (optionally only on some satellites) to the top in one go."""
		sections = []
		scope = {"sats": list(sats)} if sats else {}
		for c in (list(countries) or [None]):
			for cat in (list(categories) or [None]):
				sec = dict(scope)
				if c:
					sec["country"] = c
				if cat:
					sec["category"] = cat
				if c or cat:
					sections.append(sec)
		if not sections:
			for p in sats:
				sections.append({"sat": p})
		sections.append({"rest": True})
		res = self.sort_preview(filename, {"sections": sections, "markers": "none", "inner": inner, "markers_flow": True})
		if res is None:
			return None
		target = filename
		if res.moved:
			target = self.apply_sort(filename, res, label or _("sort_title"))
		return {"front": len(res.front), "names": res.front[:8], "moved": len(res.moved), "locked": res.locked,
			"target": target}

	def custom_order(self, filename, picks, headers=False, inner="original", label=None):
		"""The user's own order: picks = [("category", "sports"), ("country", "IQ"), ("sat", 70), ...] in the order
		they were chosen. Each pick becomes a block at the top; everything else follows in its old order."""
		sections = []
		for kind, val in picks:
			if kind in ("category", "country", "sat"):
				sections.append({kind: val})
		if not sections:
			return None
		sections.append({"rest": True})
		recipe = {"sections": sections, "inner": inner}
		recipe.update({"markers": "top"} if headers else {"markers": "none", "markers_flow": True})
		res = self.sort_preview(filename, recipe)
		if res is None:
			return None
		target = filename
		if res.changed:
			target = self.apply_sort(filename, res, label or _("sort_title"))
		return {"front": len(res.front), "names": res.front[:8], "moved": len(res.moved), "locked": res.locked,
			"target": target}

	def custom_order_many(self, filenames, picks, headers=False, inner="original", label=None):
		"""Apply the same order to several bouquets. Returns a combined result."""
		tot = {"front": 0, "names": [], "moved": 0, "locked": 0, "targets": [], "target": None, "bouquets": 0}
		for f in filenames:
			r = self.custom_order(f, picks, headers, inner, label)
			if not r:
				continue
			tot["bouquets"] += 1
			tot["front"] += r["front"]
			tot["moved"] += r["moved"]
			tot["locked"] += r["locked"]
			tot["names"] += [n for n in r["names"] if n not in tot["names"]]
			tot["targets"].append(r["target"])
		tot["names"] = tot["names"][:8]
		tot["target"] = tot["targets"][0] if tot["targets"] else None
		return tot

	def all_satellites(self):
		"""Every satellite that has channels in the channel list, busiest first: [(pos, channels)]."""
		cnt = {}
		for svc in self.db.services.values():
			if svc.pos is not None and not svc.is_radio:
				cnt[svc.pos] = cnt.get(svc.pos, 0) + 1
		return sorted(cnt.items(), key=lambda o: -o[1])

	def sort_by_watching(self, filename):
		res = self.sort_preview(filename, {"levels": [], "inner": "popular", "markers": "none", "markers_flow": True})
		watched = sum(1 for e in res.entries if e.kind == "service" and e.key and
			self.store["watch"].get(key_str(e.key), {}).get("t", 0) > 0) if res else 0
		target = filename
		if res and res.moved:
			target = self.apply_sort(filename, res, _("q_watch"))
		return {"front": watched, "moved": len(res.moved) if res else 0, "target": target,
			"names": [self.name_of(e) for e in (res.entries if res else []) if e.kind == "service"][:min(8, watched)]}

	def smart_auto(self, filename):
		"""Your countries first, then every type in order, most watched first inside each group, with headers."""
		mine = list(self.settings.get("countries") or [])[:3]
		sections = [{"country": c} for c in mine] + [{"rest": True, "levels": ["category"]}]
		res = self.sort_preview(filename, {"sections": sections, "markers": "top", "inner": "popular"})
		target = filename
		if res and res.changed:
			target = self.apply_sort(filename, res, _("q_auto"))
		return {"front": len(res.front) if res else 0, "moved": len(res.moved) if res else 0, "target": target,
			"names": (res.front if res else [])[:8]}

	def sink_dead(self, filename):
		"""Move channels that are missing or keep failing to the end of the list."""
		b = self.bouquet(filename)
		if not b:
			return 0
		view = self.view_of(filename)
		dead = set(d["ref"] for d in self.dead() if d["bouquet"] in (filename, view))
		if not dead:
			return 0
		sid = self.backups.snapshot(_("q_sink"))
		b = self.bouquet(self.target(filename))
		keep = [e for e in b.entries if e.ref not in dead]
		b.entries = keep + [e for e in b.entries if e.ref in dead]
		b.save()
		self._finish("sort", _("q_sink") + u" · " + b.display_name(), sid)
		return len(dead)

	def lock_top_watched(self, filename, n=10):
		b = self.bouquet(filename)
		if not b:
			return 0
		present = [e for e in b.entries if e.kind == "service" and e.key]
		ranked = sorted(present, key=lambda e: -self.store["watch"].get(key_str(e.key), {}).get("t", 0))
		done = 0
		for e in ranked[:n]:
			if self.store["watch"].get(key_str(e.key), {}).get("t", 0) <= 0:
				break
			self.store.set_lock(filename, key_str(e.key), True)
			done += 1
		self.store.save(force=True)
		return done

	def unlock_all(self, filename):
		n = len(self.store.locks_for(filename))
		self.store["locks"][filename] = []
		self.store.save(force=True)
		return n

	# ---------------- multi-select editing
	def view_of(self, filename):
		"""The bouquet the user actually edits: its THAMER 7 copy when "new bouquet" mode is on and a copy exists."""
		if self.settings.get("output") == "new" and filename and not filename.startswith("userbouquet.thamer7_"):
			cp = self.copy_of(filename)
			if self.bouquet(cp) is not None:
				return cp
		return filename

	def _pick(self, b, indices):
		idx = sorted(set(i for i in indices if 0 <= i < len(b.entries)))
		return idx, [b.entries[i] for i in idx]

	def delete_entries(self, filename, indices, label=None):
		"""Remove several entries (by position) at once. Returns (written filename, count)."""
		filename = self.view_of(filename)  # positions are those of the list the user sees
		if self.bouquet(filename) is None or not indices:
			return filename, 0
		sid = self.backups.snapshot(label or _("ed_delete"))
		filename = self.target(filename)
		b = self.bouquet(filename)
		idx, picked = self._pick(b, indices)
		drop = set(idx)
		b.entries = [e for i, e in enumerate(b.entries) if i not in drop]
		b.save()
		self._finish("edit", _("ed_deleted", len(picked)) + u" · " + b.display_name(), sid,
			{"names": [self.name_of(e) for e in picked][:30]})
		return filename, len(picked)

	def move_entries(self, filename, indices, where, label=None):
		"""Move several entries together. where: "top", "bottom" or the position (index) to insert before."""
		filename = self.view_of(filename)  # positions are those of the list the user sees
		if self.bouquet(filename) is None or not indices:
			return filename, 0
		sid = self.backups.snapshot(label or _("ed_move"))
		filename = self.target(filename)
		b = self.bouquet(filename)
		idx, picked = self._pick(b, indices)
		chosen = set(idx)
		rest = [e for i, e in enumerate(b.entries) if i not in chosen]
		if where == "top":
			at = 0
		elif where == "bottom":
			at = len(rest)
		else:
			w = max(0, min(int(where), len(b.entries)))
			at = w - sum(1 for i in idx if i < w)
		b.entries = rest[:at] + picked + rest[at:]
		b.save()
		self._finish("edit", _("ed_moved", len(picked)) + u" · " + b.display_name(), sid,
			{"names": [self.name_of(e) for e in picked][:30]})
		return filename, len(picked)

	def move_to_bouquet(self, filename, indices, dest, keep=False, label=None):
		"""Move (or copy when keep=True) several entries to the end of another bouquet."""
		filename = self.view_of(filename)  # positions are those of the list the user sees
		if self.bouquet(filename) is None or self.bouquet(dest) is None or not indices or dest == filename:
			return filename, 0
		sid = self.backups.snapshot(label or _("ed_move"))
		filename = self.target(filename)
		dest = self.target(dest)
		b, d = self.bouquet(filename), self.bouquet(dest)
		idx, picked = self._pick(b, indices)
		have = set(e.ref for e in d.entries if e.kind != "marker")
		d.entries.extend(e.clone() for e in picked if e.ref not in have or e.kind == "marker")
		if not keep:
			drop = set(idx)
			b.entries = [e for i, e in enumerate(b.entries) if i not in drop]
			b.save()
		d.save()
		self._finish("edit", _("ed_to_bouquet", len(picked), d.display_name()), sid)
		return filename, len(picked)

	def bulk(self, ops, label):
		"""Several bouquet edits under one snapshot. ops: [(filename, op, ref, new_ref)]"""
		if not ops:
			return 0
		sid = self.backups.snapshot(label)
		touched = {}
		for fn, op, ref, new in ops:
			fn = self.target(fn) if fn else fn
			b = self.bouquet(fn)
			if not b:
				continue
			touched[fn] = b
			if op == "remove":
				refs = set(ref) if isinstance(ref, (list, tuple, set)) else set([ref])
				b.entries = [e for e in b.entries if e.ref not in refs]
			elif op == "replace":
				for e in b.entries:
					if e.ref == ref:
						e.ref = new
						svc = self.db.get(parse_ref(new))
						if e.desc is not None and svc:
							e.desc = svc.name
			elif op == "add":
				if not any(e.ref == ref for e in b.entries):
					b.entries.append(Entry("service", ref))
		for b in touched.values():
			b.save()
		self.last_target = list(touched.keys())
		self._finish("clean", label, sid, {"ops": len(ops)})
		return len(ops)

	def parse_command(self, text):
		recipe, summary, unknown = nlcmd.parse(text)
		return recipe, nlcmd.describe(summary, lang()), unknown

	# ---------------- locks ----------------
	def is_locked(self, filename, entry):
		return bool(entry.key) and key_str(entry.key) in self.store.locks_for(filename)

	def toggle_lock(self, filename, entry):
		if not entry.key:
			return False
		ks = key_str(entry.key)
		new = ks not in self.store.locks_for(filename)
		self.store.set_lock(filename, ks, new)
		cp = self.copy_of(filename)
		if not self.is_copy(filename) and self.bouquet(cp) is not None:
			self.store.set_lock(cp, ks, new)
		self.store.save(force=True)
		return new

	# ---------------- clean-up ----------------
	def active_bouquets(self):
		"""Bouquets as the user sees them: in "new bouquet" mode a source with a THAMER 7 copy is replaced by the copy."""
		out = []
		for b in self.all_bouquets:
			v = self.view_of(b.filename)
			if v != b.filename:
				continue                      # the copy is listed on its own
			out.append(b)
		return out

	def dead(self):
		return dead_channels(self.active_bouquets(), self.db, self.store)

	def junk(self):
		"""Everything "delete with one press" removes: stopped channels plus test / unnamed channels that do not work."""
		out = [dict(d, why2="dead") for d in self.dead()]
		seen = set((d["bouquet"], d["ref"]) for d in out)
		for b in self.active_bouquets():
			for e in b.entries:
				if e.kind != "service" or not e.key or (b.filename, e.ref) in seen:
					continue
				svc = self.db.get(e.key)
				name = svc.name if svc else (e.desc or u"")
				if is_test_name(name) and not self.store["verified"].get(key_str(e.key)):   # test names that never worked
					out.append({"bouquet": b.filename, "key": key_str(e.key), "ref": e.ref, "name": name or u"?",
						"why": "test", "why2": "test", "last_ok": None})
					seen.add((b.filename, e.ref))
		return out

	def purge_junk(self, label=None):
		"""Delete every stopped and test channel from all bouquets in one go. Returns how many were removed."""
		items = self.junk()
		if not items:
			return 0
		by = {}
		for d in items:
			by.setdefault(d["bouquet"], set()).add(d["ref"])
		sid = self.backups.snapshot(label or u"junk")
		n = 0
		for fn, refs in by.items():
			b = self.bouquet(self.target(fn))
			if not b:
				continue
			before = len(b.entries)
			b.entries = [e for e in b.entries if e.ref not in refs]
			n += before - len(b.entries)
			b.save()
		self._finish("clean", (label or u"junk") + u" · %d" % n, sid, {"names": [d["name"] for d in items][:30]})
		return n

	def duplicates(self, filename):
		b = self.bouquet(filename)
		return duplicates(b, self.db, self.store) if b else []

	def hd_upgrades(self, filename):
		b = self.bouquet(filename)
		return hd_upgrades(b, self.db) if b else []

	def new_channels(self):
		found = new_channels(self.db, self.store, self.classifier, self.settings.get("countries") or (),
			self.settings.get("interest_categories") or ())
		if found:
			lst = self.store.data.setdefault("new_found", [])
			now = int(time.time())
			for f in found:
				f["t"] = now
				lst.append(f)
			self.store.data["new_found"] = lst[-150:]
			self.store.touch()
		return found

	def recent_new(self, days=45):
		"""Recently discovered channels that aren't in any bouquet yet."""
		cutoff = time.time() - days * 86400
		present = set()
		for b in self.tv:
			present.update(key_str(k) for k in b.service_keys() if k)
		out = []
		for f in reversed(self.store.data.get("new_found", [])):
			if f.get("t", 0) >= cutoff and f["key"] not in present and parse_ref(f["ref"]) in self.db.services:
				out.append(f)
		return out

	def unstable(self):
		return unstable_channels(self.store)

	def edit_bouquet(self, filename, op, ref, new_ref=None, label=None):
		"""op: remove | replace | add"""
		if self.bouquet(filename) is None:
			return False
		sid = self.backups.snapshot(label or op)
		b = self.bouquet(self.target(filename))
		if op == "remove":
			refs = set(ref) if isinstance(ref, (list, tuple, set)) else set([ref])
			b.entries = [e for e in b.entries if e.ref not in refs]
		elif op == "replace":
			for e in b.entries:
				if e.ref == ref:
					e.ref = new_ref
					svc = self.db.get(parse_ref(new_ref))
					if e.desc is not None and svc:
						e.desc = svc.name
		elif op == "add":
			if not any(e.ref == ref for e in b.entries):
				b.entries.append(Entry("service", ref))
		b.save()
		self._finish(op, label or op, sid)
		return True

	# ---------------- signal ----------------
	def record_signal(self, tp_key, pos, snr_db, label="", force=False):
		record_signal(self.store, tp_key, pos, snr_db, label=label, force=force)

	def record_lock(self, pos, ok, snr=None):
		"""Remember whether a satellite was received at the last measurement."""
		self.store.data.setdefault("sat_lock", {})[str(pos)] = {"t": int(time.time()), "ok": bool(ok), "snr": snr}
		self.store.touch()

	def sat_lock(self, pos):
		return self.store.data.get("sat_lock", {}).get(str(pos))

	def lost_sats(self):
		return [int(p) for p, v in self.store.data.get("sat_lock", {}).items() if not v.get("ok")]

	def sink_sats(self, filename, positions, label=None):
		"""Move the channels of the given satellites to the end of the bouquet. Returns how many moved."""
		b = self.bouquet(self.view_of(filename)) if filename else None
		if not b or not positions:
			return 0
		pos = set(positions)

		def bad(e):
			if e.kind != "service" or not e.key:
				return False
			svc = self.db.get(e.key)
			return bool(svc) and svc.pos in pos
		n = sum(1 for e in b.entries if bad(e))
		if not n:
			return 0
		sid = self.backups.snapshot(label or u"sink sats")
		b = self.bouquet(self.target(b.filename))
		b.entries = [e for e in b.entries if not bad(e)] + [e for e in b.entries if bad(e)]
		b.save()
		self._finish("sort", (label or u"sink sats") + u" · %d" % n, sid)
		return n

	def signal_report(self):
		return analyze(self.store)

	def satellites(self):
		return by_satellite(self.store, self.db)

	def probe_targets(self, positions=None):
		"""One free-to-air TV channel per satellite (on its busiest transponder) to measure the signal."""
		best = {}
		count = {}
		for svc in self.db.services.values():
			if svc.pos is None or svc.is_radio:
				continue
			count[svc.tp_key] = count.get(svc.tp_key, 0) + 1
		for svc in self.db.services.values():
			p = svc.pos
			if p is None or svc.is_radio or not svc.fta or (positions and p not in positions):
				continue
			if not svc.name.strip() or svc.name.strip() == ".":
				continue
			cur = best.get(p)
			if cur is None or count[svc.tp_key] > count[cur.tp_key]:
				best[p] = svc
		return [(p, make_ref(svc.stype, svc.key), svc.name) for p, svc in sorted(best.items())]

	# ---------------- smart ----------------
	def add_watch(self, keystr, name, seconds):
		add_watch(self.store, keystr, name, seconds)
		if seconds >= 10 and keystr:
			from .extras import add_daily
			add_daily(self.store, keystr, min(seconds, 6 * 3600))

	# ---------------- 1.9 services ----------------
	@property
	def profiles(self):
		if getattr(self, "_profiles", None) is None:
			from .profiles import Profiles
			self._profiles = Profiles(self.data, self.etc, self.store)
		return self._profiles

	def profile_switch(self, pid):
		sid = self.backups.snapshot(_("pf_title"))
		written = self.profiles.switch(pid)
		self._finish("sync", _("pf_switched", self.profiles._meta()["items"][pid]["name"]), sid)
		return written

	def vault_backup(self, label=u"", dest=None):
		from . import vault
		self.store.save(force=True)
		path = vault.make(self.etc, self.data, dest, label,
			{"channels": len(self.db.services) if self.db else 0, "bouquets_n": len(self.user_bouquets())})
		if path:
			self.store["last"]["vault"] = time.time()
			self.store["last"]["vault_stamp"] = self.stamp()
			self.store.save(force=True)
		return path

	def vault_restore(self, path):
		"""Returns (files written, tuner/plugin settings lines to merge before a hard GUI restart)."""
		from . import vault
		sid = self.backups.snapshot(_("vt_restore"))
		written, settings = vault.restore(path, self.etc, self.data)
		self.store.load()
		self._finish("sync", _("vt_restored", len(written)), sid)
		return written, settings

	def vault_due(self, hours=24):
		"""Auto backup when something changed and the last one is older than `hours`."""
		last = self.store["last"]
		return time.time() - last.get("vault", 0) > hours * 3600 and last.get("vault_stamp") != self.stamp()

	def sports_channels(self, limit=120):
		"""[(ref, name, fta, pos, is_sports)] for sports channels in the user's bouquets (no duplicates)."""
		out, seen = [], set()
		for b in self.active_bouquets():
			if b.filename.startswith("userbouquet.thamer7_now"):
				continue
			for e in b.entries:
				if e.kind != "service" or not e.key or e.key in seen:
					continue
				svc = self.db.get(e.key)
				if not svc:
					continue
				t = self.classifier.classify(svc.name, svc.provider, svc.stype, e.key)
				if t.category == "sports":
					seen.add(e.key)
					out.append((make_ref(svc.stype, svc.key), svc.name, svc.fta, svc.pos, True))
					if len(out) >= limit:
						return out
		return out

	def kids_apply(self):
		"""Build the kids bouquet and write the parental blacklist from the kids settings."""
		from .extras import kids_cfg, kids_services, blocked_refs, write_blacklist, KIDS_BOUQUET
		k = kids_cfg(self.store)
		path = os.path.join(self.etc, KIDS_BOUQUET)
		if k["on"]:
			svcs = kids_services(self.db, self.classifier)
			b = Bouquet(KIDS_BOUQUET, u"الأطفال - THAMER 7" if lang() == "ar" else u"Kids - THAMER 7",
				[Entry("service", make_ref(svc.stype, svc.key)) for svc in svcs], path)
			b.save(path)
			ensure_in_index(self.etc, KIDS_BOUQUET, top=True)
			refs = blocked_refs(self.active_bouquets(), self.db, self.classifier, k["blocked"])
			write_blacklist(self.etc, refs, k.get("refs", []))
			k["refs"] = refs
			n = len(svcs)
		else:
			write_blacklist(self.etc, [], k.get("refs", []))
			k["refs"] = []
			n = 0
		self.store.touch()
		self.store.save(force=True)
		self.hooks.reload()
		self.reload_data(force=True)
		return n, len(k["refs"])

	def picons_missing(self):
		out, seen = [], set()
		for b in self.active_bouquets():
			for e in b.entries:
				if e.kind != "service" or not e.key or e.ref in seen:
					continue
				seen.add(e.ref)
				name = self.name_of(e)
				if not self.picon_for(e, name):
					out.append((e.ref, name))
		return out

	def picons_reset(self):
		self._picons = None

	def weekly_report(self):
		from .extras import weekly
		return weekly(self)

	def build_now_bouquet(self, events=None):
		if not self.settings.get("now_bouquet"):
			return 0
		path = os.path.join(self.etc, NOW_FILE)
		b = Bouquet(NOW_FILE, u"الآن لك - THAMER 7" if lang() == "ar" else u"Now for you - THAMER 7", [], path)
		used = set()
		mnum = T7_MARKER_BASE
		if events and self.settings.get("events"):
			b.entries.append(make_marker(mnum, _("events_today")))
			mnum += 1
			for ev in events[:5]:
				if ev["key"] in used:
					continue
				svc = self.db.get(tuple(int(x, 16) for x in ev["key"].split(":")))
				if svc:
					b.entries.append(Entry("service", make_ref(svc.stype, svc.key), ev["title"][:60]))
					used.add(ev["key"])
		ranked = now_for_you(self.store, exclude=used)
		if ranked:
			b.entries.append(make_marker(mnum, _("now_for_you")))
		n = 0
		for _score, ks, _name in ranked:
			k = tuple(int(x, 16) for x in ks.split(":"))
			svc = self.db.get(k)
			if svc:
				b.entries.append(Entry("service", make_ref(svc.stype, k)))
				n += 1
		if not b.entries:
			return 0
		old = None
		if os.path.exists(path):
			with open(path, "rb") as f:
				old = f.read().decode("utf-8", "replace")
		if old != b.to_text():
			b.save(path)
			ensure_in_index(self.etc, NOW_FILE, top=True)
			self.hooks.reload()
			self.reload_data(force=True)
		return n + len(used)

	def season_tick(self, now=None):
		"""Start or end a seasonal boost on the main bouquet. Returns 'start', 'end' or None."""
		if not self.settings.get("seasonal"):
			return None
		season = active_season(self.community.events(), now)
		st = self.store["season"]
		cur = st.get("active")
		b = self.main_bouquet()
		if not b:
			return None
		if self.settings.get("output") == "new" and (season or cur):
			b = self.bouquet(self.target(b.filename)) or b
		if season and cur != season[0]:
			if not cur:
				st["orders"] = {b.filename: [key_str(e.key) for e in b.entries if e.kind == "service" and e.key]}
			st["active"] = season[0]
			st["label"] = season[1]
			st["boost"] = season[2]
			res = sort_bouquet(b, self.db, self.classifier,
				{"sections": [{"category": season[2]}, {"rest": True}], "markers": "none"},
				self.store.locks_for(b.filename), self.store["watch"], lang())
			self.store.touch()
			self.apply_sort(b.filename, res, _("season_on", season[1], category_label(season[2], lang())))
			return "start"
		if not season and cur:
			order = st.get("orders", {}).get(b.filename)
			if order:
				sid = self.backups.snapshot(_("season_off"))
				reorder_to(b, order)
				b.save()
				self._finish("season", _("season_off"), sid)
			self.store["season"] = {}
			self.store.save(force=True)
			return "end"
		return None

	def season_status(self):
		st = self.store["season"]
		if st.get("active"):
			return _("season_on", st.get("label", ""), category_label(st.get("boost", "series"), lang()))
		return _("season_off")

	def events_from_rows(self, rows):
		return pick_events(rows)

	def top_watched(self, n=8):
		return top_watched(self.store, n)

	def peak_hour(self):
		return peak_hour(self.store)

	# ---------------- zap monitor ----------------
	def zap_ok(self, ref, audio_lang=None):
		k = parse_ref(ref)
		if not k:
			return
		ks = key_str(k)
		self.store["verified"][ks] = int(time.time())
		f = self.store["fails"].get(ks)
		if f:
			f["c"] = 0
			f["ok"] = int(time.time())
		if audio_lang:
			code = _lang_code(audio_lang)
			if code and self.store["langs"].get(ks) != code:
				self.store["langs"][ks] = code
		self.store.touch()

	def zap_fail(self, ref):
		k = parse_ref(ref)
		if not k:
			return
		ks = key_str(k)
		f = self.store["fails"].setdefault(ks, {"c": 0})
		f["c"] = f.get("c", 0) + 1
		f["lf"] = int(time.time())
		self.store.touch()

	# ---------------- history / undo ----------------
	def history(self):
		return self.backups.history()

	def snapshots(self):
		return self.backups.list()

	def undo(self, sid):
		man = self.backups.manifest(sid)
		safety = self.backups.snapshot(_("k_undo") + u": " + man.get("label", ""))
		self.backups.restore(sid)
		self._finish("undo", _("k_undo") + u": " + man.get("label", ""), safety)
		return True

	# ---------------- sync ----------------
	def bundle(self):
		return sync.make_bundle(self.etc, self.store)

	def apply_bundle(self, data):
		sid = self.backups.snapshot(_("k_pull"))
		written = sync.apply_bundle(data, self.etc, self.store)
		self._finish("sync", _("pull_done", len(written)), sid)
		return written


def _country_order(first):
	from .sorter import DEFAULT_COUNTRY_ORDER
	first = list(first or [])
	return first + [c for c in DEFAULT_COUNTRY_ORDER if c not in first]


LANG_MAP = {"ara": "ar", "ar": "ar", "arabic": "ar", "kur": "ku", "ku": "ku", "ckb": "ku", "kmr": "ku",
	"kurdish": "ku", "tur": "tr", "tr": "tr", "eng": "en", "en": "en", "english": "en", "fre": "fr", "fra": "fr",
	"fr": "fr", "per": "fa", "fas": "fa", "fa": "fa", "tuk": "tk"}


def _lang_code(s):
	s = (s or "").strip().lower()
	for part in s.replace("/", " ").replace(",", " ").split():
		if part in LANG_MAP:
			return LANG_MAP[part]
	return None
