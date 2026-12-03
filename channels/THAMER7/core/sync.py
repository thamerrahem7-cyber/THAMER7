# -*- coding: utf-8 -*-
"""Share the channel order between receivers in the same home, and export/import sort recipes."""
import io
import json
import os
import re
import zipfile

ALLOWED = re.compile(r"^(bouquets\.(tv|radio)|userbouquet\.[A-Za-z0-9_.\-]+\.(tv|radio)|thamer7_locks\.json)$")


def make_bundle(etc, store=None):
	buf = io.BytesIO()
	with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
		for fn in sorted(os.listdir(etc)):
			if ALLOWED.match(fn) and os.path.isfile(os.path.join(etc, fn)):
				z.write(os.path.join(etc, fn), fn)
		if store is not None:
			z.writestr("thamer7_locks.json", json.dumps(store["locks"], ensure_ascii=False))
	return buf.getvalue()


def apply_bundle(data, etc, store=None):
	"""Writes allowed files only. Returns list of written names."""
	written = []
	with zipfile.ZipFile(io.BytesIO(data)) as z:
		names = z.namelist()
		if "bouquets.tv" not in names:
			raise ValueError("bundle has no bouquets.tv")
		for n in names:
			base = os.path.basename(n)
			if n != base or not ALLOWED.match(base):
				continue
			content = z.read(n)
			if base == "thamer7_locks.json":
				if store is not None:
					store["locks"] = json.loads(content.decode("utf-8"))
				continue
			tmp = os.path.join(etc, base + ".t7tmp")
			with open(tmp, "wb") as f:
				f.write(content)
			os.rename(tmp, os.path.join(etc, base))
			written.append(base)
	return written


def export_recipe(recipe, name):
	return json.dumps({"thamer7_recipe": 1, "name": name, "recipe": recipe}, ensure_ascii=False, indent=1)


def import_recipe(text):
	d = json.loads(text)
	if not isinstance(d, dict) or d.get("thamer7_recipe") != 1 or not isinstance(d.get("recipe"), dict):
		raise ValueError("not a THAMER 7 recipe")
	r = d["recipe"]
	allowed = {"levels", "sections", "markers", "inner", "hide", "country_order", "category_order",
		"sat_order", "lang_order", "preset"}
	return d.get("name", "recipe"), dict((k, v) for k, v in r.items() if k in allowed)
