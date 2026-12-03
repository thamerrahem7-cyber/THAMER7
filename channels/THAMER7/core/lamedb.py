# -*- coding: utf-8 -*-
"""Reader/writer for Enigma2 lamedb (version 4) and lamedb5 (version 5)."""
import os
import re

RADIO_TYPES = (2, 10)
HD_TYPES = (0x11, 0x19, 0x1F, 0x20, 0x86)

SAT_NAMES = {
	3530: "Nilesat/Eutelsat 7.0W", 3520: "Eutelsat 8.0W", 3592: "Thor 0.8W", 3550: "Eutelsat 5.0W",
	260: "Arabsat/Badr 26.0E", 255: "Es'hail 25.5E", 130: "Hotbird 13.0E", 192: "Astra 19.2E",
	235: "Astra 23.5E", 282: "Astra 28.2E", 420: "Turksat 42.0E", 525: "Yahsat 52.5E", 310: "Turksat 31.0E",
	3560: "Amos 4.0W", 3300: "Hispasat 30.0W", 3450: "Telstar 15.0W",
	3475: "Eutelsat 12.5W", 570: "NSS 57.0E", 600: "Intelsat 60.0E", 750: "ABS 75.0E", 330: "Eutelsat 33.0E",
	100: "Eutelsat 10.0E", 48: "Astra 4.8E", 30: "Eutelsat 3.0E", 520: "TurkmenAlem 52.0E", 530: "Express 53.0E",
	460: "Azerspace 46.0E", 450: "Intelsat 45.0E", 390: "Hellas Sat 39.0E", 360: "Eutelsat 36.0E",
	305: "Arabsat 30.5E", 200: "Arabsat 20.0E", 160: "Eutelsat 16.0E", 90: "Eutelsat 9.0E",
	70: "Eutelsat 7.0E", 620: "Intelsat 62.0E", 685: "Intelsat 68.5E",
}
SAT_NAMES_AR = {
	3530: u"نايل سات 7 غرب", 260: u"عرب سات / بدر 26 شرق", 255: u"سهيل سات 25.5 شرق",
	130: u"هوت بيرد 13 شرق", 192: u"أسترا 19.2 شرق", 420: u"ترك سات 42 شرق", 525: u"ياه سات 52.5 شرق",
	305: u"عرب سات 30.5 شرق", 200: u"عرب سات 20 شرق", 3520: u"يوتلسات 8 غرب", 310: u"ترك سات 31 شرق",
	235: u"أسترا 23.5 شرق", 282: u"أسترا 28.2 شرق", 360: u"يوتلسات 36 شرق", 390: u"هيلاس سات 39 شرق",
	460: u"أزرسبيس 46 شرق", 450: u"إنتلسات 45 شرق", 620: u"إنتلسات 62 شرق", 685: u"إنتلسات 68.5 شرق",
	160: u"يوتلسات 16 شرق", 90: u"يوتلسات 9 شرق", 70: u"يوتلسات 7 شرق", 3592: u"ثور 0.8 غرب",
	3550: u"يوتلسات 5 غرب", 330: u"يوتلسات 33 شرق", 100: u"يوتلسات 10 شرق", 570: u"NSS 57 شرق",
}


_XML_NAMES = {}


def load_sat_names(candidates=None):
	"""Satellite names from the receiver's own satellites.xml (position -> name)."""
	import re as _re
	from . import paths as _paths
	if _XML_NAMES:
		return _XML_NAMES
	cands = candidates or [_paths.p(x) for x in ("/etc/tuxbox/satellites.xml", "/etc/enigma2/satellites.xml",
		"/usr/share/tuxbox/satellites.xml", "/var/etc/satellites.xml")]
	for path in cands:
		if not os.path.exists(path):
			continue
		try:
			text = _read(path)
		except Exception:
			continue
		for m in _re.finditer(r'<sat\s[^>]*>', text):
			tag = m.group(0)
			nm = _re.search(r'name="([^"]*)"', tag)
			ps = _re.search(r'position="(-?\d+)"', tag)
			if nm and ps:
				pos = int(ps.group(1))
				if pos < 0:
					pos += 3600
				_XML_NAMES.setdefault(pos, nm.group(1).replace("&amp;", "&"))
		if _XML_NAMES:
			break
	return _XML_NAMES


def orbital(pos):
	if pos is None:
		return "?"
	if pos > 1800:
		return "%.1fW" % ((3600 - pos) / 10.0)
	return "%.1fE" % (pos / 10.0)


def sat_name(pos, lang="en"):
	if lang == "ar" and pos in SAT_NAMES_AR:
		return SAT_NAMES_AR[pos]
	xml = load_sat_names()        # the receiver's own names come first
	if pos in xml:
		return xml[pos]
	if pos in SAT_NAMES:
		return SAT_NAMES[pos]
	if pos is None:
		return "?"
	if pos > 1800:
		return "%.1fW" % ((3600 - pos) / 10.0)
	return "%.1fE" % (pos / 10.0)


def key_str(key):
	return ":".join("%x" % v for v in key)


def parse_ref(ref):
	"""Return (sid, tsid, onid, ns) for a DVB service reference, else None."""
	if not ref:
		return None
	f = ref.strip().split(":")
	if len(f) < 10 or f[0] != "1":
		return None
	try:
		flags = int(f[1], 16)
		if flags & 0x40 or flags & 0x07:  # marker / directory
			return None
		sid, tsid, onid, ns = (int(f[i], 16) for i in (3, 4, 5, 6))
	except ValueError:
		return None
	if sid == 0 and tsid == 0 and onid == 0:
		return None
	return (sid, tsid, onid, ns)


def ref_type(ref):
	try:
		return int(ref.split(":")[2], 16)
	except (ValueError, IndexError):
		return 1


def make_ref(stype, key):
	sid, tsid, onid, ns = key
	return "1:0:%X:%X:%X:%X:%X:0:0:0:" % (stype, sid, tsid, onid, ns)


def ns_pos(ns):
	p = (ns >> 16) & 0xFFFF
	if p in (0xFFFF, 0xEEEE, 0xDDDD):
		return None
	return p


class Transponder(object):
	__slots__ = ("ns", "tsid", "onid", "kind", "params", "extra")

	def __init__(self, ns, tsid, onid, kind="s", params=None, extra=""):
		self.ns, self.tsid, self.onid = ns, tsid, onid
		self.kind = kind
		self.params = params or []
		self.extra = extra

	@property
	def key(self):
		return (self.ns, self.tsid, self.onid)

	def _p(self, i, default=0):
		try:
			return int(self.params[i])
		except (IndexError, ValueError):
			return default

	@property
	def freq(self):
		return self._p(0) // 1000

	@property
	def sr(self):
		return self._p(1) // 1000

	@property
	def pol(self):
		return "HVLR"[self._p(2) % 4] if self.kind == "s" else ""

	@property
	def pos(self):
		if self.kind != "s":
			return None
		p = self._p(4)
		return p + 3600 if p < 0 else p

	def label(self):
		if self.kind == "s":
			return "%d %s %d" % (self.freq, self.pol, self.sr)
		return "%d" % self.freq

	def to_dict(self):
		return {"ns": "%x" % self.ns, "tsid": "%x" % self.tsid, "onid": "%x" % self.onid,
			"kind": self.kind, "params": self.params}

	@classmethod
	def from_dict(cls, d):
		return cls(int(d["ns"], 16), int(d["tsid"], 16), int(d["onid"], 16), d.get("kind", "s"),
			[str(x) for x in d.get("params", [])])


class Service(object):
	__slots__ = ("sid", "ns", "tsid", "onid", "stype", "number", "name", "data", "rest")

	def __init__(self, sid, ns, tsid, onid, stype, number=0, name="", data="", rest=None):
		self.sid, self.ns, self.tsid, self.onid = sid, ns, tsid, onid
		self.stype, self.number = stype, number
		self.name, self.data = name, data
		self.rest = rest or []

	@property
	def key(self):
		return (self.sid, self.tsid, self.onid, self.ns)

	@property
	def tp_key(self):
		return (self.ns, self.tsid, self.onid)

	@property
	def provider(self):
		for part in self.data.split(","):
			if part.startswith("p:"):
				return part[2:]
		return ""

	@property
	def caids(self):
		return [part[2:] for part in self.data.split(",") if part.startswith("C:")]

	@property
	def fta(self):
		return not self.caids

	@property
	def is_radio(self):
		return self.stype in RADIO_TYPES

	@property
	def pos(self):
		return ns_pos(self.ns)

	def ref(self):
		return make_ref(self.stype, self.key)

	def to_dict(self):
		return {"sid": "%x" % self.sid, "ns": "%x" % self.ns, "tsid": "%x" % self.tsid,
			"onid": "%x" % self.onid, "stype": self.stype, "name": self.name, "data": self.data}

	@classmethod
	def from_dict(cls, d):
		return cls(int(d["sid"], 16), int(d["ns"], 16), int(d["tsid"], 16), int(d["onid"], 16),
			int(d.get("stype", 1)), 0, d.get("name", ""), d.get("data", "p:" + d.get("provider", "")))


class LameDB(object):
	def __init__(self):
		self.version = 4
		self.header = "eDVB services /4/"
		self.transponders = {}
		self.tp_order = []
		self.services = {}
		self.svc_order = []
		self.trailer = []
		self.path = None

	# ---------- parsing ----------
	@classmethod
	def load(cls, etc_dir):
		db = cls()
		p5 = os.path.join(etc_dir, "lamedb5")
		p4 = os.path.join(etc_dir, "lamedb")
		# use whichever file Enigma2 wrote last (images differ in which one they keep up to date)
		have = [p for p in (p4, p5) if os.path.exists(p)]
		if not have:
			return db
		path = max(have, key=lambda p: (os.path.getmtime(p), p == p4))
		text = _read(path)
		if text.lstrip().startswith("eDVB services /5/"):
			db.parse_v5(text)
		else:
			db.parse_v4(text)
		db.path = path
		return db

	@classmethod
	def from_text(cls, text):
		db = cls()
		if text.lstrip().startswith("eDVB services /5/"):
			db.parse_v5(text)
		else:
			db.parse_v4(text)
		return db

	def _add_tp(self, tp):
		if tp.key not in self.transponders:
			self.tp_order.append(tp.key)
		self.transponders[tp.key] = tp

	def _add_svc(self, s):
		if s.key not in self.services:
			self.svc_order.append(s.key)
		self.services[s.key] = s

	def parse_v4(self, text):
		lines = text.splitlines()
		self.version = 4
		if lines:
			self.header = lines[0]
		i, n = 1, len(lines)
		while i < n and lines[i].strip() != "transponders":
			i += 1
		i += 1
		while i < n and lines[i].strip() != "end":
			key = lines[i].strip()
			if not key:
				i += 1
				continue
			tline = lines[i + 1].strip() if i + 1 < n else ""
			i += 2
			while i < n and lines[i].strip() != "/":
				i += 1
			i += 1
			try:
				ns, tsid, onid = (int(x, 16) for x in key.split(":")[:3])
			except ValueError:
				continue
			kind, _, body = tline.partition(" ")
			body, _, extra = body.partition(",")
			self._add_tp(Transponder(ns, tsid, onid, kind, body.split(":"), extra))
		i += 1
		while i < n and lines[i].strip() != "services":
			i += 1
		i += 1
		while i < n and lines[i].strip() != "end":
			head = lines[i].strip()
			if not head:
				i += 1
				continue
			name = lines[i + 1] if i + 1 < n else ""
			data = lines[i + 2] if i + 2 < n else ""
			i += 3
			f = head.split(":")
			try:
				sid, ns, tsid, onid = (int(x, 16) for x in f[:4])
				stype = int(f[4])  # decimal in lamedb
				number = int(f[5]) if len(f) > 5 and f[5] else 0
			except ValueError:
				continue
			self._add_svc(Service(sid, ns, tsid, onid, stype, number, name, data, f[6:]))
		self.trailer = lines[i + 1:] if i < n else []

	def parse_v5(self, text):
		self.version = 5
		rx = re.compile(r'^s:([0-9a-fA-F:]+),"(.*)"(?:,(.*))?$')
		for line in text.splitlines():
			if line.startswith("eDVB services"):
				self.header = line
			elif line.startswith("t:"):
				key, _, rest = line[2:].partition(",")
				try:
					ns, tsid, onid = (int(x, 16) for x in key.split(":")[:3])
				except ValueError:
					continue
				kind, _, body = rest.partition(":")
				body, _, extra = body.partition(",")
				self._add_tp(Transponder(ns, tsid, onid, kind, body.split(":"), extra))
			elif line.startswith("s:"):
				m = rx.match(line)
				if not m:
					continue
				f = m.group(1).split(":")
				try:
					sid, ns, tsid, onid = (int(x, 16) for x in f[:4])
					stype = int(f[4])
					number = int(f[5]) if len(f) > 5 and f[5] else 0
				except ValueError:
					continue
				self._add_svc(Service(sid, ns, tsid, onid, stype, number, m.group(2), m.group(3) or "", f[6:]))

	# ---------- writing ----------
	def to_text(self):
		out = []
		if self.version == 5:
			out.append("eDVB services /5/")
			out.append("# Transponders: t:dvb_namespace:transport_stream_id:original_network_id,FEPARMS")
			out.append("# Services: s:service_id:dvb_namespace:transport_stream_id:original_network_id:service_type:service_number:source_id,\"service_name\"[,\"service_provider\"]")
			for k in self.tp_order:
				t = self.transponders[k]
				out.append("t:%08x:%04x:%04x,%s:%s%s" % (t.ns, t.tsid, t.onid, t.kind, ":".join(t.params), ("," + t.extra) if t.extra else ""))
			for k in self.svc_order:
				s = self.services[k]
				head = "%04x:%08x:%04x:%04x:%d:%d" % (s.sid, s.ns, s.tsid, s.onid, s.stype, s.number)
				if s.rest:
					head += ":" + ":".join(s.rest)
				out.append('s:%s,"%s"%s' % (head, s.name, ("," + s.data) if s.data else ""))
			return "\n".join(out) + "\n"
		out.append(self.header if "/4/" in (self.header or "") else "eDVB services /4/")
		out.append("transponders")
		for k in self.tp_order:
			t = self.transponders[k]
			out.append("%08x:%04x:%04x" % (t.ns, t.tsid, t.onid))
			out.append("\t%s %s%s" % (t.kind, ":".join(t.params), ("," + t.extra) if t.extra else ""))
			out.append("/")
		out.append("end")
		out.append("services")
		for k in self.svc_order:
			s = self.services[k]
			head = "%04x:%08x:%04x:%04x:%d:%d" % (s.sid, s.ns, s.tsid, s.onid, s.stype, s.number)
			if s.rest:
				head += ":" + ":".join(s.rest)
			out.append(head)
			out.append(s.name)
			out.append(s.data)
		out.append("end")
		out.extend(self.trailer)
		return "\n".join(out) + "\n"

	def save(self, path=None):
		path = path or self.path
		_write(path, self.to_text())

	# ---------- helpers ----------
	def add_transponder(self, tp):
		self._add_tp(tp)

	def add_service(self, s):
		self._add_svc(s)

	def get(self, key):
		return self.services.get(key)

	def tp_of(self, svc):
		return self.transponders.get(svc.tp_key)

	def positions(self):
		out = {}
		for s in self.services.values():
			p = s.pos
			if p is not None:
				out[p] = out.get(p, 0) + 1
		return out


def _read(path):
	with open(path, "rb") as f:
		return f.read().decode("utf-8", "replace")


def _write(path, text):
	tmp = path + ".t7tmp"
	with open(tmp, "wb") as f:
		f.write(text.encode("utf-8"))
	os.rename(tmp, path)
