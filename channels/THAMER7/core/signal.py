# -*- coding: utf-8 -*-
"""Signal quality history per transponder: dish drift, LNB ageing and rain detection."""
import time

DRIFT_SLOPE = -0.04     # dB per day
DRIFT_DROP = 1.5        # dB lost over the window
RAIN_DROP = 3.0         # dB below baseline counts as a dip


def _day(ts):
	return time.strftime("%Y%m%d", time.localtime(ts))


def record(store, tp_key, pos, snr_db, ts=None, label=""):
	"""Add one SNR sample (dB)."""
	if snr_db is None or snr_db <= 0 or snr_db > 40:
		return
	ts = ts or time.time()
	sig = store["signal"]
	tp = sig.setdefault(tp_key, {"pos": pos, "days": {}, "recent": [], "label": label})
	if label:
		tp["label"] = label
	recent = tp.setdefault("recent", [])
	if recent and ts - recent[-1][0] < 300:
		return
	d = tp["days"].setdefault(_day(ts), [0.0, 0, 99.0])
	d[0] += snr_db
	d[1] += 1
	d[2] = min(d[2], snr_db)
	recent.append([int(ts), round(snr_db, 2)])
	store.touch()


def daily_series(tp, days=30, now=None):
	now = now or time.time()
	out = []
	for i in range(days - 1, -1, -1):
		d = tp.get("days", {}).get(_day(now - i * 86400))
		out.append(round(d[0] / d[1], 2) if d and d[1] else None)
	return out


def _slope(values):
	pts = [(i, v) for i, v in enumerate(values) if v is not None]
	if len(pts) < 5:
		return 0.0, 0.0
	n = float(len(pts))
	mx = sum(p[0] for p in pts) / n
	my = sum(p[1] for p in pts) / n
	num = sum((x - mx) * (y - my) for x, y in pts)
	den = sum((x - mx) ** 2 for x, _y in pts) or 1.0
	slope = num / den
	return slope, slope * (pts[-1][0] - pts[0][0])


def rain_events(tp, now=None, window_days=30):
	"""Short dips that recovered within a few hours (weather), counted over the window."""
	now = now or time.time()
	recent = [r for r in tp.get("recent", []) if now - r[0] < window_days * 86400]
	if len(recent) < 6:
		return 0
	vals = sorted(r[1] for r in recent)
	baseline = vals[len(vals) // 2]
	events, in_dip, dip_start = 0, False, 0
	for ts, v in recent:
		if v < baseline - RAIN_DROP and not in_dip:
			in_dip, dip_start = True, ts
		elif in_dip and v >= baseline - 1.0:
			if ts - dip_start < 6 * 3600:
				events += 1
			in_dip = False
	return events


def analyze(store, now=None):
	"""Returns per-satellite verdicts and per-transponder details."""
	now = now or time.time()
	by_sat = {}
	details = []
	for tpk, tp in store["signal"].items():
		series = daily_series(tp, 30, now)
		slope, change = _slope(series)
		vals = [v for v in series if v is not None]
		avg = round(sum(vals) / len(vals), 2) if vals else None
		rain = rain_events(tp, now)
		status = "ok"
		if slope <= DRIFT_SLOPE and change <= -DRIFT_DROP:
			status = "drift"
		elif rain >= 2:
			status = "weather"
		det = {"tp": tpk, "label": tp.get("label", ""), "pos": tp.get("pos"), "avg": avg, "slope": round(slope, 3),
			"change": round(change, 2), "rain": rain, "status": status, "series": series[-14:]}
		details.append(det)
		by_sat.setdefault(tp.get("pos"), []).append(det)
	verdicts = []
	for pos, dets in by_sat.items():
		drifting = [d for d in dets if d["status"] == "drift"]
		measured = [d for d in dets if d["avg"] is not None]
		if not measured:
			continue
		if len(drifting) >= max(2, len(measured) // 2):
			verdicts.append({"pos": pos, "status": "dish", "count": len(drifting)})
		elif drifting:
			verdicts.append({"pos": pos, "status": "partial", "count": len(drifting)})
		elif any(d["status"] == "weather" for d in dets):
			verdicts.append({"pos": pos, "status": "weather", "count": 0})
		else:
			verdicts.append({"pos": pos, "status": "ok", "count": 0})
	# all satellites drifting together points at the LNB/cable rather than dish aim
	if len(verdicts) >= 2 and all(v["status"] == "dish" for v in verdicts):
		for v in verdicts:
			v["status"] = "lnb"
	details.sort(key=lambda d: (d["status"] == "ok", d["avg"] or 99))
	return verdicts, details
