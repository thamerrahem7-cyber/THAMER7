# -*- coding: utf-8 -*-
"""Full backup to USB / HDD and one-press restore after flashing a new image.

A backup is one zip in <media>/thamer7_backup/ with the channel list, every bouquet, the tuner (DiSEqC)
settings, EPGImport channel maps, timers and THAMER 7's own data (order, locks, profiles, history)."""
import io
import json
import os
import re
import time
import zipfile

from . import paths

FOLDER = "thamer7_backup"
KEEP = 6
ETC_FILES = re.compile(r"^(lamedb5?|bouquets\.(tv|radio)|userbouquet\.[A-Za-z0-9_.\-]+\.(tv|radio)|blacklist|whitelist|"
	r"timers\.xml|autotimer\.xml)$")
SETTINGS_KEEP = re.compile(r"^config\.(Nims|plugins\.thamer7cm|ParentalControl)\.")
MEDIA = ("hdd", "usb", "usb2", "usb3", "mmc", "sdcard", "uuid")


def media_dirs():
	"""Writable storage that survives flashing (never the flash itself)."""
	out = []
	root = paths.p("/media")
	if not os.path.isdir(root):
		return out
	names = sorted(os.listdir(root), key=lambda n: (n not in MEDIA, n))
	for n in names:
		if n in ("net", "autofs", "cf", "ba", "upnp") or n.startswith("."):
			continue
		d = os.path.join(root, n)
		if not os.path.isdir(d) or not os.access(d, os.W_OK):
			continue
		try:
			st = os.statvfs(d)
			if st.f_bavail * st.f_frsize < 5 * 1024 * 1024:
				continue
		except (OSError, AttributeError):
			pass
		if not paths.ROOT and not os.path.ismount(d) and n not in MEDIA:
			continue
		out.append(d)
	return out


def _settings_lines(etc):
	fn = os.path.join(etc, "settings")
	if not os.path.exists(fn):
		return []
	with open(fn, "rb") as f:
		lines = f.read().decode("utf-8", "replace").splitlines()
	return [l for l in lines if SETTINGS_KEEP.match(l)]


def make(etc, data_dir, dest=None, label=u"", extra=None):
	"""Write a backup zip. Returns its path (or None when there is no storage)."""
	dest_root = dest or (media_dirs() or [None])[0]
	if not dest_root:
		return None
	folder = os.path.join(dest_root, FOLDER)
	if not os.path.isdir(folder):
		os.makedirs(folder)
	name = "thamer7_%s.zip" % time.strftime("%Y%m%d_%H%M%S")
	path = os.path.join(folder, name)
	files = 0
	with zipfile.ZipFile(path + ".part", "w", zipfile.ZIP_DEFLATED) as z:
		for fn in sorted(os.listdir(etc)):
			full = os.path.join(etc, fn)
			if ETC_FILES.match(fn) and os.path.isfile(full):
				z.write(full, "etc/" + fn)
				files += 1
		sl = _settings_lines(etc)
		if sl:
			z.writestr("settings.txt", u"\n".join(sl).encode("utf-8"))
		for fn in sorted(os.listdir(data_dir)) if os.path.isdir(data_dir) else []:
			full = os.path.join(data_dir, fn)
			if os.path.isfile(full) and not fn.endswith(".part"):
				z.write(full, "data/" + fn)
			elif os.path.isdir(full) and fn == "profiles":
				for root, _dirs, names in os.walk(full):
					for nm in names:
						fp = os.path.join(root, nm)
						z.write(fp, "data/" + os.path.relpath(fp, data_dir).replace(os.sep, "/"))
		epg = paths.epgimport_dir()
		if os.path.isdir(epg):
			for fn in sorted(os.listdir(epg)):
				if fn.endswith((".xml", ".conf")) and os.path.isfile(os.path.join(epg, fn)):
					z.write(os.path.join(epg, fn), "epgimport/" + fn)
		meta = {"thamer7_vault": 1, "t": int(time.time()), "label": label, "files": files}
		meta.update(extra or {})
		z.writestr("meta.json", json.dumps(meta, ensure_ascii=False))
	os.rename(path + ".part", path)
	prune(folder)
	return path


def prune(folder, keep=KEEP):
	zs = sorted(f for f in os.listdir(folder) if f.startswith("thamer7_") and f.endswith(".zip"))
	for f in zs[:-keep]:
		try:
			os.remove(os.path.join(folder, f))
		except OSError:
			pass


def info(path):
	try:
		with zipfile.ZipFile(path) as z:
			meta = json.loads(z.read("meta.json").decode("utf-8"))
			names = z.namelist()
	except Exception:
		return None
	meta["path"] = path
	meta["size"] = os.path.getsize(path)
	meta["media"] = os.path.basename(os.path.dirname(os.path.dirname(path)))
	meta["bouquets"] = sum(1 for n in names if n.startswith("etc/userbouquet."))
	meta["has_tuner"] = "settings.txt" in names
	return meta


def find_all():
	"""Every THAMER 7 backup on every storage, newest first."""
	out = []
	for d in media_dirs():
		folder = os.path.join(d, FOLDER)
		if not os.path.isdir(folder):
			continue
		for f in os.listdir(folder):
			if f.startswith("thamer7_") and f.endswith(".zip"):
				i = info(os.path.join(folder, f))
				if i:
					out.append(i)
	out.sort(key=lambda m: -m.get("t", 0))
	return out


def restore(path, etc, data_dir):
	"""Put the backup back. Returns (written files, settings lines that need a hard GUI restart)."""
	written = []
	settings = []
	with zipfile.ZipFile(path) as z:
		names = z.namelist()
		if "meta.json" not in names:
			raise ValueError("not a THAMER 7 backup")
		for n in names:
			parts = n.split("/")
			if len(parts) < 2 and n != "settings.txt":
				continue
			if ".." in parts:
				continue
			if n == "settings.txt":
				settings = [l for l in z.read(n).decode("utf-8", "replace").splitlines() if SETTINGS_KEEP.match(l)]
				continue
			top, rest = parts[0], "/".join(parts[1:])
			if top == "etc" and ETC_FILES.match(rest):
				dst = os.path.join(etc, rest)
			elif top == "data" and rest:
				dst = os.path.join(data_dir, *rest.split("/"))
			elif top == "epgimport" and re.match(r"^[A-Za-z0-9_.\-]+\.(xml|conf)$", rest):
				dst = os.path.join(paths.epgimport_dir(), rest)
			else:
				continue
			d = os.path.dirname(dst)
			if not os.path.isdir(d):
				os.makedirs(d)
			with open(dst + ".t7tmp", "wb") as f:
				f.write(z.read(n))
			os.rename(dst + ".t7tmp", dst)
			written.append(rest)
	return written, settings


def merge_settings(etc, lines):
	"""Write tuner / plugin settings into enigma2's settings file (call right before a hard GUI restart)."""
	if not lines:
		return 0
	fn = os.path.join(etc, "settings")
	cur = []
	if os.path.exists(fn):
		with open(fn, "rb") as f:
			cur = f.read().decode("utf-8", "replace").splitlines()
	keys = set(l.split("=", 1)[0] for l in lines)
	kept = [l for l in cur if l.split("=", 1)[0] not in keys]
	with open(fn + ".t7tmp", "wb") as f:
		f.write((u"\n".join(kept + lines) + u"\n").encode("utf-8"))
	os.rename(fn + ".t7tmp", fn)
	return len(lines)


def zip_bytes(path):
	with open(path, "rb") as f:
		return f.read()


def is_backup(data):
	try:
		with zipfile.ZipFile(io.BytesIO(data)) as z:
			return "meta.json" in z.namelist()
	except Exception:
		return False
