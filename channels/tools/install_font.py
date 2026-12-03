# -*- coding: utf-8 -*-
"""Pick fonts from Google Fonts zips, patch them for Enigma2 and put them in THAMER7/fonts.

usage: python3 install_font.py BODY.zip [DISPLAY.zip]
  BODY.zip    - e.g. Tajawal.zip  (uses Medium/Regular for text, Bold for titles)
  DISPLAY.zip - optional, e.g. Lalezar.zip (big titles and numbers); otherwise ExtraBold/Black of BODY
"""
import io
import os
import re
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import patch_font  # noqa: E402

OUT = os.path.join(os.path.dirname(HERE), "THAMER7", "fonts")


def _static_ttfs(zpath):
	z = zipfile.ZipFile(zpath)
	files = {}
	lic = None
	for n in z.namelist():
		base = os.path.basename(n)
		if base.lower().endswith(".ttf") and "italic" not in base.lower():
			files[base] = z.read(n)
		elif base.upper() in ("OFL.TXT", "LICENSE.TXT"):
			lic = z.read(n)
	return files, lic


def _pick(files, prefs):
	for p in prefs:
		for name in sorted(files):
			if re.search(r"-%s\.ttf$" % p, name, re.I):
				return name
	return None


def main(body_zip, display_zip=None):
	os.makedirs(OUT, exist_ok=True)
	files, lic = _static_ttfs(body_zip)
	if not files:
		raise SystemExit("no .ttf in %s" % body_zip)
	single = sorted(files)[0]
	reg = _pick(files, ("Medium", "Regular")) or single
	bold = _pick(files, ("Bold", "SemiBold", "ExtraBold")) or reg
	disp_src, disp = files, _pick(files, ("ExtraBold", "Black", "Bold")) or bold
	if display_zip:
		dfiles, dlic = _static_ttfs(display_zip)
		if dfiles:
			disp_src, disp = dfiles, _pick(dfiles, ("Regular", "Bold")) or sorted(dfiles)[0]
			if dlic:
				with open(os.path.join(OUT, "OFL-display.txt"), "wb") as f:
					f.write(dlic)
	for src_files, name, out in ((files, reg, "t7_regular.ttf"), (files, bold, "t7_bold.ttf"),
			(disp_src, disp, "t7_display.ttf")):
		tmp = os.path.join(OUT, out + ".src")
		with open(tmp, "wb") as f:
			f.write(src_files[name])
		added, _missing = patch_font.patch(tmp, os.path.join(OUT, out))
		os.remove(tmp)
		have, need = patch_font.check(os.path.join(OUT, out))
		print("%-16s <- %-28s +%d forms, coverage %d/%d" % (out, name, added, have, need))
	if lic:
		with open(os.path.join(OUT, "OFL.txt"), "wb") as f:
			f.write(lic)


if __name__ == "__main__":
	main(*sys.argv[1:3])
