# -*- coding: utf-8 -*-
"""Share codes, kids mode, picon download, weekly report and the after-update system check."""
import base64
import os
import re
import socket
import time
import zlib

from . import paths
from .classifier import CATEGORY_CODES, COUNTRY_CODES

# ====================================================================== share code
def order_code(picks, headers=False):
	"""Short code for "your own order", e.g. T7-AQEB-SEAQ. Types / countries take one byte, satellites two."""
	b = bytearray([0x10 | (1 if headers else 0)])
	for kind, val in picks:
		if kind == "category" and val in CATEGORY_CODES:
			b.append(CATEGORY_CODES.index(val))
		elif kind == "country" and val in COUNTRY_CODES:
			b.append(0x40 | COUNTRY_CODES.index(val))
		elif kind == "sat":
			p = int(val) % 3600
			b += bytearray([0x80 | (p >> 8), p & 0xFF])
	b.append(zlib.crc32(bytes(b)) & 0xFF)
	s = base64.b32encode(bytes(b)).decode("ascii").rstrip("=")
	return "T7-" + "-".join(s[i:i + 4] for i in range(0, len(s), 4))


def parse_order_code(code):
	"""Returns (picks, headers) or raises ValueError."""
	s = re.sub(r"[^A-Z2-7]", "", re.sub(r"^\s*T7", "", (code or "").upper()))
	s += "=" * (-len(s) % 8)
	try:
		b = bytearray(base64.b32decode(s))
	except Exception:
		raise ValueError("bad code")
	if len(b) < 3 or (b[0] & 0xF0) != 0x10 or (zlib.crc32(bytes(b[:-1])) & 0xFF) != b[-1]:
		raise ValueError("bad code")
	headers = bool(b[0] & 1)
	picks = []
	body = b[1:-1]
	i = 0
	while i < len(body):
		c = body[i]
		if c & 0x80:
			if i + 1 >= len(body):
				raise ValueError("bad code")
			v = ((c & 0x0F) << 8) | body[i + 1]
			picks.append(("sat", v if v < 1800 else v - 3600))
			i += 2
			continue
		if c & 0x40:
			if (c & 0x3F) < len(COUNTRY_CODES):
				picks.append(("country", COUNTRY_CODES[c & 0x3F]))
		elif c < len(CATEGORY_CODES):
			picks.append(("category", CATEGORY_CODES[c]))
		i += 1
	if not picks:
		raise ValueError("bad code")
	return picks, headers


# ====================================================================== kids mode
KIDS_BOUQUET = "userbouquet.thamer7_kids.tv"
KIDS_DEFAULT = {"on": False, "pin": "", "limit": 120, "blocked": ["movies", "series", "music"], "used": {}, "refs": []}
KIDS_OK = ("kids",)


def kids_cfg(store):
	k = store.data.setdefault("kids", dict(KIDS_DEFAULT))
	for a, v in KIDS_DEFAULT.items():
		k.setdefault(a, v if not isinstance(v, (list, dict)) else type(v)(v))
	return k


def kids_services(db, classifier, limit=150):
	"""Kids channels on your satellites, free ones first."""
	out = []
	for svc in db.services.values():
		if svc.is_radio or not svc.name.strip():
			continue
		t = classifier.classify(svc.name, svc.provider, svc.stype, svc.key)
		if t.category in KIDS_OK:
			out.append(svc)
	out.sort(key=lambda s: (not s.fta, s.name.lower()))
	return out[:limit]


def blocked_refs(bouquets, db, classifier, categories):
	cats = set(categories)
	out = []
	seen = set()
	for b in bouquets:
		for e in b.entries:
			if e.kind != "service" or not e.key or e.ref in seen:
				continue
			svc = db.get(e.key)
			if not svc:
				continue
			if classifier.classify(svc.name, svc.provider, svc.stype, e.key).category in cats:
				out.append(_norm_ref(e.ref))
				seen.add(e.ref)
	return out


def _norm_ref(ref):
	parts = ref.split(":")
	return ":".join(parts[:10]) + ":" if len(parts) >= 10 else ref


def write_blacklist(etc, add, remove):
	"""Enigma2 parental-control blacklist: add our refs, drop the ones we added before; keep the user's own."""
	fn = os.path.join(etc, "blacklist")
	cur = []
	if os.path.exists(fn):
		with open(fn) as f:
			cur = [l.strip() for l in f if l.strip()]
	rm = set(remove)
	new = [l for l in cur if l not in rm]
	have = set(new)
	new += [r for r in add if r not in have]
	with open(fn + ".t7tmp", "w") as f:
		f.write("\n".join(new) + ("\n" if new else ""))
	os.rename(fn + ".t7tmp", fn)
	return len(new)


def kids_used_today(store):
	return kids_cfg(store)["used"].get(time.strftime("%Y%m%d"), 0)


def kids_add_time(store, seconds):
	k = kids_cfg(store)
	day = time.strftime("%Y%m%d")
	k["used"] = {d: v for d, v in k["used"].items() if d >= time.strftime("%Y%m%d", time.localtime(time.time() - 7 * 86400))}
	k["used"][day] = k["used"].get(day, 0) + int(seconds)
	store.touch()
	return k["used"][day]


# ====================================================================== picons
def picon_file(ref):
	return "_".join(_norm_ref(ref).rstrip(":").split(":")) + ".png"


def picon_url(template, ref, name, snp):
	return (template.replace("{ref}", picon_file(ref)[:-4]).replace("{name}", name or "")
		.replace("{snp}", snp or ""))


def snp_name(name):
	"""Service-name picon style: lowercase, latin letters and digits only ("MBC 2 HD" -> "mbc2hd")."""
	s = (name or u"").lower().replace("&", "and").replace("+", "plus").replace("*", "star")
	return re.sub(r"[^a-z0-9]", "", s)


def fetch(url, timeout=12):
	try:
		from urllib.request import urlopen, Request
	except ImportError:
		from urllib2 import urlopen, Request
	req = Request(url, headers={"User-Agent": "THAMER7"})
	data = urlopen(req, timeout=timeout).read()
	if not data.startswith(b"\x89PNG"):
		raise ValueError("not a png")
	return data


def download_picons(items, template, dest, progress=None, fetcher=fetch):
	"""items: [(ref, name)]. Tries {ref} then {snp} URLs. Returns (done, failed)."""
	if not os.path.isdir(dest):
		os.makedirs(dest)
	done, failed = 0, 0
	for i, (ref, name) in enumerate(items):
		target = os.path.join(dest, picon_file(ref))
		urls = [picon_url(template, ref, name, snp_name(name))]
		if "{snp}" not in template and "{ref}" in template:
			urls.append(picon_url(template.replace("{ref}", "{snp}"), ref, name, snp_name(name)))
		ok = False
		for u in urls:
			try:
				data = fetcher(u)
			except Exception:
				continue
			with open(target + ".part", "wb") as f:
				f.write(data)
			os.rename(target + ".part", target)
			ok = True
			break
		done += ok
		failed += not ok
		if progress:
			progress(i + 1, len(items), name)
	return done, failed


# ====================================================================== weekly report
def weekly(eng, days=7):
	since = time.time() - days * 86400
	hist = [h for h in eng.backups.history(500) if h.get("t", 0) >= since]
	by = {}
	for h in hist:
		by[h.get("action")] = by.get(h.get("action"), 0) + 1
	fixed = 0
	for h in hist:
		if h.get("action") == "repair":
			fixed += len((h.get("details") or {}).get("channels", []))
	new = [n for n in eng.store.data.get("new_found", []) if n.get("t", 0) >= since]
	daily = eng.store.data.get("daily", {})
	week_days = [time.strftime("%Y%m%d", time.localtime(time.time() - i * 86400)) for i in range(days)]
	tot = {}
	for d in week_days:
		for ks, sec in daily.get(d, {}).items():
			tot[ks] = tot.get(ks, 0) + sec
	names = dict((ks, w.get("n", "")) for ks, w in eng.store["watch"].items())
	top = sorted(tot.items(), key=lambda kv: -kv[1])[:5]
	per_day = [round(sum(daily.get(d, {}).values()) / 3600.0, 1) for d in reversed(week_days)]
	h = eng.health()
	verdicts, _d = eng.signal_report()
	return {
		"fixed": fixed, "changes": len(hist), "sorts": by.get("sort", 0), "cleans": by.get("clean", 0) + by.get("edit", 0),
		"new": len(new), "new_names": [n.get("name", "") for n in new][:6],
		"hours": round(sum(tot.values()) / 3600.0, 1), "per_day": per_day,
		"top": [(names.get(ks, ks), round(sec / 3600.0, 1)) for ks, sec in top],
		"health": h.get("score", 0), "broken": h.get("broken", 0), "dead": len(eng.dead()),
		"signal": [(v["pos"], v["status"]) for v in verdicts], "lost": eng.lost_sats(),
	}


def add_daily(store, keystr, seconds):
	day = time.strftime("%Y%m%d")
	d = store.data.setdefault("daily", {})
	d.setdefault(day, {})
	d[day][keystr] = d[day].get(keystr, 0) + int(seconds)
	if len(d) > 15:
		for k in sorted(d)[:-15]:
			d.pop(k, None)


# ====================================================================== after-update check
def image_id():
	"""A string that changes when the receiver image is updated or re-flashed."""
	parts = []
	for fn in ("/etc/image-version", "/etc/issue", "/etc/version"):
		fp = paths.p(fn)
		if os.path.exists(fp):
			try:
				with open(fp, "rb") as f:
					txt = f.read(2000).decode("utf-8", "replace")
			except IOError:
				continue
			keep = [l for l in txt.splitlines() if re.match(r"^(distro|version|build|imageversion|imagebuild|date)", l, re.I)]
			parts.append(u"|".join(keep) if keep else txt.strip()[:120])
	return u"#".join(parts)


def image_name():
	fp = paths.p("/etc/image-version")
	d = {}
	if os.path.exists(fp):
		with open(fp, "rb") as f:
			for l in f.read().decode("utf-8", "replace").splitlines():
				if "=" in l:
					a, b = l.split("=", 1)
					d[a.strip().lower()] = b.strip()
	name = (d.get("distro") or d.get("creator") or "").strip()
	ver = (d.get("imageversion") or d.get("version") or "").strip()
	return (name + " " + ver).strip() or u"Enigma2"


def _port_open(port):
	s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
	s.settimeout(0.6)
	try:
		s.connect(("127.0.0.1", port))
		return True
	except Exception:
		return False
	finally:
		s.close()


def checks(eng, plugin_dir, port=8787, web_on=True):
	"""[(key, ok, detail)] - ok is True / False / None (= only a hint)."""
	import sys
	from . import vault
	out = []
	need = ["plugin.py", "e2.py", "fonts/t7_regular.ttf", "fonts/t7_bold.ttf", "ui/screens.py", "core/engine.py"]
	missing = [n for n in need if not os.path.exists(os.path.join(plugin_dir, n))]
	out.append(("chk_files", not missing, u", ".join(missing) or u"OK"))
	out.append(("chk_python", sys.version_info[0] >= 3, u"Python %d.%d" % sys.version_info[:2]))
	n = len(eng.db.services) if eng.db else 0
	out.append(("chk_lamedb", n > 0, u"%d" % n))
	ub = eng.user_bouquets()
	out.append(("chk_bouquets", bool(ub), u"%d" % len(ub)))
	tuner = os.path.exists(os.path.join(eng.etc, "settings")) and any(
		l.startswith("config.Nims.") for l in open(os.path.join(eng.etc, "settings"), "rb").read().decode("utf-8", "replace").splitlines())
	out.append(("chk_tuner", tuner, u""))
	out.append(("chk_picons", bool(paths.picon_dirs()), u", ".join(paths.picon_dirs()[:2])))
	epg = os.path.isdir(paths.p("/usr/lib/enigma2/python/Plugins/Extensions/EPGImport"))
	out.append(("chk_epg", epg if epg else None, u""))
	skin = os.path.isdir(paths.p("/usr/share/enigma2/THAMER7"))
	out.append(("chk_skin", skin if skin else None, u""))
	if web_on:
		out.append(("chk_web", _port_open(port), u":%d" % port))
	media = vault.media_dirs()
	backups = vault.find_all()
	out.append(("chk_backup", bool(backups) if media else None, backups[0]["media"] if backups else u""))
	try:
		st = os.statvfs(paths.p("/") or "/")
		free = st.f_bavail * st.f_frsize // (1024 * 1024)
		out.append(("chk_space", free >= 5, u"%d MB" % free))
	except (OSError, AttributeError):
		pass
	return out
