# -*- coding: utf-8 -*-
"""Community channel database and anonymous opt-in change reports.

db.json format:
{
  "version": 3, "updated": "2026-12-01",
  "channels": [
    {"name": "Al Iraqiya", "aliases": ["العراقية"], "country": "IQ", "category": "general", "lang": "ar",
     "sid": "1b1d", "tsid": "802", "onid": "2", "ns": "e080000", "stype": 25,
     "tp": {"kind": "s", "params": ["11747000","27500000","0","4","3530","2","0","1","2","0","2"]}}
  ],
  "events": [{"name": "...", "start": "2027-01-07", "end": "2027-02-05", "boost": "sports"}]
}
"""
import json
import time

from .arabic import normalize, similarity
from .lamedb import Transponder, Service, key_str

try:
	from urllib.request import urlopen, Request
except ImportError:  # python 2
	from urllib2 import urlopen, Request


class CommunityDB(object):
	def __init__(self, data=None):
		self.data = data or {"channels": [], "events": []}
		self._index = {}
		self._build()

	@classmethod
	def from_file(cls, path):
		try:
			with open(path, "rb") as f:
				return cls(json.loads(f.read().decode("utf-8")))
		except Exception:
			return cls()

	def _build(self):
		self._index = {}
		for ch in self.data.get("channels", []):
			for n in [ch.get("name", "")] + list(ch.get("aliases", [])):
				k = normalize(n)
				if k:
					self._index.setdefault(k, ch)

	@property
	def size(self):
		return len(self.data.get("channels", []))

	@property
	def updated(self):
		return self.data.get("updated", "")

	def events(self):
		return self.data.get("events", [])

	def lookup(self, name, fuzzy=False):
		k = normalize(name)
		if k in self._index:
			return self._index[k]
		if fuzzy and k:
			best, bs = None, 0.0
			for n, ch in self._index.items():
				s = similarity(k, n)
				if s > bs:
					best, bs = ch, s
			if bs >= 0.9:
				return best
		return None

	@staticmethod
	def to_service(ch):
		"""Build (Transponder, Service) from a community entry, or None."""
		try:
			svc = Service(int(ch["sid"], 16), int(ch["ns"], 16), int(ch["tsid"], 16), int(ch["onid"], 16),
				int(ch.get("stype", 1)), 0, ch.get("name", ""), "p:" + ch.get("provider", ""))
			tpd = ch["tp"]
			tp = Transponder(svc.ns, svc.tsid, svc.onid, tpd.get("kind", "s"), [str(x) for x in tpd["params"]])
			return tp, svc
		except (KeyError, ValueError, TypeError):
			return None


def fetch(url, cache_path, timeout=20):
	"""Download the community db (call from a worker thread). Returns CommunityDB."""
	req = Request(url, headers={"User-Agent": "THAMER7/1.0 enigma2"})
	raw = urlopen(req, timeout=timeout).read()
	data = json.loads(raw.decode("utf-8"))
	if not isinstance(data, dict) or "channels" not in data:
		raise ValueError("bad community db")
	tmp = cache_path + ".tmp"
	with open(tmp, "wb") as f:
		f.write(raw)
	import os
	os.rename(tmp, cache_path)
	return CommunityDB(data)


def build_report(install_id, items, db):
	"""Anonymous report of channels that moved. Contains channel data only."""
	import hashlib
	rid = hashlib.sha1(("t7:" + install_id).encode("utf-8")).hexdigest()[:16]
	out = []
	for it in items:
		svc = db.get(it["new_key"]) if db else None
		if not svc:
			continue
		tp = db.tp_of(svc)
		out.append({"name": svc.name, "provider": svc.provider, "old": key_str(it["old_key"]),
			"new": svc.to_dict(), "tp": tp.to_dict() if tp else None})
	return {"reporter": rid, "t": int(time.time()), "moves": out, "client": "THAMER7/1.0"}


def send_report(url, payload, timeout=15):
	body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
	req = Request(url, data=body, headers={"Content-Type": "application/json", "User-Agent": "THAMER7/1.0"})
	return urlopen(req, timeout=timeout).getcode()
