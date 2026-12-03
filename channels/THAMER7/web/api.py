# -*- coding: utf-8 -*-
"""HTTP API for the phone control panel. Framework-free so it can be tested without Twisted."""
import json
import os
import time

from ..core.lamedb import key_str, sat_name
from ..core.classifier import category_label, country_label, CATEGORIES, COUNTRIES
from ..core.sorter import PRESET_LABELS
from ..core.i18n import lang, _

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(os.path.dirname(HERE), "fonts")
FONT_FILES = ("t7_regular.ttf", "t7_bold.ttf", "t7_display.ttf")
MAX_BAD = 10
LOCK_SECONDS = 300


class Api(object):
	def __init__(self, engine_fn):
		self.engine_fn = engine_fn
		self.bad = 0
		self.locked_until = 0
		self.previews = {}

	# ------------------------------------------------------------ plumbing
	def handle(self, method, path, query, body, pin=None):
		"""Returns (status, content_type, bytes)."""
		try:
			if path in ("/", "/index.html"):
				with open(os.path.join(HERE, "index.html"), "rb") as f:
					return 200, "text/html; charset=utf-8", f.read()
			if path.startswith("/font/"):
				fn = path[6:]
				fp = os.path.join(FONTS, fn)
				if fn in FONT_FILES and os.path.exists(fp):
					with open(fp, "rb") as f:
						return 200, "font/ttf", f.read()
				return 404, "text/plain", b"no font"
			if not path.startswith("/api/"):
				return self._json(404, {"error": "not found"})
			if time.time() < self.locked_until:
				return self._json(429, {"error": "locked", "wait": int(self.locked_until - time.time())})
			eng = self.engine_fn()
			if not pin or pin != eng.store["pin"]:
				self.bad += 1
				if self.bad >= MAX_BAD:
					self.locked_until = time.time() + LOCK_SECONDS
					self.bad = 0
				return self._json(401, {"error": "pin"})
			self.bad = 0
			data = {}
			if body:
				try:
					data = json.loads(body.decode("utf-8") if isinstance(body, bytes) else body)
				except ValueError:
					return self._json(400, {"error": "bad json"})
			name = path[5:].replace("/", "_")
			fn = getattr(self, "%s_%s" % (method.lower(), name), None)
			if fn is None:
				return self._json(404, {"error": "no such endpoint"})
			out = fn(eng, query, data)
			if isinstance(out, tuple):
				return out
			return self._json(200, out)
		except Exception as e:
			return self._json(500, {"error": str(e)})

	@staticmethod
	def _json(code, obj):
		return code, "application/json; charset=utf-8", json.dumps(obj, ensure_ascii=False).encode("utf-8")

	# ------------------------------------------------------------ endpoints
	def get_status(self, eng, q, d):
		h = eng.health()
		verdicts, _det = eng.signal_report()
		mb = eng.main_bouquet()
		return {
			"health": h, "lang": lang(), "season": eng.season_status(),
			"bouquets": [{"file": b.filename, "name": b.display_name(),
				"count": sum(1 for e in b.entries if e.kind in ("service", "iptv"))} for b in eng.user_bouquets()],
			"main": mb.filename if mb else None,
			"signal": [{"sat": sat_name(v["pos"], lang()), "status": v["status"]} for v in verdicts],
			"presets": [{"id": k, "label": v[0] if lang() == "ar" else v[1]} for k, v in PRESET_LABELS.items()],
			"recipes": sorted(eng.store["recipes"].keys()),
			"top": [{"name": n, "hours": round(t / 3600.0, 1)} for _k, n, t in eng.top_watched(5)],
			"peak": eng.peak_hour(),
			"categories": [{"id": c, "label": category_label(c, lang())} for c, _a, _e in CATEGORIES],
			"countries": [{"id": c, "label": country_label(c, lang())} for c, _a, _e, _k in COUNTRIES],
			"sats": [{"id": p, "label": sat_name(p, lang()), "n": n} for p, n in eng.all_satellites()],
			"my_order": eng.store.data.get("my_order") or {},
		}

	def get_bouquet(self, eng, q, d):
		b = eng.bouquet(eng.view_of(q.get("f", "")))
		if not b:
			return 404, "application/json", b'{"error":"no bouquet"}'
		locks = eng.store.locks_for(b.filename)
		out = []
		n = 0
		for i, e in enumerate(b.entries):
			if e.kind == "other":
				continue
			item = {"i": i, "kind": e.kind, "name": eng.name_of(e)}
			if e.kind in ("service", "iptv"):
				n += 1
				item["n"] = n
			if e.kind == "service" and e.key:
				svc = eng.db.get(e.key)
				ks = key_str(e.key)
				item["locked"] = ks in locks
				item["ok"] = svc is not None
				if svc:
					t = eng.classifier.classify(svc.name, svc.provider, svc.stype, e.key)
					item.update(cat=category_label(t.category, lang()), country=country_label(t.country, lang()),
						hd=bool(t.hd), sat=sat_name(svc.pos, lang()), fta=svc.fta)
			out.append(item)
		src = eng.source_of(b.filename)
		return {"file": b.filename, "name": b.display_name(), "entries": out, "copy_of": src,
			"output": eng.settings.get("output", "inplace")}

	def post_bouquet_order(self, eng, q, d):
		"""d = {f, order: [entry indexes in the new order]}"""
		b = eng.bouquet(eng.view_of(d.get("f", "")))
		if not b:
			return {"ok": False, "error": "no bouquet"}
		order = [int(x) for x in d.get("order", [])]
		movable = [i for i, e in enumerate(b.entries) if e.kind != "other"]
		if sorted(order) != sorted(movable):
			return {"ok": False, "error": "order mismatch, reload"}
		sid = eng.backups.snapshot(u"web: " + b.display_name())
		b = eng.bouquet(eng.target(b.filename))
		new = [b.entries[i] for i in order] + [e for e in b.entries if e.kind == "other"]
		b.entries = new
		b.save()
		eng._finish("sort", u"web: " + b.display_name(), sid)
		return {"ok": True, "file": b.filename}

	def post_lock(self, eng, q, d):
		b = eng.bouquet(eng.view_of(d.get("f", "")))
		i = int(d.get("i", -1))
		if not b or not (0 <= i < len(b.entries)):
			return {"ok": False}
		return {"ok": True, "locked": eng.toggle_lock(b.filename, b.entries[i])}

	def post_remove(self, eng, q, d):
		b = eng.bouquet(eng.view_of(d.get("f", "")))
		i = int(d.get("i", -1))
		if not b or not (0 <= i < len(b.entries)):
			return {"ok": False}
		e = b.entries[i]
		eng.edit_bouquet(b.filename, "remove", e.ref, label=u"web: " + eng.name_of(e))
		return {"ok": True}

	def _preview(self, eng, f, recipe, label):
		f = eng.view_of(f)
		res = eng.sort_preview(f, recipe)
		if res is None:
			return {"ok": False, "error": "no bouquet"}
		token = "%x" % int(time.time() * 1000)
		self.previews = {token: (f, res, label)}
		return {"ok": True, "token": token, "moved": len(res.moved), "markers": res.added_markers,
			"locked": res.locked, "hidden": len(res.hidden), "changed": res.changed,
			"sample": [{"name": n, "from": a, "to": b} for n, a, b in res.moved[:60]]}

	def post_preset(self, eng, q, d):
		key = d.get("preset")
		if key in eng.store["recipes"]:
			recipe = eng.store["recipes"][key]
		else:
			recipe = {"preset": key}
		return self._preview(eng, d.get("f", ""), recipe, PRESET_LABELS.get(key, (key, key))[0])

	def post_command(self, eng, q, d):
		recipe, summary, unknown = eng.parse_command(d.get("text", ""))
		if not recipe:
			return {"ok": False, "understood": [], "unknown": unknown}
		out = self._preview(eng, d.get("f", ""), recipe, d.get("text", ""))
		out["understood"] = summary
		out["unknown"] = unknown
		if d.get("save") and out.get("ok"):
			eng.store["recipes"][d["text"][:40]] = recipe
			eng.store.save(force=True)
		return out

	def post_apply(self, eng, q, d):
		p = self.previews.pop(d.get("token", ""), None)
		if not p:
			return {"ok": False, "error": "preview expired"}
		f, res, label = p
		return {"ok": True, "file": eng.apply_sort(f, res, label)}

	def post_custom_order(self, eng, q, d):
		"""d = {f | all: true, picks: [[kind, value], ...] in the chosen order, headers}"""
		picks = [(p[0], int(p[1]) if p[0] == "sat" else p[1]) for p in d.get("picks", []) if len(p) == 2]
		if not picks:
			return {"ok": False, "error": "nothing chosen"}
		files = [b.filename for b in eng.user_bouquets()] if d.get("all") else [d.get("f", "")]
		eng.store.data["my_order"] = {"picks": [list(p) for p in picks], "headers": bool(d.get("headers"))}
		eng.store.touch()
		r = eng.custom_order_many([eng.view_of(f) for f in files if eng.bouquet(f)], picks, bool(d.get("headers")),
			label=u"web: " + _("bd_title"))
		return {"ok": True, "bouquets": r["bouquets"], "front": r["front"], "names": r["names"]}

	@staticmethod
	def _items(d):
		return [int(x) for x in d.get("items", [])]

	def post_delete(self, eng, q, d):
		"""d = {f, items: [entry indexes]} - delete several channels at once."""
		if not eng.bouquet(d.get("f", "")):
			return {"ok": False, "error": "no bouquet"}
		fn, n = eng.delete_entries(d["f"], self._items(d), label=u"web: " + _("ed_delete"))
		return {"ok": bool(n), "count": n, "file": fn}

	def post_move(self, eng, q, d):
		"""d = {f, items, to: "top" | "bottom" | entry index to insert before}"""
		if not eng.bouquet(d.get("f", "")):
			return {"ok": False, "error": "no bouquet"}
		to = d.get("to", "top")
		if to not in ("top", "bottom"):
			to = int(to)
		fn, n = eng.move_entries(d["f"], self._items(d), to, label=u"web: " + _("ed_move"))
		return {"ok": bool(n), "count": n, "file": fn}

	def post_move_bouquet(self, eng, q, d):
		"""d = {f, items, dest, keep} - move (or copy) several channels to another bouquet."""
		if not eng.bouquet(d.get("f", "")) or not eng.bouquet(d.get("dest", "")):
			return {"ok": False, "error": "no bouquet"}
		fn, n = eng.move_to_bouquet(d["f"], self._items(d), d["dest"], keep=bool(d.get("keep")),
			label=u"web: " + _("ed_move"))
		return {"ok": bool(n), "count": n, "file": fn}

	def get_repair(self, eng, q, d):
		eng.reload_data()
		plan = eng.repair_plan()
		self._plan = plan
		return {"items": [{"i": i, "name": it["name"], "new": it["new_name"], "conf": it["confidence"],
			"source": it["source"], "ok": bool(it["new_key"])} for i, it in enumerate(plan)]}

	def post_repair(self, eng, q, d):
		plan = getattr(self, "_plan", None) or eng.repair_plan()
		idx = d.get("items")
		items = [plan[i] for i in idx if 0 <= i < len(plan)] if idx else \
			[it for it in plan if it["new_key"] and it["confidence"] >= 0.85]
		st = eng.apply_repair(items)
		self._plan = None
		return {"ok": bool(st), "stats": st or {}}

	def get_history(self, eng, q, d):
		snaps = set(m["id"] for m in eng.snapshots())
		return {"items": [{"t": h.get("t"), "action": h.get("action"), "summary": h.get("summary"),
			"snapshot": h.get("snapshot") if h.get("snapshot") in snaps else None} for h in eng.history()[:80]]}

	def post_undo(self, eng, q, d):
		eng.undo(d.get("snapshot", ""))
		return {"ok": True}

	def get_signal(self, eng, q, d):
		verdicts, det = eng.signal_report()
		return {"verdicts": verdicts, "details": [dict(x, sat=sat_name(x["pos"], lang())) for x in det]}

	def get_clean(self, eng, q, d):
		f = eng.view_of(q.get("f") or (eng.main_bouquet().filename if eng.main_bouquet() else ""))
		return {"dead": eng.dead(), "dups": eng.duplicates(f), "hd": eng.hd_upgrades(f), "new": eng.recent_new()}

	def get_bundle(self, eng, q, d):
		return 200, "application/zip", eng.bundle()
