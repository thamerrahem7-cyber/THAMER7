# -*- coding: utf-8 -*-
"""Family profiles: every member keeps their own bouquets, order and locks; switch with one press."""
import json
import os
import re
import time

from . import sync

SLUG = re.compile(r"[^A-Za-z0-9_\-]+")


class Profiles(object):
	def __init__(self, data_dir, etc, store):
		self.dir = os.path.join(data_dir, "profiles")
		self.etc = etc
		self.store = store

	def _slug(self, name):
		s = SLUG.sub("", name.replace(" ", "_"))[:24]
		return s or ("p%d" % int(time.time()))

	def _meta(self):
		d = self.store.data.setdefault("profiles", {"active": None, "items": {}})
		d.setdefault("items", {})
		return d

	def items(self):
		m = self._meta()
		return sorted(({"id": k, "name": v.get("name", k), "t": v.get("t", 0), "active": k == m.get("active")}
			for k, v in m["items"].items()), key=lambda x: x["t"])

	def active(self):
		return self._meta().get("active")

	def _file(self, pid):
		return os.path.join(self.dir, pid + ".zip")

	def save(self, pid):
		if not os.path.isdir(self.dir):
			os.makedirs(self.dir)
		with open(self._file(pid) + ".part", "wb") as f:
			f.write(sync.make_bundle(self.etc, self.store))
		os.rename(self._file(pid) + ".part", self._file(pid))
		m = self._meta()
		m["items"].setdefault(pid, {"name": pid})["t"] = int(time.time())
		self.store.touch()

	def create(self, name):
		"""Make a new profile from the current channel list and make it active."""
		m = self._meta()
		if m.get("active"):
			self.save(m["active"])
		pid = self._slug(name)
		while pid in m["items"]:
			pid += "_"
		m["items"][pid] = {"name": name, "t": int(time.time())}
		self.save(pid)
		m["active"] = pid
		self.store.touch()
		return pid

	def switch(self, pid):
		"""Save the current list into the active profile, then load the chosen one. Returns written files."""
		m = self._meta()
		if pid not in m["items"] or not os.path.exists(self._file(pid)):
			raise ValueError("no such profile")
		if m.get("active") and m["active"] != pid:
			self.save(m["active"])
		with open(self._file(pid), "rb") as f:
			data = f.read()
		written = sync.apply_bundle(data, self.etc, self.store)   # bouquets.tv decides which lists show
		m["active"] = pid
		self.store.touch()
		return written

	def rename(self, pid, name):
		m = self._meta()
		if pid in m["items"]:
			m["items"][pid]["name"] = name
			self.store.touch()

	def delete(self, pid):
		m = self._meta()
		if pid == m.get("active"):
			return False
		m["items"].pop(pid, None)
		try:
			os.remove(self._file(pid))
		except OSError:
			pass
		self.store.touch()
		return True


def to_json(p):
	return json.dumps(p.items(), ensure_ascii=False)
