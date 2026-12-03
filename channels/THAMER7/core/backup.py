# -*- coding: utf-8 -*-
"""Snapshots before every change, undo, and an action history log."""
import glob
import json
import os
import shutil
import time

ETC_PATTERNS = ["lamedb", "lamedb5", "bouquets.tv", "bouquets.radio", "userbouquet.*.tv",
	"userbouquet.*.radio", "timers.xml"]


class Backups(object):
	def __init__(self, etc, data_dir, keep=15):
		self.etc = etc
		self.root = os.path.join(data_dir, "snapshots")
		self.hist = os.path.join(data_dir, "history.jsonl")
		self.keep = keep
		if not os.path.isdir(self.root):
			os.makedirs(self.root)

	def snapshot(self, label, extra_files=None):
		base = time.strftime("%Y%m%d-%H%M%S")
		n = 0
		while True:
			sid = "%s-%02d" % (base, n)
			d = os.path.join(self.root, sid)
			if not os.path.exists(d):
				break
			n += 1
		os.makedirs(os.path.join(d, "files"))
		files = []
		paths = []
		for pat in ETC_PATTERNS:
			paths.extend(sorted(glob.glob(os.path.join(self.etc, pat))))
		for p in extra_files or []:
			if p not in paths and os.path.isfile(p):
				paths.append(p)
		for i, p in enumerate(paths):
			shutil.copy2(p, os.path.join(d, "files", "%d" % i))
			files.append(p)
		man = {"id": sid, "label": label, "time": time.time(), "files": files,
			"bouquets": [os.path.basename(p) for p in files if os.path.basename(p).startswith("userbouquet.")],
			"created": []}
		self._write_manifest(d, man)
		self.prune()
		return sid

	def _manifest_path(self, sid):
		return os.path.join(self.root, sid, "manifest.json")

	def _write_manifest(self, d, man):
		with open(os.path.join(d, "manifest.json"), "wb") as f:
			f.write(json.dumps(man, ensure_ascii=False).encode("utf-8"))

	def manifest(self, sid):
		with open(self._manifest_path(sid), "rb") as f:
			return json.loads(f.read().decode("utf-8"))

	def add_created(self, sid, path):
		if not sid:
			return
		man = self.manifest(sid)
		if path not in man["created"]:
			man["created"].append(path)
		self._write_manifest(os.path.join(self.root, sid), man)

	def list(self):
		out = []
		for sid in sorted(os.listdir(self.root), reverse=True):
			try:
				out.append(self.manifest(sid))
			except Exception:
				continue
		return out

	def restore(self, sid):
		man = self.manifest(sid)
		d = os.path.join(self.root, sid, "files")
		restored = []
		for i, p in enumerate(man["files"]):
			src = os.path.join(d, "%d" % i)
			if os.path.exists(src):
				shutil.copy2(src, p)
				restored.append(p)
		for p in man.get("created", []):
			if os.path.exists(p):
				os.remove(p)
		# remove bouquets THAMER 7 created after this snapshot
		known = set(man.get("bouquets", []))
		for kind in ("tv", "radio"):
			for p in glob.glob(os.path.join(self.etc, "userbouquet.thamer7_*." + kind)):
				if os.path.basename(p) not in known:
					os.remove(p)
		return restored

	def prune(self):
		ids = sorted(os.listdir(self.root))
		for sid in ids[:-self.keep] if len(ids) > self.keep else []:
			shutil.rmtree(os.path.join(self.root, sid), ignore_errors=True)

	# ---------- history ----------
	def log(self, action, summary, snapshot=None, details=None):
		rec = {"t": time.time(), "action": action, "summary": summary, "snapshot": snapshot,
			"details": details or {}}
		with open(self.hist, "ab") as f:
			f.write((json.dumps(rec, ensure_ascii=False) + "\n").encode("utf-8"))
		return rec

	def history(self, limit=200):
		if not os.path.exists(self.hist):
			return []
		with open(self.hist, "rb") as f:
			lines = f.read().decode("utf-8", "replace").splitlines()
		out = []
		for line in reversed(lines[-limit:]):
			try:
				out.append(json.loads(line))
			except ValueError:
				pass
		return out
