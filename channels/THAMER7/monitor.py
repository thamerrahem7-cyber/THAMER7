# -*- coding: utf-8 -*-
"""Background work: zap tracking, signal sampling, periodic checks, standby probing."""
import time

from enigma import eTimer, iPlayableService

from . import e2
from .core.i18n import _
from .core.lamedb import parse_ref, key_str, sat_name
from .ui.anim import _connect


def _timer(fn):
	t = eTimer()
	_connect(t, fn)
	return t


class Monitor(object):
	def __init__(self, session):
		self.session = session
		self.cur_ref = None
		self.cur_start = None
		self.cur_name = u""
		self.last_job = time.time() - 50 * 60  # first background check ~10 min after boot
		self.last_now = 0
		self.last_daily = 0
		self.probe_queue = []
		self.sample_timer = _timer(self.sample)
		self.tick_timer = _timer(self.tick)
		self.probe_timer = _timer(self.probe_step)
		self.tick_timer.start(60 * 1000, False)
		try:
			session.nav.event.append(self.on_event)
		except Exception as e:
			print("[THAMER7] cannot hook nav events: %s" % e)

	def stop(self):
		self.tick_timer.stop()
		self.sample_timer.stop()
		self.probe_timer.stop()
		try:
			self.session.nav.event.remove(self.on_event)
		except Exception:
			pass

	# ------------------------------------------------------------ zapping
	def _current_ref(self):
		try:
			ref = self.session.nav.getCurrentlyPlayingServiceReference()
			return ref.toString() if ref else None
		except Exception:
			return None

	def _in_standby(self):
		try:
			from Screens.Standby import inStandby
			return inStandby is not None
		except Exception:
			return False

	def on_event(self, ev):
		try:
			if ev == iPlayableService.evStart:
				self.close_watch()
				ref = self._current_ref()
				if ref and parse_ref(ref):
					self.cur_ref = ref
					self.cur_start = time.time()
					eng = e2.engine()
					svc = eng.db.get(parse_ref(ref)) if eng.db else None
					self.cur_name = svc.name if svc else u""
			elif ev == iPlayableService.evTunedIn:
				self.sample_timer.start(7000, True)
			elif ev == iPlayableService.evTuneFailed:
				ref = self._current_ref()
				if ref:
					e2.engine().zap_fail(ref)
			elif ev == iPlayableService.evEnd:
				self.close_watch()
		except Exception as e:
			print("[THAMER7] event error: %s" % e)

	def close_watch(self):
		if self.cur_ref and self.cur_start and not self._in_standby() and not self.probe_queue:
			k = parse_ref(self.cur_ref)
			if k:
				e2.engine().add_watch(key_str(k), self.cur_name, time.time() - self.cur_start)
		self.cur_ref, self.cur_start = None, None

	def sample(self):
		"""After tuning: confirm the channel works, learn its audio language and log SNR."""
		ref = self._current_ref()
		k = parse_ref(ref) if ref else None
		if not k:
			return
		eng = e2.engine()
		service = self.session.nav.getCurrentService()
		lang = None
		snr = None
		locked = True
		try:
			at = service and service.audioTracks()
			if at and at.getNumberOfTracks() > 0:
				lang = at.getTrackInfo(0).getLanguage()
		except Exception:
			pass
		try:
			fe = service and service.frontendInfo()
			st = fe and fe.getFrontendStatus()
			if st:
				locked = bool(st.get("tuner_locked", 1))
				q = st.get("tuner_signal_quality_db")
				if q is not None and q > 0:
					snr = q / 100.0 if q > 100 else float(q)
		except Exception:
			pass
		if not locked:
			eng.zap_fail(ref)
			return
		eng.zap_ok(ref, lang)
		svc = eng.db.get(k) if eng.db else None
		if svc and snr:
			tp = eng.db.tp_of(svc)
			eng.record_signal(key_str(svc.tp_key), svc.pos, snr, tp.label() if tp else u"")

	# ------------------------------------------------------------ periodic
	def tick(self):
		now = time.time()
		eng = e2.engine()
		# keep long viewing sessions counted
		if self.cur_ref and self.cur_start and now - self.cur_start > 600 and not self._in_standby():
			k = parse_ref(self.cur_ref)
			if k:
				eng.add_watch(key_str(k), self.cur_name, now - self.cur_start)
				self.cur_start = now
		if self.cur_ref and not self._in_standby() and now - eng.store["last"].get("sample", 0) > 600:
			eng.store["last"]["sample"] = now
			self.sample()
		every = int(e2.CFG.check_every.value) * 60
		if now - self.last_job >= every:
			self.last_job = now
			try:
				self.background_job()
			except Exception as e:
				print("[THAMER7] background job failed: %s" % e)
		if e2.CFG.now_bouquet.value and now - self.last_now > 3600:
			self.last_now = now
			try:
				rows = e2.epg_rows(eng) if e2.CFG.events.value else []
				eng.build_now_bouquet(eng.events_from_rows(rows) if rows else [])
			except Exception as e:
				print("[THAMER7] now bouquet failed: %s" % e)
		try:
			self.kids_tick(now)
		except Exception as e:
			print("[THAMER7] kids: %s" % e)
		if self._in_standby() and e2.CFG.standby_probe.value and not self.probe_queue:
			if now - eng.store["last"].get("probe", 0) > 6 * 3600:
				self.start_probe()
		eng.store.save()

	def kids_tick(self, now):
		"""Kids mode: count today's viewing minutes and go to standby when the daily time is used up."""
		from .core import extras
		eng = e2.engine()
		k = extras.kids_cfg(eng.store)
		if not k["on"] or not k["limit"] or not self.cur_ref or self._in_standby():
			return
		used = extras.kids_add_time(eng.store, 60)
		day = time.strftime("%Y%m%d")
		if used >= k["limit"] * 60 and k.get("stopped") != day:
			k["stopped"] = day
			eng.store.save(force=True)
			eng.hooks.notify(_("kd_time_up"))
			try:
				from Screens.Standby import Standby
				self.session.open(Standby)
			except Exception as e:
				print("[THAMER7] standby: %s" % e)

	def services_job(self):
		"""Daily backup to USB/HDD, image-update check and the weekly report notice."""
		from .core import extras, vault
		eng = e2.engine()
		last = eng.store["last"]
		if e2.CFG.auto_backup.value and eng.vault_due() and vault.media_dirs():
			try:
				eng.vault_backup(u"auto")
			except Exception as e:
				print("[THAMER7] auto backup: %s" % e)
		if e2.CFG.auto_update.value and time.time() - (last.get("update") or {}).get("t", 0) > 20 * 3600:
			def got(info, err):
				if info and info.get("available") and last.get("update_noted") != info["version"]:
					last["update_noted"] = info["version"]
					eng.hooks.notify(_("up_notice", info["version"]))
			try:
				e2.check_update(got)
			except Exception as e:
				print("[THAMER7] update check: %s" % e)
		iid = extras.image_id()
		if iid and last.get("image_id") != iid:
			if last.get("image_id"):
				eng.hooks.notify(_("ck_updated", extras.image_name()))
			last["image_id"] = iid
		if time.time() - last.get("report_note", 0) > 7 * 86400 and eng.store.data.get("daily"):
			if last.get("report_note"):
				r = eng.weekly_report()
				eng.hooks.notify(_("wr_ready", r["hours"], r["fixed"], r["new"]))
			last["report_note"] = time.time()

	def background_job(self):
		eng = e2.engine()
		eng.reload_data()
		fixed = eng.auto_repair()
		if fixed:
			eng.hooks.notify(_("n_autofixed", fixed["fixed"]))
		h = eng.health()
		last = eng.store["last"]
		if h["broken"] and time.time() - last.get("warn_broken", 0) > 86400:
			last["warn_broken"] = time.time()
			eng.hooks.notify(_("n_broken", h["broken"]))
		if e2.CFG.notify_new.value:
			for ch in eng.new_channels()[:3]:
				from .core.classifier import country_label
				from .core.i18n import lang
				eng.hooks.notify(_("n_new", ch["name"], country_label(ch["country"], lang())))
		else:
			eng.new_channels()
		if time.time() - self.last_daily > 20 * 3600:
			self.last_daily = time.time()
			verdicts, _d = eng.signal_report()
			for v in verdicts:
				if v["status"] in ("dish", "lnb") and time.time() - last.get("warn_dish", 0) > 3 * 86400:
					last["warn_dish"] = time.time()
					eng.hooks.notify(_("n_dish", sat_name(v["pos"]) + u": " + _("sig_" + v["status"])))
			eng.season_tick()
			try:
				self.services_job()
			except Exception as e:
				print("[THAMER7] services job: %s" % e)
			if e2.CFG.community_url.value and time.time() - last.get("community", 0) > 86400:
				e2.fetch_community()
		eng.store.save(force=True)

	# ------------------------------------------------------------ standby probe
	def start_probe(self):
		"""Tune favourites that weren't verified for a week, only when nothing is recording."""
		try:
			nav = self.session.nav
			if nav.getRecordings():
				return
			nxt = nav.RecordTimer.getNextRecordingTime()
			if nxt and nxt > 0 and nxt - time.time() < 1800:
				return
		except Exception:
			return
		eng = e2.engine()
		b = eng.main_bouquet()
		if not b:
			return
		week = time.time() - 7 * 86400
		q = []
		for e in b.entries:
			if e.kind == "service" and e.key and e.key in eng.db.services:
				if eng.store["verified"].get(key_str(e.key), 0) < week:
					q.append(e.ref)
			if len(q) >= 15:
				break
		eng.store["last"]["probe"] = time.time()
		if q:
			self.probe_queue = q
			self.probe_step()

	def probe_step(self):
		if not self.probe_queue or not self._in_standby():
			self.probe_queue = []
			try:
				if self._in_standby():
					self.session.nav.stopService()
			except Exception:
				pass
			return
		ref = self.probe_queue.pop(0)
		try:
			from enigma import eServiceReference
			self.session.nav.playService(eServiceReference(ref))
		except Exception:
			pass
		self.probe_timer.start(9000, True)
