# -*- coding: utf-8 -*-
"""Colours, scaling and small skin helpers. Designed at 1920x1080 and scaled for HD/UHD."""
import os
import re

try:
	from enigma import getDesktop
	_W = getDesktop(0).size().width()
except Exception:
	_W = 1920

F = max(0.5, min(2.0, _W / 1920.0))

IMG_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "images",
	"hd" if F < 0.8 else "fhd")
_exists = {}

# ---------------------------------------------------------------- fonts
FONT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fonts")
FONT_FILES = (("T7", "t7_regular.ttf"), ("T7Bold", "t7_bold.ttf"), ("T7Display", "t7_display.ttf"))
_fonts = {}


def register_fonts():
	"""Register the bundled fonts with Enigma2 once. Missing files fall back to the skin's Regular font."""
	try:
		from enigma import addFont
	except ImportError:
		addFont = None
	for alias, fn in FONT_FILES:
		if alias in _fonts:
			continue
		path = os.path.join(FONT_DIR, fn)
		if not os.path.exists(path):
			continue
		try:
			if addFont is not None:
				addFont(path, alias, 100, False)
			_fonts[alias] = path
		except Exception as e:
			print("[THAMER7] font %s failed: %s" % (fn, e))
	return dict(_fonts)


def font_name(kind="regular"):
	if kind == "display":
		order = ("T7Display", "T7Bold", "T7")
	elif kind == "bold":
		order = ("T7Bold", "T7")
	else:
		order = ("T7",)
	for alias in order:
		if alias in _fonts:
			return alias
	return "Regular"


def img(name):
	return os.path.join(IMG_DIR, name + ".png")


def has_img(name):
	if name not in _exists:
		_exists[name] = os.path.exists(img(name))
	return _exists[name]


_pix = {}


def pix(name):
	"""Cached LoadPixmap for list rows and widgets."""
	if name not in _pix:
		from Tools.LoadPixmap import LoadPixmap
		_pix[name] = LoadPixmap(img(name), cached=True)
	return _pix[name]


_pixf = {}


def pix_file(path):
	"""Cached pixmap for a file outside the plugin (channel picons)."""
	if path not in _pixf:
		if len(_pixf) > 400:
			_pixf.clear()
		from Tools.LoadPixmap import LoadPixmap
		_pixf[path] = LoadPixmap(path, cached=False)
	return _pixf[path]


def color_name(v, default="violet"):
	if isinstance(v, str):
		return v
	for k in ("violet", "teal", "gold", "red", "green", "blue", "pink", "orange", "grey"):
		if C[k] == v:
			return k
	if v in (C["muted"], C["line"], C["dim"]):
		return "grey"
	return default

# ARGB, 00 = opaque
C = {
	"bg": 0x070A14, "bg2": 0x0D1224, "panel": 0x121A30, "card": 0x162039, "card_sel": 0x22305A,
	"line": 0x26304F, "text": 0xF2F4FF, "muted": 0x8A93B8, "dim": 0x5A6388,
	"violet": 0x7C5CFF, "teal": 0x00D4B4, "gold": 0xFFC857, "red": 0xFF5C7A, "green": 0x34D399,
	"blue": 0x4C8DFF, "pink": 0xFF6FD8, "orange": 0xFF9F43, "grey": 0x9AA3C7,
	"k_red": 0xE5484D, "k_green": 0x30A46C, "k_yellow": 0xF5B700, "k_blue": 0x3E63DD,
}


def hexc(name_or_int, alpha=0):
	v = C[name_or_int] if isinstance(name_or_int, str) else name_or_int
	return "#%02X%06X" % (alpha, v)


def s(v):
	return int(round(v * F))


_RX_PAIR = re.compile(r'(position|size)="(\d+),(\d+)"')
_RX_FONT = re.compile(r'font="([A-Za-z]+);(\d+)"')
_RX_NUM = re.compile(r'(borderWidth|itemHeight|scrollbarWidth|cornerRadius)="(\d+)"')
_RX_COLOR = re.compile(r'\{(\w+)(?:@(\d+))?\}')
_RX_IMG = re.compile(r'\{img:([\w.]+)\}')


def build(xml):
	"""Scale coordinates and replace {colour} / {colour@alpha} / {img:name} placeholders."""
	xml = _RX_IMG.sub(lambda m: img(m.group(1)), xml)
	xml = _RX_COLOR.sub(lambda m: hexc(m.group(1), int(m.group(2) or 0)) if m.group(1) in C else m.group(0), xml)
	xml = _RX_PAIR.sub(lambda m: '%s="%d,%d"' % (m.group(1), s(int(m.group(2))), s(int(m.group(3)))), xml)
	kinds = {"Regular": "regular", "Bold": "bold", "Display": "display"}
	xml = _RX_FONT.sub(lambda m: 'font="%s;%d"' % (font_name(kinds.get(m.group(1), "regular")),
		max(12, s(int(m.group(2))))), xml)
	xml = _RX_NUM.sub(lambda m: '%s="%d"' % (m.group(1), max(1, s(int(m.group(2))))), xml)
	return xml


def lerp_color(a, b, t):
	ca, cb = C.get(a, a) if isinstance(a, str) else a, C.get(b, b) if isinstance(b, str) else b
	out = 0
	for shift in (16, 8, 0):
		x = (ca >> shift) & 0xFF
		y = (cb >> shift) & 0xFF
		out |= int(x + (y - x) * t) << shift
	return out


def gradient_bar(name, x, y, w, h, c1="violet", c2="teal", segments=24):
	"""A horizontal gradient made of thin labels (works on every image)."""
	out = []
	seg = w // segments
	for i in range(segments):
		col = lerp_color(c1, c2, i / float(segments - 1))
		ww = seg if i < segments - 1 else w - seg * (segments - 1)
		out.append('<eLabel name="%s%d" position="%d,%d" size="%d,%d" backgroundColor="%s" zPosition="2" />'
			% (name, i, x + i * seg, y, ww, h, hexc(col)))
	return "\n".join(out)


def score_color(score):
	if score >= 85:
		return C["green"]
	if score >= 60:
		return C["gold"]
	return C["red"]


def key_pills(y=1000, labels=("red", "green", "yellow", "blue"), rtl=True, x0=80, width=1760):
	"""Colour-button hints at the bottom. Widgets: key_red ... key_blue (Label)."""
	out = []
	slot = width // 4
	for i, k in enumerate(labels):
		idx = (3 - i) if rtl else i
		x = x0 + idx * slot
		bx = x + slot - 40 if rtl else x
		tx = x if rtl else x + 54
		out.append('<widget name="kp_%s" pixmap="{img:key_%s}" position="%d,%d" size="36,36" alphatest="blend" zPosition="3" />' % (k, k, bx, y + 3))
		out.append('<widget name="key_%s" position="%d,%d" size="%d,42" font="Bold;27" foregroundColor="{text}" '
			'backgroundColor="{bg}" transparent="1" halign="%s" valign="center" zPosition="3" />'
			% (k, tx, y, slot - 60, "right" if rtl else "left"))
	return "\n".join(out)
