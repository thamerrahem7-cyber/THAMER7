# -*- coding: utf-8 -*-
"""Enigma2 glue: configuration, the shared Engine instance and receiver hooks."""
import os
import socket
import time

from Components.config import (config, ConfigSubsection, ConfigYesNo, ConfigSelection, ConfigText,
	ConfigInteger)

from .core import i18n
from .core.engine import Engine, Hooks
from .core.classifier import COUNTRIES

config.plugins.thamer7cm = ConfigSubsection()
_c = config.plugins.thamer7cm
_c.language = ConfigSelection(default="ar", choices=[("auto", "Auto"), ("ar", u"العربية"), ("en", "English")])
_c.auto_fix = ConfigYesNo(default=True)
_c.check_every = ConfigSelection(default="60", choices=[("30", "30 min"), ("60", "1 h"), ("180", "3 h"),
	("360", "6 h"), ("720", "12 h")])
_c.standby_probe = ConfigYesNo(default=False)
_c.notify_new = ConfigYesNo(default=True)
_c.countries = ConfigText(default="IQ,SA,AE,KW,QA,EG", fixed_size=False)
_c.community_url = ConfigText(default="", fixed_size=False)
_c.report = ConfigYesNo(default=False)
_c.report_url = ConfigText(default="", fixed_size=False)
_c.now_bouquet = ConfigYesNo(default=True)
_c.seasonal = ConfigYesNo(default=True)
_c.events = ConfigYesNo(default=True)
_c.web = ConfigYesNo(default=True)
_c.port = ConfigInteger(default=8787, limits=(1025, 65000))
_c.animations = ConfigYesNo(default=True)
_c.intro = ConfigYesNo(default=True)
_c.keep = ConfigSelection(default="15", choices=[("5", "5"), ("10", "10"), ("15", "15"), ("30", "30")])
_c.main_bouquet = ConfigText(default="", fixed_size=False)
_c.peer = ConfigText(default="", fixed_size=False)
_c.peer_pin = ConfigText(default="", fixed_size=False)
_c.last_bouquet = ConfigText(default="", fixed_size=False)
_c.output = ConfigSelection(default="new", choices=[("new", u"مفضلة جديدة / New bouquet"), ("inplace", u"نفس المفضلة / Same bouquet")])
_c.output_name = ConfigText(default=u"مرتبة - THAMER 7", fixed_size=False)

CFG = _c

_engine = [None]
_session = [None]


def apply_language():
	code = CFG.language.value
	if code == "auto":
		try:
			code = config.osd.language.value
		except Exception:
			code = "en"
	i18n.set_lang(code)
	try:
		ar = i18n.lang() == "ar"
		CFG.output.setChoices([("new", u"مفضلة جديدة (الأصل لا يتغير)" if ar else u"New bouquet (original unchanged)"),
			("inplace", u"نفس المفضلة" if ar else u"Same bouquet")], default="new")
	except Exception:
		pass


def is_rtl():
	return i18n.lang() == "ar"


def settings_dict():
	return {
		"auto_fix": CFG.auto_fix.value, "notify_new": CFG.notify_new.value,
		"countries": [x.strip().upper() for x in CFG.countries.value.split(",") if x.strip()],
		"community_url": CFG.community_url.value.strip(), "report": CFG.report.value,
		"report_url": CFG.report_url.value.strip(), "now_bouquet": CFG.now_bouquet.value,
		"seasonal": CFG.seasonal.value, "events": CFG.events.value, "keep": int(CFG.keep.value),
		"main_bouquet": CFG.main_bouquet.value,
		"output": CFG.output.value, "output_name": CFG.output_name.value.strip() or u"مرتبة - THAMER 7",
	}


def country_choices():
	return [(c, ar if is_rtl() else en) for c, ar, en, _k in COUNTRIES]


class E2Hooks(Hooks):
	def reload(self):
		try:
			from enigma import eDVBDB
			db = eDVBDB.getInstance()
			db.reloadServicelist()
			db.reloadBouquets()
		except Exception as e:
			print("[THAMER7] reload failed: %s" % e)

	def fix_timers(self, ref_map):
		try:
			import NavigationInstance
			from ServiceReference import ServiceReference
			from .core.lamedb import parse_ref
			rt = NavigationInstance.instance.RecordTimer
		except Exception:
			return Hooks.fix_timers(self, ref_map)
		by_key = dict((parse_ref(o), n) for o, n in ref_map.items())
		count = 0
		for t in list(rt.timer_list) + list(getattr(rt, "processed_timers", [])):
			try:
				k = parse_ref(str(t.service_ref.ref.toString()))
			except Exception:
				continue
			if k in by_key:
				t.service_ref = ServiceReference(by_key[k])
				count += 1
		if count:
			rt.saveTimer()
		return count

	def service_name(self, ref):
		try:
			from ServiceReference import ServiceReference
			n = ServiceReference(ref).getServiceName()
			return n.replace("\xc2\x86", "").replace("\xc2\x87", "") if n else None
		except Exception:
			return None

	def notify(self, text):
		try:
			from Tools import Notifications
			from Screens.MessageBox import MessageBox
			Notifications.AddPopup(text, MessageBox.TYPE_INFO, 12, "THAMER7_%d" % int(time.time()))
		except Exception as e:
			print("[THAMER7] %s" % text, e)

	def report(self, url, payload):
		from twisted.internet import threads
		from .core.community import send_report
		threads.deferToThread(send_report, url, payload).addErrback(lambda f: None)


def engine():
	if _engine[0] is None:
		apply_language()
		_engine[0] = Engine(settings=settings_dict(), hooks=E2Hooks())
	return _engine[0]


def refresh_settings():
	apply_language()
	if _engine[0] is not None:
		_engine[0].settings.update(settings_dict())


def set_session(session):
	_session[0] = session


def session():
	return _session[0]


def local_ip():
	try:
		sk = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
		sk.connect(("10.255.255.255", 1))
		ip = sk.getsockname()[0]
		sk.close()
		return ip
	except Exception:
		return "receiver-ip"


def epg_rows(eng, limit_channels=40, hours=6):
	"""[(keystr, name, begin, duration, title)] for sports channels of the main bouquet."""
	try:
		from enigma import eEPGCache
		cache = eEPGCache.getInstance()
	except Exception:
		return []
	from .core.lamedb import key_str
	b = eng.main_bouquet()
	if not b:
		return []
	rows = []
	n = 0
	for e in b.entries:
		if e.kind != "service" or not e.key:
			continue
		svc = eng.db.get(e.key)
		if not svc:
			continue
		if eng.classifier.classify(svc.name, svc.provider, svc.stype, e.key).category != "sports":
			continue
		n += 1
		if n > limit_channels:
			break
		try:
			res = cache.lookupEvent(["IBDT", (e.ref, 0, -1, hours * 60)]) or []
		except Exception:
			res = []
		for r in res:
			try:
				_eid, begin, dur, title = r[0], int(r[1]), int(r[2]), r[3]
			except (IndexError, TypeError, ValueError):
				continue
			if title:
				rows.append((key_str(e.key), svc.name, begin, dur, title))
	return rows


def fetch_community(cb=None):
	url = CFG.community_url.value.strip()
	if not url:
		if cb:
			cb(False, "no url")
		return
	from twisted.internet import threads
	from .core.community import fetch
	eng = engine()

	def ok(cdb):
		eng.set_community(cdb)
		eng.store["last"]["community"] = time.time()
		if cb:
			cb(True, cdb.size)

	def bad(f):
		if cb:
			cb(False, str(f.value))
	threads.deferToThread(fetch, url, eng.community_path).addCallbacks(ok, bad)


def pull_from_peer(cb):
	"""Download the order from another THAMER 7 receiver on the LAN."""
	peer = CFG.peer.value.strip()
	pin = CFG.peer_pin.value.strip()
	if not peer:
		cb(False, "no address")
		return
	if ":" not in peer:
		peer = "%s:%d" % (peer, CFG.port.value)
	url = "http://%s/api/bundle?pin=%s" % (peer, pin)
	from twisted.internet import threads
	try:
		from urllib.request import urlopen
	except ImportError:
		from urllib2 import urlopen

	def get():
		return urlopen(url, timeout=15).read()

	def ok(data):
		try:
			written = engine().apply_bundle(data)
			cb(True, len(written))
		except Exception as e:
			cb(False, str(e))
	threads.deferToThread(get).addCallbacks(ok, lambda f: cb(False, str(f.value)))
