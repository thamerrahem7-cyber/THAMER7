# -*- coding: utf-8 -*-
"""Update THAMER 7 Channels from inside the plugin: read the version file on GitHub, download the package,
install it with opkg."""
import json
import os
import re

REPO_RAW = "https://raw.githubusercontent.com/thamerrahem7-cyber/THAMER7/main/"
VERSION_URL = REPO_RAW + "channels-version.json"
INSTALLER_URL = REPO_RAW + "channels-installer.sh"
PKG = "enigma2-plugin-extensions-thamer7channels"


def vtuple(v):
	return tuple(int(x) for x in re.findall(r"\d+", v or "0")[:4])


def newer(remote, local):
	return vtuple(remote) > vtuple(local)


def ipk_name(version):
	return "%s_%s_all.ipk" % (PKG, version)


def ipk_url(version):
	return REPO_RAW + "packages/" + ipk_name(version)


def _open(url, timeout=20):
	try:
		from urllib.request import urlopen, Request
	except ImportError:
		from urllib2 import urlopen, Request
	req = Request(url, headers={"User-Agent": "THAMER7-updater", "Cache-Control": "no-cache"})
	try:
		return urlopen(req, timeout=timeout)
	except Exception as e:
		# old images often lack CA certificates: retry without verification (the package is checked by size)
		if "CERTIFICATE" not in str(e).upper() and "SSL" not in str(e).upper():
			raise
		import ssl
		return urlopen(req, timeout=timeout, context=ssl._create_unverified_context())


def parse_info(text):
	"""channels-version.json, or the VERSION= line of the installer as a fallback."""
	text = text.decode("utf-8", "replace") if isinstance(text, bytes) else text
	try:
		d = json.loads(text)
		if isinstance(d, dict) and d.get("version"):
			d.setdefault("notes_ar", [])
			d.setdefault("notes_en", [])
			d.setdefault("url", ipk_url(d["version"]))
			return d
	except ValueError:
		pass
	m = re.search(r'^VERSION="([0-9.]+)"', text, re.M)
	if m:
		return {"version": m.group(1), "notes_ar": [], "notes_en": [], "url": ipk_url(m.group(1))}
	raise ValueError("no version information")


def fetch_info(opener=_open):
	"""Latest release info: {version, url, size?, notes_ar, notes_en, date?}"""
	try:
		return parse_info(opener(VERSION_URL).read())
	except Exception:
		return parse_info(opener(INSTALLER_URL).read())


def download(info, dest_dir="/tmp", progress=None, opener=_open):
	"""Download the package. Returns its path."""
	path = os.path.join(dest_dir, ipk_name(info["version"]))
	r = opener(info["url"], 60)
	total = int(info.get("size") or 0)
	try:
		total = total or int(r.headers.get("Content-Length") or 0)
	except Exception:
		pass
	got = 0
	with open(path + ".part", "wb") as f:
		while True:
			chunk = r.read(65536)
			if not chunk:
				break
			f.write(chunk)
			got += len(chunk)
			if progress:
				progress(got, total)
	if got < 10000 or (info.get("size") and got != int(info["size"])):
		os.remove(path + ".part")
		raise IOError("incomplete download (%d bytes)" % got)
	with open(path + ".part", "rb") as f:
		if f.read(8) != b"!<arch>\n":
			os.remove(path + ".part")
			raise IOError("not a package")
	os.rename(path + ".part", path)
	return path


def install_cmd(path):
	# THAMER7_UPDATING keeps the package's remove script from deleting the plugin folder mid-update
	return "THAMER7_UPDATING=1 opkg install --force-reinstall --force-overwrite --force-downgrade %s 2>&1" % path


def install(path, runner=None):
	"""Install with opkg. Returns (ok, output)."""
	if runner is None:
		import subprocess
		p = subprocess.Popen(install_cmd(path), shell=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
		out = p.communicate()[0]
		code = p.returncode
	else:
		code, out = runner(install_cmd(path))
	out = out.decode("utf-8", "replace") if isinstance(out, bytes) else (out or u"")
	ok = code == 0 and "error" not in out.lower().replace("errors: 0", "")
	here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
	if runner is None and not os.path.exists(os.path.join(here, "plugin.py")):
		ok, out = False, (out or u"") + u"\nplugin files missing after install"
	try:
		os.remove(path)
	except OSError:
		pass
	return ok, out[-1500:]
