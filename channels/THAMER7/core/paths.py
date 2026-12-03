# -*- coding: utf-8 -*-
"""File locations. THAMER7_ROOT lets tests run against a fake filesystem."""
import os

ROOT = os.environ.get("THAMER7_ROOT", "")


def p(path):
	return (ROOT.rstrip("/") + path) if ROOT else path


def etc_dir():
	return p("/etc/enigma2")


def data_dir():
	d = p("/etc/enigma2/thamer7cm")
	if not os.path.isdir(d):
		try:
			os.makedirs(d)
		except OSError:
			pass
	return d


def epgimport_dir():
	return p("/etc/epgimport")


def picon_dirs():
	cands = ["/usr/share/enigma2/picon", "/picon", "/media/hdd/picon", "/media/usb/picon",
		"/media/mmc/picon", "/media/sdcard/picon", "/data/picon"]
	media = p("/media")
	if os.path.isdir(media):
		for m in sorted(os.listdir(media)):
			cands.append("/media/%s/picon" % m)
	out = []
	for c in cands:
		full = c if c.startswith(ROOT or "\0") else p(c)
		if os.path.isdir(full) and full not in out:
			out.append(full)
	return out
