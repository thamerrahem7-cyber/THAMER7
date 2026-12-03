# -*- coding: utf-8 -*-
"""Render a THAMER 7 screen (stub Enigma2) to PNG for visual review."""
import time
from xml.dom import minidom
from PIL import Image, ImageDraw, ImageFont

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
_fc = {}
_ic = {}


def font(sz, alias="Regular"):
	from THAMER7.ui import theme
	path = theme._fonts.get(alias, FONT)
	k = (sz, path)
	if k not in _fc:
		_fc[k] = ImageFont.truetype(path, sz, layout_engine=ImageFont.Layout.RAQM)
	return _fc[k]


def list_font(i):
	from THAMER7.ui import theme
	return theme.font_name(("bold", "regular", "bold", "display")[i])


def png(path):
	if path not in _ic:
		_ic[path] = Image.open(path).convert("RGBA")
	return _ic[path]


def col(v, default=None):
	if v is None:
		return default
	if isinstance(v, int):
		return "#%06X" % (v & 0xFFFFFF)
	v = v.strip()
	return "#" + v[-6:] if v.startswith("#") else default


FS = [31, 23, 26, 28]


def text(d, box, txt, size, fg, halign="left", valign="center", alias="Regular"):
	if not txt:
		return
	x, y, w, h = box
	f = font(max(8, int(size * 0.9)), alias)
	lines = txt.split("\n")
	lh = int(size * 1.25)
	ty = y + (h - lh * len(lines)) // 2 if valign == "center" else y
	for ln in lines:
		tw = d.textlength(ln, font=f)
		while tw > w and len(ln) > 3:
			ln = ln[:-2]
			tw = d.textlength(ln + u"…", font=f)
			if tw <= w:
				ln += u"…"
		tx = x + (w - tw) if halign == "right" else (x + (w - tw) / 2 if halign == "center" else x)
		d.text((tx, ty), ln, font=f, fill=fg)
		ty += lh


def paste(img, path, x, y):
	im = png(path)
	img.alpha_composite(im, (int(x), int(y)))


def render(scr, path):
	img = Image.new("RGBA", (1920, 1080), (0, 0, 0, 255))
	d = ImageDraw.Draw(img)
	dom = minidom.parseString(scr.skin.encode("utf-8"))
	els = [e for e in dom.documentElement.childNodes if e.nodeType == 1]
	els = sorted(enumerate(els), key=lambda p: (int(p[1].getAttribute("zPosition") or 0), p[0]))
	for _i, e in els:
		a = e.getAttribute
		x, y = [int(v) for v in a("position").split(",")]
		w, h = [int(v) for v in a("size").split(",")]
		name = a("name")
		obj = scr.get(name) if e.tagName == "widget" and name else None
		if obj is not None and getattr(obj, "visible", True) is False:
			continue
		inst = getattr(obj, "instance", None)
		if inst is not None:
			x, y = inst.pos.x(), inst.pos.y()
		bg = col(inst.bg.v if inst is not None and inst.bg else None) or col(a("backgroundColor"))
		fg = col(inst.fg.v if inst is not None and inst.fg else None) or col(a("foregroundColor"), "#FFFFFF")
		fsz = int(a("font").split(";")[1]) if a("font") else 28
		fal = a("font").split(";")[0] if a("font") else "Regular"
		hal, val = a("halign") or "left", a("valign") or "top"
		if a("source") == "global.CurrentTime":
			fmt = e.getElementsByTagName("convert")[0].firstChild.data.split(":", 1)[1]
			text(d, (x, y, w, h), time.strftime(fmt, time.localtime(time.mktime((2026, 12, 3, 21, 45, 0, 0, 0, -1)))), fsz, fg, hal, val, fal)
			continue
		pm = (getattr(inst, "pix", None) if inst is not None else None) or a("pixmap")
		if e.tagName == "ePixmap" or (obj is not None and obj.__class__.__name__ == "Pixmap"):
			if pm:
				paste(img, pm, x, y)
			continue
		if bg and a("transparent") != "1" and name not in ("list", "config"):
			d.rectangle([x, y, x + w - 1, y + h - 1], fill=bg)
		if e.tagName == "eLabel":
			text(d, (x, y, w, h), a("text"), fsz, fg, hal, val, fal)
		elif obj is not None and obj.__class__.__name__ == "Label":
			text(d, (x, y, w, h), obj.getText(), fsz, fg, hal, val, fal)
		elif obj is not None and obj.__class__.__name__ == "ProgressBar":
			v = getattr(obj, "value", 0) or 0
			if a("pixmap"):
				im = png(a("pixmap"))
				cw = int(im.width * v / 100.0)
				if cw > 0:
					img.alpha_composite(im.crop((0, 0, cw, im.height)), (x, y))
		elif name == "list":
			rh = 100
			selp = a("selectionPixmap")
			for ri, r in enumerate(obj.list):
				ry = y + ri * rh
				if ry + rh > y + h:
					break
				sel = ri == obj.getSelectionIndex()
				if sel and selp:
					paste(img, selp, x, ry)
				for it in r[1:]:
					px, py = it["pos"]
					sw, sh = it["size"]
					if "png" in it:
						im = png(it["png"])
						if im.size != (sw, sh):          # picons are scaled to fit, keeping their shape
							k = min(sw / float(im.width), sh / float(im.height))
							im2 = im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)
							img.alpha_composite(im2, (int(x + px + (sw - im2.width) / 2), int(ry + py + (sh - im2.height) / 2)))
						else:
							paste(img, it["png"], x + px, ry + py)
						continue
					b = it["bg_sel"] if sel else it["bg"]
					if b is not None:
						d.rectangle([x + px, ry + py, x + px + sw - 1, ry + py + sh - 1], fill=col(b))
					if it["text"]:
						fl = it["flags"]
						ha = "right" if fl & 2 else ("center" if fl & 4 else "left")
						c = it["color_sel"] if sel else it["color"]
						text(d, (x + px, ry + py, sw, sh), it["text"], FS[it["font"]], col(c, "#FFFFFF"), ha, "center", list_font(it["font"]))
		elif name == "config":
			ih = int(a("itemHeight") or 58)
			if a("transparent") != "1" and bg:
				d.rectangle([x, y, x + w - 1, y + h - 1], fill=bg)
			for ri, ent in enumerate(obj.list):
				ry = y + ri * ih
				if ry + ih > y + h:
					break
				if ri == 0:
					if a("selectionPixmap"):
						paste(img, a("selectionPixmap"), x, ry)
					else:
						d.rectangle([x, ry, x + w, ry + ih - 1], fill=col(a("backgroundColorSelected")))
				lab, cfg = ent[0], ent[1]
				v = cfg.value
				for c in getattr(cfg, "choices", None) or []:
					if isinstance(c, tuple) and c[0] == v:
						v = c[1]
				if v is True:
					v = u"نعم" if scr.rtl else "yes"
				if v is False:
					v = u"لا" if scr.rtl else "no"
				if scr.rtl:
					text(d, (x + 700, ry, w - 730, ih), lab, 29, "#F2F4FF", "right", "center", fal)
					text(d, (x + 30, ry, 660, ih), u"%s" % v, 29, "#2EF2CF", "left", "center", fal)
				else:
					text(d, (x + 30, ry, 1000, ih), lab, 29, "#F2F4FF", "left", "center")
					text(d, (x + 1040, ry, w - 1070, ih), u"%s" % v, 29, "#2EF2CF", "right", "center")
	img.convert("RGB").save(path)
	return path
