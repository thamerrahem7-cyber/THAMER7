# -*- coding: utf-8 -*-
"""Persistent JSON state for THAMER 7 (locks, stats, signal log, learned data)."""
import json
import os
import random
import time

DEFAULTS = {
	"locks": {},          # bouquet filename -> [keystr]
	"names": {},          # keystr -> [name, provider, pos, stype]
	"watch": {},          # keystr -> {"t": seconds, "h": [24 floats], "n": name}
	"fails": {},          # keystr -> {"c": count, "lf": ts, "ok": ts}
	"verified": {},       # keystr -> ts of last good tune
	"signal": {},         # tpkey -> {"pos": int, "days": {yyyymmdd: [sum, n, min]}, "recent": [[ts, snr]]}
	"langs": {},          # keystr -> audio language code learned while watching
	"overrides": {},      # keystr -> {"category":..,"country":..}
	"remaps": [],         # [{"t": ts, "name": .., "old": .., "new": ..}]
	"seen": [],           # keystr list of services seen in lamedb at last check
	"notified": [],       # keystr list already announced
	"season": {},         # {"active": code, "orders": {bouquet: [keystr]}}
	"recipes": {},        # name -> recipe dict (user saved)
	"install_id": "",
	"pin": "",
	"last": {},           # misc timestamps
}


class Store(object):
	def __init__(self, path):
		self.path = path
		self.data = {}
		self.dirty = False
		self.rev = 0
		self._last_save = 0
		self.load()

	def load(self):
		d = {}
		if os.path.exists(self.path):
			try:
				with open(self.path, "rb") as f:
					d = json.loads(f.read().decode("utf-8"))
			except Exception:
				try:
					os.rename(self.path, self.path + ".broken")
				except OSError:
					pass
				d = {}
		for k, v in DEFAULTS.items():
			if k not in d:
				d[k] = json.loads(json.dumps(v))
		if not d.get("install_id"):
			d["install_id"] = "%016x" % random.getrandbits(64)
		if not d.get("pin"):
			d["pin"] = "%06d" % random.randint(0, 999999)
		self.data = d

	def __getitem__(self, k):
		return self.data[k]

	def __setitem__(self, k, v):
		self.data[k] = v
		self.touch()

	def touch(self):
		self.dirty = True
		self.rev += 1

	def save(self, force=False):
		if not (self.dirty or force):
			return
		now = time.time()
		if not force and now - self._last_save < 20:
			return
		self._trim()
		tmp = self.path + ".tmp"
		with open(tmp, "wb") as f:
			f.write(json.dumps(self.data, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
		os.rename(tmp, self.path)
		self.dirty = False
		self._last_save = now

	def _trim(self):
		d = self.data
		if len(d["remaps"]) > 500:
			d["remaps"] = d["remaps"][-500:]
		if len(d["notified"]) > 3000:
			d["notified"] = d["notified"][-3000:]
		cutoff = time.strftime("%Y%m%d", time.localtime(time.time() - 120 * 86400))
		for tp in list(d["signal"].values()):
			days = tp.get("days", {})
			for day in [x for x in days if x < cutoff]:
				del days[day]
			tp["recent"] = tp.get("recent", [])[-60:]
		if len(d["watch"]) > 1500:
			items = sorted(d["watch"].items(), key=lambda kv: kv[1].get("t", 0), reverse=True)[:1200]
			d["watch"] = dict(items)

	# ---------- key migration after a remap ----------
	def migrate_key(self, old, new):
		d = self.data
		for bq, keys in d["locks"].items():
			d["locks"][bq] = [new if k == old else k for k in keys]
		for section in ("names", "watch", "langs", "overrides", "verified"):
			if old in d[section] and new not in d[section]:
				d[section][new] = d[section].pop(old)
		d["fails"].pop(old, None)
		self.touch()

	# ---------- locks ----------
	def locks_for(self, bouquet_file):
		return set(self.data["locks"].get(bouquet_file, []))

	def set_lock(self, bouquet_file, keystr, locked):
		cur = self.locks_for(bouquet_file)
		if locked:
			cur.add(keystr)
		else:
			cur.discard(keystr)
		self.data["locks"][bouquet_file] = sorted(cur)
		self.touch()
