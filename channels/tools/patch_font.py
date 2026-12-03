# -*- coding: utf-8 -*-
"""Make a modern Arabic font work in Enigma2.

Enigma2 shapes Arabic with FriBidi, which turns letters into the Unicode
"presentation forms" (U+FB50-FDFF, U+FE70-FEFF) instead of using OpenType.
Many modern fonts only reach those shapes through OpenType features, so text
would show unjoined or as boxes. This script reads the font's own GSUB tables
(isol/init/medi/fina + lam-alef ligatures) and adds cmap entries for every
presentation form it can resolve.

usage: python3 patch_font.py IN.ttf OUT.ttf
"""
import sys
import unicodedata

from fontTools.ttLib import TTFont

FORM_FEATURE = {"<isolated>": "isol", "<initial>": "init", "<medial>": "medi", "<final>": "fina"}


def _single_maps(font, feature_tags):
	"""feature tag -> {glyph: glyph} from GSUB single substitutions (incl. extension lookups)."""
	out = dict((t, {}) for t in feature_tags)
	lig = {}
	if "GSUB" not in font:
		return out, lig
	gsub = font["GSUB"].table
	lookups = gsub.LookupList.Lookup
	feat_lookups = {}
	for fr in gsub.FeatureList.FeatureRecord:
		feat_lookups.setdefault(fr.FeatureTag, set()).update(fr.Feature.LookupListIndex)

	def subtables(lk):
		for st in lk.SubTable:
			if lk.LookupType == 7:
				yield st.ExtSubTable.LookupType, st.ExtSubTable
			else:
				yield lk.LookupType, st
	for tag in feature_tags:
		for li in sorted(feat_lookups.get(tag, ())):
			for ltype, st in subtables(lookups[li]):
				if ltype == 1:
					for a, b in st.mapping.items():
						out[tag].setdefault(a, b)
	for tag in ("rlig", "liga", "calt"):
		for li in sorted(feat_lookups.get(tag, ())):
			for ltype, st in subtables(lookups[li]):
				if ltype == 4:
					for first, ligs in st.ligatures.items():
						for l in ligs:
							lig.setdefault((first,) + tuple(l.Component), l.LigGlyph)
	return out, lig


def patch(src, dst):
	font = TTFont(src)
	cmap = font.getBestCmap()
	maps, ligs = _single_maps(font, ("isol", "init", "medi", "fina"))
	added = 0
	missing = []
	new = {}
	for cp in list(range(0xFB50, 0xFE00)) + list(range(0xFE70, 0xFF00)):
		if cp in cmap:
			continue
		try:
			dec = unicodedata.decomposition(chr(cp)).split()
		except ValueError:
			continue
		if len(dec) < 2 or dec[0] not in FORM_FEATURE:
			continue
		form = dec[0]
		bases = [int(x, 16) for x in dec[1:]]
		if any(b not in cmap for b in bases):
			continue
		glyph = None
		if len(bases) == 1:
			g = cmap[bases[0]]
			glyph = g if form == "<isolated>" else maps[FORM_FEATURE[form]].get(g)
		elif len(bases) == 2 and bases[0] == 0x0644:  # lam-alef ligatures
			lam = cmap[0x0644]
			lam_form = maps["init"].get(lam, lam) if form == "<isolated>" else maps["medi"].get(lam, lam)
			alef = maps["fina"].get(cmap[bases[1]], cmap[bases[1]])
			for key in ((lam_form, alef), (lam, cmap[bases[1]]), (lam_form, cmap[bases[1]]), (lam, alef)):
				if key in ligs:
					glyph = ligs[key]
					break
		if glyph:
			new[cp] = glyph
			added += 1
		else:
			missing.append(cp)
	for t in font["cmap"].tables:
		if t.isUnicode():
			for cp, g in new.items():
				if t.format == 4 and cp > 0xFFFF:
					continue
				t.cmap[cp] = g
	font.save(dst)
	return added, missing


def check(path):
	"""How many presentation forms needed for Arabic text the font can show."""
	cmap = TTFont(path).getBestCmap()
	need = [cp for cp in list(range(0xFE80, 0xFEFD)) if unicodedata.name(chr(cp), "")]
	have = sum(1 for cp in need if cp in cmap)
	return have, len(need)


if __name__ == "__main__":
	a, miss = patch(sys.argv[1], sys.argv[2])
	h, n = check(sys.argv[2])
	print("added %d presentation forms; core coverage %d/%d" % (a, h, n))
