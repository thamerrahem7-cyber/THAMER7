# -*- coding: utf-8 -*-
"""THAMER 7 community server (optional). Python 3 standard library only.

Receivers that opted in POST anonymous "channel moved" reports to /report.
When at least MIN_REPORTERS different receivers report the same move within WINDOW_DAYS,
the move is published in /db.json together with the curated entries of base.json.

Run:  python3 thamer7_server.py --port 8080 --data ./data
Then put  http://YOUR_SERVER:8080/db.json  as the community URL in the plugin settings,
and      http://YOUR_SERVER:8080/report   as the report URL.
"""
import argparse
import json
import os
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MIN_REPORTERS = 3
WINDOW_DAYS = 14
MAX_BODY = 64 * 1024
RATE_PER_HOUR = 30

LOCK = threading.Lock()
RATE = {}


def norm(name):
	s = (name or "").lower()
	s = re.sub(r"\b(hd|fhd|uhd|sd|tv|4k|hevc)\b", " ", s)
	s = re.sub(r"[^\w]+", " ", s, flags=re.U)
	return " ".join(s.split())


class Store(object):
	def __init__(self, folder):
		self.folder = folder
		os.makedirs(folder, exist_ok=True)
		self.reports = os.path.join(folder, "reports.jsonl")
		self.base = os.path.join(folder, "base.json")

	def add(self, payload):
		with LOCK, open(self.reports, "a", encoding="utf-8") as f:
			f.write(json.dumps(payload, ensure_ascii=False) + "\n")

	def build(self):
		base = {"version": 1, "channels": [], "events": []}
		if os.path.exists(self.base):
			with open(self.base, encoding="utf-8") as f:
				base = json.load(f)
		cutoff = time.time() - WINDOW_DAYS * 86400
		votes = {}
		if os.path.exists(self.reports):
			with LOCK, open(self.reports, encoding="utf-8") as f:
				for line in f:
					try:
						r = json.loads(line)
					except ValueError:
						continue
					if r.get("t", 0) < cutoff:
						continue
					for m in r.get("moves", []):
						new, tp = m.get("new") or {}, m.get("tp")
						if not tp or not new.get("sid"):
							continue
						k = (norm(m.get("name")), new["sid"], new["tsid"], new["onid"], new["ns"])
						v = votes.setdefault(k, {"who": set(), "m": m})
						v["who"].add(r.get("reporter"))
		by_name = dict((norm(c.get("name")), c) for c in base.get("channels", []))
		for (name, sid, tsid, onid, ns), v in votes.items():
			if len(v["who"]) < MIN_REPORTERS or not name:
				continue
			m = v["m"]
			entry = by_name.get(name) or {"name": m.get("name"), "aliases": []}
			entry.update({"sid": sid, "tsid": tsid, "onid": onid, "ns": ns, "stype": m["new"].get("stype", 1),
				"provider": m.get("provider", ""), "tp": {"kind": m["tp"].get("kind", "s"), "params": m["tp"]["params"]},
				"confirmed_by": len(v["who"])})
			by_name[name] = entry
		base["channels"] = list(by_name.values())
		base["updated"] = time.strftime("%Y-%m-%d")
		return base


def make_handler(store):
	class H(BaseHTTPRequestHandler):
		def log_message(self, *a):
			pass

		def _send(self, code, obj):
			data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
			self.send_response(code)
			self.send_header("Content-Type", "application/json; charset=utf-8")
			self.send_header("Content-Length", str(len(data)))
			self.end_headers()
			self.wfile.write(data)

		def do_GET(self):
			if self.path.split("?")[0] == "/db.json":
				self._send(200, store.build())
			else:
				self._send(404, {"error": "not found"})

		def do_POST(self):
			if self.path != "/report":
				return self._send(404, {"error": "not found"})
			ip = self.client_address[0]
			hour = int(time.time() // 3600)
			key = (ip, hour)
			RATE[key] = RATE.get(key, 0) + 1
			if RATE[key] > RATE_PER_HOUR:
				return self._send(429, {"error": "slow down"})
			n = int(self.headers.get("Content-Length") or 0)
			if n <= 0 or n > MAX_BODY:
				return self._send(413, {"error": "size"})
			try:
				payload = json.loads(self.rfile.read(n).decode("utf-8"))
				assert isinstance(payload.get("moves"), list) and payload.get("reporter")
			except Exception:
				return self._send(400, {"error": "bad report"})
			payload["t"] = int(time.time())
			store.add({"reporter": str(payload["reporter"])[:32], "t": payload["t"], "moves": payload["moves"][:50]})
			self._send(200, {"ok": True})
	return H


def main():
	ap = argparse.ArgumentParser()
	ap.add_argument("--port", type=int, default=8080)
	ap.add_argument("--data", default="./data")
	a = ap.parse_args()
	srv = ThreadingHTTPServer(("0.0.0.0", a.port), make_handler(Store(a.data)))
	print("THAMER 7 community server on :%d" % a.port)
	srv.serve_forever()


if __name__ == "__main__":
	main()
