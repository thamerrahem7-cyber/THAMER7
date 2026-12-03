# -*- coding: utf-8 -*-
"""THAMER 7 engine: one object used by the receiver UI, the background monitor and the web panel."""
import os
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
}


class Hooks(object):
	"""Replaced by the Enigma2 layer; the defaults make the engine usable in tests."""

	def reload(self):
		pass

	def fix_timers(self, ref_map):
		from .remap import fix_timers_xml
		return fix_timers_xml(ref_map, os.path.join(paths.etc_dir(), "timers.xml"))

	def notify(self, text):
		pass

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
			return (info[0] if info else None) or entry.desc or u"?"
		if entry.kind == "marker":
			return entry.marker_text
		if entry.kind == "iptv":
			return entry.iptv_name
		return entry.desc or u""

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
		orphans = find_orphans(self.all_bouquets, self.db)
		return build_plan(orphans, self.db, self.store["names"], self.community)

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

	def apply_sort(self, filename, result, label=None):
		b = self.bouquet(filename)
		if not b or result is None:
			return False
		sid = self.backups.snapshot(label or _("sort_title"))
		b.entries = result.entries
		b.save()
		if result.hidden:
			self._add_to_hidden(result.hidden)
		self._finish("sort", (label or _("sort_title")) + u" · " + b.display_name(), sid,
			{"moved": len(result.moved), "hidden": len(result.hidden)})
		return True

	def _add_to_hidden(self, entries):
		path = os.path.join(self.etc, HIDDEN_FILE)
		hb = Bouquet.load(path) if os.path.exists(path) else Bouquet(HIDDEN_FILE, u"THAMER7 - مخفية", [], path)
		have = set(e.ref for e in hb.entries)
		for e in entries:
			if e.ref not in have:
				hb.entries.append(e.clone())
		hb.save(path)
		ensure_in_index(self.etc, HIDDEN_FILE, top=False)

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
		self.store.save(force=True)
		return new

	# ---------------- clean-up ----------------
	def dead(self):
		return dead_channels(self.all_bouquets, self.db, self.store)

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
		b = self.bouquet(filename)
		if not b:
			return False
		sid = self.backups.snapshot(label or op)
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
