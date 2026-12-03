# -*- coding: utf-8 -*-
"""Generates every THAMER 7 graphic (FHD + HD). Run from the repo root: python3 tools/make_assets.py"""
import math
import os
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageChops

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from THAMER7.ui import spec  # noqa: E402  (single source of sizes/icons shared with the skins)

SS = 4  # supersampling
BOLD = os.path.join(ROOT, "THAMER7", "fonts", "t7_display.ttf")
if not os.path.exists(BOLD):
	BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

PAL = {
	"violet": ((0x9B, 0x7B, 0xFF), (0x5B, 0x3D, 0xF5)), "teal": ((0x2E, 0xF2, 0xCF), (0x00, 0xA0, 0x88)),
	"gold": ((0xFF, 0xDB, 0x7A), (0xF0, 0x9A, 0x1C)), "red": ((0xFF, 0x7A, 0x93), (0xE0, 0x2F, 0x58)),
	"green": ((0x5E, 0xEA, 0xB0), (0x12, 0xA2, 0x6E)), "blue": ((0x72, 0xAA, 0xFF), (0x2D, 0x64, 0xEE)),
	"pink": ((0xFF, 0x92, 0xE6), (0xD1, 0x44, 0xB8)), "orange": ((0xFF, 0xBA, 0x6E), (0xF2, 0x72, 0x16)),
	"grey": ((0xB9, 0xC1, 0xE2), (0x5F, 0x68, 0x8C)),
}


def mid(c):
	a, b = PAL[c]
	return tuple((x + y) // 2 for x, y in zip(a, b))


# ---------------------------------------------------------------- primitives
def grad(size, c1, c2, angle=90):
	"""Linear gradient RGBA image; angle 90 = top->bottom, 0 = left->right, 45 = diagonal."""
	w, h = size
	base = Image.new("RGBA", (w, h))
	px = base.load()
	ca, sa = math.cos(math.radians(angle)), math.sin(math.radians(angle))
	proj = [x * ca + y * sa for x, y in ((0, 0), (w, 0), (0, h), (w, h))]
	lo, hi = min(proj), max(proj)
	span = (hi - lo) or 1
	c1 = c1 + (255,) if len(c1) == 3 else c1
	c2 = c2 + (255,) if len(c2) == 3 else c2
	# draw by rows/cols for speed
	if angle == 90:
		for y in range(h):
			t = y / float(max(1, h - 1))
			col = tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(4))
			ImageDraw.Draw(base).line([(0, y), (w, y)], fill=col)
		return base
	if angle == 0:
		for x in range(w):
			t = x / float(max(1, w - 1))
			col = tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(4))
			ImageDraw.Draw(base).line([(x, 0), (x, h)], fill=col)
		return base
	small = Image.new("RGBA", (max(2, w // 4), max(2, h // 4)))
	sp = small.load()
	sw, sh = small.size
	for y in range(sh):
		for x in range(sw):
			t = ((x * 4) * ca + (y * 4) * sa - lo) / span
			sp[x, y] = tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(4))
	return small.resize((w, h), Image.BILINEAR)


def rmask(size, radius, inset=0):
	w, h = size
	m = Image.new("L", (w * SS, h * SS), 0)
	ImageDraw.Draw(m).rounded_rectangle([inset * SS, inset * SS, (w - inset) * SS - 1, (h - inset) * SS - 1],
		radius=radius * SS, fill=255)
	return m.resize((w, h), Image.LANCZOS)


def ring_mask(size, radius, width, inset=0):
	outer = rmask(size, radius, inset)
	inner = rmask(size, max(1, radius - width), inset + width)
	return ImageChops.subtract(outer, inner)


def apply_mask(img, mask, alpha_scale=1.0):
	img = img.copy()
	a = img.getchannel("A")
	a = ImageChops.multiply(a, mask)
	if alpha_scale != 1.0:
		a = a.point(lambda v: int(v * alpha_scale))
	img.putalpha(a)
	return img


def glow(mask, color, blur, strength=1.0):
	g = Image.new("RGBA", mask.size, color + (0,))
	a = mask.filter(ImageFilter.GaussianBlur(blur)).point(lambda v: min(255, int(v * strength)))
	g.putalpha(a)
	return g


def save(img, path, quant=False):
	os.makedirs(os.path.dirname(path), exist_ok=True)
	if quant:
		img = img.convert("RGB").quantize(256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.FLOYDSTEINBERG)
	img.save(path, optimize=True)


# ---------------------------------------------------------------- glyphs (drawn on a 100x100 grid)
class G(object):
	def __init__(self, px):
		self.px = px
		self.k = px * SS / 100.0
		self.m = Image.new("L", (px * SS, px * SS), 0)
		self.d = ImageDraw.Draw(self.m)

	def P(self, pts):
		return [(x * self.k, y * self.k) for x, y in pts]

	def line(self, pts, w, fill=255):
		pts = self.P(pts)
		ww = w * self.k
		self.d.line(pts, fill=fill, width=int(ww), joint="curve")
		for x, y in pts:
			self.d.ellipse([x - ww / 2, y - ww / 2, x + ww / 2, y + ww / 2], fill=fill)

	def circle(self, cx, cy, r, fill=255):
		k = self.k
		self.d.ellipse([(cx - r) * k, (cy - r) * k, (cx + r) * k, (cy + r) * k], fill=fill)

	def ring(self, cx, cy, r, w, fill=255):
		k = self.k
		self.d.ellipse([(cx - r) * k, (cy - r) * k, (cx + r) * k, (cy + r) * k], outline=fill, width=int(w * k))

	def arc(self, cx, cy, r, a0, a1, w, fill=255, caps=True):
		k = self.k
		self.d.arc([(cx - r) * k, (cy - r) * k, (cx + r) * k, (cy + r) * k], a0, a1, fill=fill, width=int(w * k))
		if caps:
			for a in (a0, a1):
				rr = r - w / 2.0
				self.circle(cx + rr * math.cos(math.radians(a)), cy + rr * math.sin(math.radians(a)), w / 2.0, fill)

	def poly(self, pts, fill=255):
		self.d.polygon(self.P(pts), fill=fill)

	def rrect(self, x0, y0, x1, y1, r, fill=255, outline=None, w=0):
		k = self.k
		if outline is not None:
			self.d.rounded_rectangle([x0 * k, y0 * k, x1 * k, y1 * k], radius=r * k, outline=outline, width=int(w * k))
		else:
			self.d.rounded_rectangle([x0 * k, y0 * k, x1 * k, y1 * k], radius=r * k, fill=fill)

	def text(self, t, size, cy=50):
		f = ImageFont.truetype(BOLD, int(size * self.k))
		bb = self.d.textbbox((0, 0), t, font=f)
		w, h = bb[2] - bb[0], bb[3] - bb[1]
		self.d.text(((self.px * SS - w) / 2 - bb[0], cy * self.k - h / 2 - bb[1]), t, font=f, fill=255)

	def mask(self):
		return self.m.resize((self.px, self.px), Image.LANCZOS)


def star_pts(cx, cy, R, r, n=5, rot=-90):
	pts = []
	for i in range(n * 2):
		a = math.radians(rot + i * 180.0 / n)
		rr = R if i % 2 == 0 else r
		pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
	return pts


def _ellipse_pts(cx, cy, rx, ry, rot, a0=0, a1=360, n=72):
	r = math.radians(rot)
	out = []
	for i in range(n + 1):
		t = math.radians(a0 + (a1 - a0) * i / float(n))
		x, y = rx * math.cos(t), ry * math.sin(t)
		out.append((cx + x * math.cos(r) - y * math.sin(r), cy + x * math.sin(r) + y * math.cos(r)))
	return out


def dish_glyph(g):
	"""Satellite dish in 3/4 view: tilted oval rim facing the sky, deep bowl behind it,
	feed arm to the LNB at the focus, a short mast with a foot, and two signal waves."""
	cx, cy, rot = 42.0, 50.0, -42.0
	# deep back of the bowl (half ellipse on the side away from the sky)
	back = _ellipse_pts(cx, cy, 33, 25, rot, 0, 180)
	g.poly(back)
	# rim: full oval, filled
	g.poly(_ellipse_pts(cx, cy, 33, 12, rot))
	# inner face of the dish (cut out, then a thinner lit face) so the rim reads as an edge
	g.poly(_ellipse_pts(cx, cy, 28.5, 8.6, rot), 0)
	g.poly(_ellipse_pts(cx + 1.2, cy - 1.2, 25.5, 6.4, rot), 255)
	# feed arm from the rim centre towards the sky, LNB at the end
	ux, uy = math.cos(math.radians(rot - 90)), math.sin(math.radians(rot - 90))
	lx, ly = cx + ux * 30, cy + uy * 30
	g.line([(cx, cy), (lx, ly)], 5.5)
	g.poly(_ellipse_pts(lx + ux * 2, ly + uy * 2, 6.5, 4.5, rot))
	# mast and foot under the bowl
	bx, by = cx - ux * 18, cy - uy * 18
	g.line([(bx, by), (bx - 2, 90)], 7)
	g.rrect(bx - 16, 87, bx + 12, 94, 3.5)
	# signal waves above the LNB
	wx, wy = lx + ux * 2, ly + uy * 2
	g.arc(wx, wy, 13, 262, 352, 4.5)
	g.arc(wx, wy, 22, 268, 346, 4.5)


def glyph(name, px):
	g = G(px)
	L = g.line
	if name == "wrench":
		L([(26, 76), (56, 46)], 15)
		g.circle(64, 36, 22)
		g.circle(74, 26, 11, 0)
		g.poly([(70, 14), (88, 32), (80, 40), (62, 22)], 0)
	elif name == "sort":
		L([(20, 28), (62, 28)], 10)
		L([(20, 50), (50, 50)], 10)
		L([(20, 72), (38, 72)], 10)
		L([(78, 24), (78, 76)], 9)
		L([(66, 64), (78, 77), (90, 64)], 9)
	elif name in ("lock", "unlock"):
		g.rrect(22, 44, 78, 88, 10)
		if name == "lock":
			g.arc(50, 40, 22, 180, 360, 9)
			L([(32.5, 40), (32.5, 46)], 9)
			L([(67.5, 40), (67.5, 46)], 9)
		else:
			g.arc(36, 34, 20, 180, 360, 9)
			L([(20.5, 34), (20.5, 46)], 9)
		g.circle(50, 62, 6, 0)
		g.poly([(46, 64), (54, 64), (55, 76), (45, 76)], 0)
	elif name == "sparkle":
		g.poly(star_pts(42, 56, 32, 9, 4, -90))
		g.poly(star_pts(76, 24, 15, 4.5, 4, -90))
		g.poly(star_pts(80, 74, 9, 3, 4, -90))
	elif name == "dish":
		dish_glyph(g)
	elif name == "bulb":
		g.circle(50, 40, 25)
		g.rrect(38, 58, 62, 76, 5)
		L([(41, 84), (59, 84)], 7)
		g.poly([(43, 40), (50, 30), (57, 40), (50, 50)], 0)
	elif name == "clock":
		g.ring(50, 50, 36, 9)
		L([(50, 50), (50, 30)], 8)
		L([(50, 50), (64, 58)], 8)
	elif name == "undo" or name == "sync":
		g.arc(52, 54, 30, 200, 470 if name == "sync" else 450, 9, caps=False)
		g.poly([(10, 46), (30, 26), (36, 52)])
		if name == "sync":
			g.poly([(90, 62), (70, 82), (64, 56)])
	elif name == "gear":
		for i in range(8):
			a = math.radians(i * 45)
			cx, cy = 50 + 34 * math.cos(a), 50 + 34 * math.sin(a)
			L([(50, 50), (cx, cy)], 15)
		g.circle(50, 50, 30)
		g.circle(50, 50, 12, 0)
	elif name == "check":
		L([(22, 52), (42, 72), (80, 32)], 12)
	elif name == "warn":
		g.d.rounded_rectangle([0, 0, 1, 1], 0)
		g.poly([(50, 10), (92, 86), (8, 86)])
		g.poly([(46, 36), (54, 36), (53, 62), (47, 62)], 0)
		g.circle(50, 72, 5, 0)
	elif name == "x":
		L([(28, 28), (72, 72)], 12)
		L([(72, 28), (28, 72)], 12)
	elif name == "up":
		L([(50, 80), (50, 24)], 11)
		L([(26, 46), (50, 22), (74, 46)], 11)
	elif name == "down":
		L([(50, 20), (50, 76)], 11)
		L([(26, 54), (50, 78), (74, 54)], 11)
	elif name == "plus":
		L([(50, 22), (50, 78)], 12)
		L([(22, 50), (78, 50)], 12)
	elif name == "hd":
		g.rrect(10, 24, 90, 76, 12, outline=255, w=7)
		g.text("HD", 34)
	elif name == "sat":
		g.poly([(50, 32), (66, 48), (50, 64), (34, 48)])
		g.rrect(4, 40, 30, 56, 3)
		g.rrect(70, 40, 96, 56, 3)
		L([(30, 48), (36, 48)], 4)
		L([(64, 48), (70, 48)], 4)
		g.arc(50, 82, 12, 200, 340, 5)
		g.arc(50, 82, 22, 210, 330, 5)
	elif name == "star":
		g.poly(star_pts(50, 54, 42, 18))
	elif name == "tv":
		g.rrect(12, 20, 88, 72, 10, outline=255, w=8)
		L([(34, 86), (66, 86)], 8)
		L([(50, 74), (50, 84)], 7)
		g.poly([(42, 34), (62, 46), (42, 58)])
	elif name == "live":
		g.circle(50, 50, 12)
		g.arc(50, 50, 28, 120, 240, 7)
		g.arc(50, 50, 28, -60, 60, 7)
		g.arc(50, 50, 44, 125, 235, 7)
		g.arc(50, 50, 44, -55, 55, 7)
	elif name == "globe":
		g.ring(50, 50, 38, 7)
		g.d.ellipse([33 * g.k, 12 * g.k, 67 * g.k, 88 * g.k], outline=255, width=int(6 * g.k))
		L([(14, 50), (86, 50)], 6)
		L([(20, 32), (80, 32)], 5)
		L([(20, 68), (80, 68)], 5)
	elif name == "copy":
		g.rrect(30, 12, 88, 70, 10, outline=255, w=8)
		g.rrect(12, 30, 70, 88, 10)
		g.rrect(20, 38, 62, 80, 5, fill=0)
	elif name == "chart":
		for i, hgt in enumerate((22, 40, 58, 76)):
			x = 18 + i * 20
			g.rrect(x, 88 - hgt, x + 12, 88, 4)
	elif name == "list":
		for y in (26, 50, 74):
			g.circle(20, y, 7)
			L([(36, y), (84, y)], 9)
	elif name == "chat":
		g.rrect(10, 16, 90, 70, 16)
		g.poly([(28, 64), (28, 90), (50, 66)])
		for x in (32, 50, 68):
			g.circle(x, 43, 6, 0)
	elif name == "flag":
		L([(22, 14), (22, 88)], 8)
		g.poly([(24, 16), (82, 22), (68, 38), (84, 56), (24, 54)])
	elif name == "eye_off":
		g.d.ellipse([8 * g.k, 26 * g.k, 92 * g.k, 74 * g.k], outline=255, width=int(8 * g.k))
		g.circle(50, 50, 12)
		L([(16, 86), (84, 14)], 9)
	elif name == "trend":
		L([(12, 74), (38, 48), (56, 62), (86, 30)], 10)
		g.poly([(66, 24), (92, 22), (90, 48)])
	elif name == "calendar":
		g.rrect(12, 20, 88, 88, 12, outline=255, w=8)
		g.rrect(12, 20, 88, 40, 10)
		L([(32, 12), (32, 26)], 8)
		L([(68, 12), (68, 26)], 8)
		g.circle(36, 60, 6)
		g.circle(64, 60, 6)
		g.poly(star_pts(50, 72, 7, 3, 4))
	elif name == "fire":
		g.d.pieslice([22 * g.k, 40 * g.k, 78 * g.k, 92 * g.k], 0, 360, fill=255)
		g.poly([(24, 64), (40, 10), (52, 40), (62, 22), (76, 64)])
		g.circle(50, 70, 10, 0)
	elif name == "ball":
		g.ring(50, 50, 38, 7)
		g.poly([(50, 34), (64, 44), (59, 61), (41, 61), (36, 44)])
		for (x0, y0), (x1, y1) in (((50, 34), (50, 14)), ((64, 44), (84, 38)), ((59, 61), (72, 80)),
				((41, 61), (28, 80)), ((36, 44), (16, 38))):
			L([(x0, y0), (x1, y1)], 5)
	elif name == "film":
		g.rrect(12, 16, 88, 84, 10, outline=255, w=8)
		for y in (28, 50, 72):
			g.rrect(18, y - 5, 28, y + 5, 2)
			g.rrect(72, y - 5, 82, y + 5, 2)
		g.poly([(40, 36), (62, 50), (40, 64)])
	elif name == "note":
		L([(38, 70), (38, 22), (78, 14), (78, 62)], 8)
		L([(38, 34), (78, 26)], 8)
		g.d.ellipse([18 * g.k, 60 * g.k, 42 * g.k, 80 * g.k], fill=255)
		g.d.ellipse([58 * g.k, 52 * g.k, 82 * g.k, 72 * g.k], fill=255)
	elif name == "moon":
		g.circle(48, 50, 36)
		g.circle(64, 40, 30, 0)
		g.poly(star_pts(76, 66, 10, 4, 4))
	elif name == "phone":
		g.rrect(28, 8, 72, 92, 12, outline=255, w=7)
		L([(42, 18), (58, 18)], 5)
		g.circle(50, 80, 5)
	elif name == "users":
		g.circle(36, 34, 15)
		g.d.pieslice([10 * g.k, 52 * g.k, 62 * g.k, 104 * g.k], 180, 360, fill=255)
		g.circle(68, 30, 12)
		g.d.pieslice([48 * g.k, 46 * g.k, 90 * g.k, 88 * g.k], 180, 360, fill=255)
		g.d.rectangle([0, 78 * g.k, 100 * g.k, 100 * g.k], fill=0)
	elif name == "child":
		g.circle(50, 30, 18)
		g.circle(36, 16, 7)
		g.circle(64, 16, 7)
		g.d.pieslice([22 * g.k, 52 * g.k, 78 * g.k, 108 * g.k], 180, 360, fill=255)
		g.d.rectangle([0, 82 * g.k, 100 * g.k, 100 * g.k], fill=0)
		g.circle(43, 30, 3, 0)
		g.circle(57, 30, 3, 0)
	elif name == "share":
		L([(28, 50), (70, 26)], 7)
		L([(28, 50), (70, 74)], 7)
		g.circle(28, 50, 13)
		g.circle(72, 25, 13)
		g.circle(72, 75, 13)
	elif name == "save":
		L([(50, 14), (50, 58)], 9)
		L([(32, 42), (50, 60), (68, 42)], 9)
		L([(16, 62), (16, 84), (84, 84), (84, 62)], 8)
	elif name == "image":
		g.rrect(10, 18, 90, 82, 10, outline=255, w=7)
		g.poly([(20, 74), (42, 46), (56, 62), (66, 52), (82, 74)])
		g.circle(68, 34, 7)
	elif name == "report":
		g.rrect(18, 10, 82, 90, 10, outline=255, w=7)
		L([(32, 70), (32, 58)], 7)
		L([(46, 70), (46, 42)], 7)
		L([(60, 70), (60, 50)], 7)
		L([(32, 28), (66, 28)], 6)
	elif name == "qr":
		for x, y in ((12, 12), (58, 12), (12, 58)):
			g.rrect(x, y, x + 30, y + 30, 6, outline=255, w=6)
			g.rrect(x + 10, y + 10, x + 20, y + 20, 2)
		for x, y in ((60, 60), (76, 60), (60, 76), (76, 76), (68, 68)):
			g.rrect(x, y, x + 10, y + 10, 2)
	elif name == "shield":
		g.poly([(50, 8), (86, 22), (82, 58), (50, 92), (18, 58), (14, 22)])
		L([(34, 50), (46, 62), (68, 38)], 8, fill=0)
	m = g.mask()
	if name == "dish":
		m = _fit(m.transpose(Image.FLIP_LEFT_RIGHT), 0.9)
	return m


def _fit(mask, fill):
	"""Centre the drawn shape and scale it to fill the given share of the box."""
	bb = mask.getbbox()
	if not bb:
		return mask
	px = mask.size[0]
	crop = mask.crop(bb)
	w, h = crop.size
	k = fill * px / float(max(w, h))
	crop = crop.resize((max(1, int(w * k)), max(1, int(h * k))), Image.LANCZOS)
	out = Image.new("L", (px, px), 0)
	out.paste(crop, ((px - crop.size[0]) // 2, (px - crop.size[1]) // 2))
	return out


def tile(glyph_name, color, size, radius_ratio=0.32, glow_pad=0, soft=False):
	"""Gradient squircle with a white glyph. soft=True: translucent tinted tile with coloured glyph."""
	W = size + 2 * glow_pad
	img = Image.new("RGBA", (W, W), (0, 0, 0, 0))
	m = rmask((size, size), int(size * radius_ratio))
	if soft:
		body = Image.new("RGBA", (size, size), mid(color) + (60,))
		body = apply_mask(body, m)
		border = Image.new("RGBA", (size, size), PAL[color][0] + (110,))
		border = apply_mask(border, ring_mask((size, size), int(size * radius_ratio), max(1, size // 40)))
		img.alpha_composite(body, (glow_pad, glow_pad))
		img.alpha_composite(border, (glow_pad, glow_pad))
		gm = glyph(glyph_name, int(size * (0.64 if glyph_name == "dish" else 0.56)))
		gl = Image.new("RGBA", gm.size, PAL[color][0] + (255,))
		gl.putalpha(gm)
		o = glow_pad + (size - gm.size[0]) // 2
		img.alpha_composite(gl, (o, o))
		return img
	if glow_pad:
		full = Image.new("L", (W, W), 0)
		full.paste(m, (glow_pad, glow_pad))
		img.alpha_composite(glow(full, mid(color), glow_pad * 0.55, 1.1))
	body = apply_mask(grad((size, size), PAL[color][0], PAL[color][1], 60), m)
	img.alpha_composite(body, (glow_pad, glow_pad))
	hl = apply_mask(grad((size, size), (255, 255, 255, 70), (255, 255, 255, 0), 90), rmask((size, size), int(size * radius_ratio)))
	hl = hl.crop((0, 0, size, size // 2))
	img.alpha_composite(hl, (glow_pad, glow_pad))
	gm = glyph(glyph_name, int(size * 0.56))
	shadow = Image.new("RGBA", gm.size, (0, 0, 0, 0))
	shadow.putalpha(gm.filter(ImageFilter.GaussianBlur(max(1, size // 40))).point(lambda v: int(v * 0.35)))
	gl = Image.new("RGBA", gm.size, (255, 255, 255, 255))
	gl.putalpha(gm)
	o = glow_pad + (size - gm.size[0]) // 2
	img.alpha_composite(shadow, (o, o + max(1, size // 40)))
	img.alpha_composite(gl, (o, o))
	return img


# ---------------------------------------------------------------- big pieces
def background(w, h, f, plain=False):
	img = grad((w, h), (0x0B, 0x10, 0x22), (0x05, 0x07, 0x10), 90)
	for (cx, cy, r, col, a) in ((0.92, -0.05, 0.55, (0x7C, 0x5C, 0xFF), 70), (0.02, 1.05, 0.5, (0x00, 0xD4, 0xB4), 45),
			(0.5, 0.55, 0.45, (0x3E, 0x63, 0xDD), 18)):
		m = Image.new("L", (w // 4, h // 4), 0)
		d = ImageDraw.Draw(m)
		R = r * w / 4
		d.ellipse([cx * w / 4 - R, cy * h / 4 - R, cx * w / 4 + R, cy * h / 4 + R], fill=a)
		m = m.filter(ImageFilter.GaussianBlur(R * 0.45)).resize((w, h), Image.BILINEAR)
		layer = Image.new("RGBA", (w, h), col + (0,))
		layer.putalpha(m)
		img.alpha_composite(layer)
	# faint dot grid
	dots = Image.new("RGBA", (w, h), (0, 0, 0, 0))
	dd = ImageDraw.Draw(dots)
	step = max(16, int(48 * f))
	for y in range(step // 2, h, step):
		for x in range(step // 2, w, step):
			dd.point((x, y), fill=(255, 255, 255, 14))
	img.alpha_composite(dots)
	if plain:
		# soft spotlight behind the logo area for the intro
		m = Image.new("L", (w // 4, h // 4), 0)
		ImageDraw.Draw(m).ellipse([w / 4 * 0.25, h / 4 * 0.05, w / 4 * 0.75, h / 4 * 0.85], fill=40)
		m = m.filter(ImageFilter.GaussianBlur(w / 4 * 0.08)).resize((w, h), Image.BILINEAR)
		spot = Image.new("RGBA", (w, h), (0x5B, 0x6B, 0xFF, 0))
		spot.putalpha(m)
		img.alpha_composite(spot)
		return img
	# header glass + hairline
	hh = int(190 * f)
	head = grad((w, hh), (255, 255, 255, 10), (255, 255, 255, 3), 90)
	img.alpha_composite(head, (0, 0))
	line = grad((w, max(1, int(2 * f))), (0x7C, 0x5C, 0xFF, 160), (0x00, 0xD4, 0xB4, 160), 0)
	img.alpha_composite(line, (0, hh))
	top = grad((w, max(2, int(5 * f))), (0x7C, 0x5C, 0xFF, 255), (0x00, 0xD4, 0xB4, 255), 0)
	img.alpha_composite(top, (0, 0))
	foot = Image.new("RGBA", (int(1760 * f), 1), (255, 255, 255, 22))
	img.alpha_composite(foot, (int(80 * f), int(975 * f)))
	return img


def logo(f):
	w, h = int(330 * f), int(96 * f)
	img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
	S = SS
	big = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
	d = ImageDraw.Draw(big)
	ft = ImageFont.truetype(BOLD, int(50 * f * S))
	f7 = ImageFont.truetype(BOLD, int(84 * f * S))
	bt = d.textbbox((0, 0), "THAMER", font=ft)
	b7 = d.textbbox((0, 0), "7", font=f7)
	base = int(70 * f * S)  # shared baseline: bottoms of both glyph boxes sit here
	x0 = int(6 * f * S)
	d.text((x0 - bt[0], base - bt[3]), "THAMER", font=ft, fill=(242, 244, 255, 255))
	m7 = Image.new("L", big.size, 0)
	x7 = x0 + (bt[2] - bt[0]) + int(14 * f * S)
	ImageDraw.Draw(m7).text((x7 - b7[0], base - b7[3]), "7", font=f7, fill=255)
	g7 = grad(big.size, (0x9B, 0x7B, 0xFF), (0x2E, 0xF2, 0xCF), 45)
	g7.putalpha(m7)
	big = big.resize((w, h), Image.LANCZOS)
	g7 = g7.resize((w, h), Image.LANCZOS)
	img.alpha_composite(glow(g7.getchannel("A"), (0x00, 0xD4, 0xB4), 10 * f, 0.7))
	img.alpha_composite(big)
	img.alpha_composite(g7)
	bw = int((bt[2] - bt[0]) / S)
	bar = apply_mask(grad((bw, max(2, int(5 * f))), (0x7C, 0x5C, 0xFF), (0x00, 0xD4, 0xB4), 0),
		rmask((bw, max(2, int(5 * f))), max(1, int(3 * f))))
	img.alpha_composite(bar, (int(6 * f), int(82 * f)))
	return img


def glass(size, radius, f, border_alpha=40, fill_top=16, fill_bot=6, accent=None, accent_corner="tr"):
	w, h = size
	img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
	m = rmask(size, radius)
	body = apply_mask(grad(size, (0x1C, 0x26, 0x48, 235), (0x10, 0x16, 0x2C, 235), 90), m)
	img.alpha_composite(body)
	sheen = apply_mask(grad(size, (255, 255, 255, fill_top), (255, 255, 255, fill_bot), 90), m)
	img.alpha_composite(sheen)
	if accent:
		am = Image.new("L", (w, h), 0)
		R = int(h * 0.9)
		cx = w if accent_corner == "tr" else 0
		ImageDraw.Draw(am).ellipse([cx - R, -R, cx + R, R], fill=90)
		am = ImageChops.multiply(am.filter(ImageFilter.GaussianBlur(R * 0.5)), m)
		layer = Image.new("RGBA", size, mid(accent) + (0,))
		layer.putalpha(am)
		img.alpha_composite(layer)
	bm = ring_mask(size, radius, max(1, int(1.5 * f)))
	border = apply_mask(grad(size, (255, 255, 255, border_alpha), (255, 255, 255, border_alpha // 4), 90), bm)
	img.alpha_composite(border)
	return img


def select_ring(size, radius, f, intensity=1.0, width=3):
	"""Gradient border + outer glow. size includes glow padding."""
	w, h = size
	pad = int(18 * f)
	img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
	inner = (w - 2 * pad, h - 2 * pad)
	rm = ring_mask(inner, radius, max(2, int(width * f)))
	full = Image.new("L", (w, h), 0)
	full.paste(rm, (pad, pad))
	gcol = grad((w, h), (0x9B, 0x7B, 0xFF), (0x2E, 0xF2, 0xCF), 20)
	gl = gcol.copy()
	gl.putalpha(full.filter(ImageFilter.GaussianBlur(pad * 0.5)).point(lambda v: min(255, int(v * 1.6 * intensity))))
	img.alpha_composite(gl)
	tint = Image.new("L", (w, h), 0)
	tint.paste(rmask(inner, radius), (pad, pad))
	tl = grad((w, h), (0x7C, 0x5C, 0xFF, int(40 * intensity)), (0x00, 0xD4, 0xB4, int(24 * intensity)), 20)
	tl.putalpha(ImageChops.multiply(tl.getchannel("A"), tint))
	img.alpha_composite(tl)
	b = gcol.copy()
	b.putalpha(full)
	img.alpha_composite(b)
	return img


def health_ring(px, frac, f):
	S = px * SS
	m_track = Image.new("L", (S, S), 0)
	w = int(13 * f * SS)
	pad = int(6 * f * SS)
	ImageDraw.Draw(m_track).ellipse([pad, pad, S - pad, S - pad], outline=255, width=w)
	img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
	track = Image.new("RGBA", (S, S), (255, 255, 255, 26))
	track.putalpha(m_track.point(lambda v: v * 26 // 255))
	img.alpha_composite(track)
	if frac > 0:
		m = Image.new("L", (S, S), 0)
		d = ImageDraw.Draw(m)
		a1 = -90 + 360 * frac
		d.arc([pad, pad, S - pad, S - pad], -90, a1, fill=255, width=w)
		r = (S - 2 * pad) / 2.0 - w / 2.0
		for a in (-90, a1):
			cx = S / 2.0 + r * math.cos(math.radians(a))
			cy = S / 2.0 + r * math.sin(math.radians(a))
			d.ellipse([cx - w / 2, cy - w / 2, cx + w / 2, cy + w / 2], fill=255)
		col = grad((S, S), (0x9B, 0x7B, 0xFF), (0x2E, 0xF2, 0xCF), 45)
		gl = col.copy()
		gl.putalpha(m.filter(ImageFilter.GaussianBlur(w * 0.6)).point(lambda v: v // 2))
		img.alpha_composite(gl)
		col.putalpha(m)
		img.alpha_composite(col)
	return img.resize((px, px), Image.LANCZOS)


def pill(size, color, f):
	w, h = size
	m = rmask(size, h // 2)
	img = apply_mask(Image.new("RGBA", size, mid(color) + (52,)), m)
	img.alpha_composite(apply_mask(Image.new("RGBA", size, PAL[color][0] + (150,)), ring_mask(size, h // 2, max(1, int(1.5 * f)))))
	return img


def key_dot(color, px):
	S = px * SS
	img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
	c = {"red": (0xE5, 0x48, 0x4D), "green": (0x30, 0xA4, 0x6C), "yellow": (0xF5, 0xB7, 0x00), "blue": (0x3E, 0x63, 0xDD)}[color]
	m = Image.new("L", (S, S), 0)
	ImageDraw.Draw(m).ellipse([S * 0.12, S * 0.12, S * 0.88, S * 0.88], fill=255)
	img.alpha_composite(glow(m, c, S * 0.08, 0.9))
	body = grad((S, S), tuple(min(255, v + 60) for v in c), c, 90)
	body.putalpha(m)
	img.alpha_composite(body)
	hm = Image.new("L", (S, S), 0)
	ImageDraw.Draw(hm).ellipse([S * 0.26, S * 0.18, S * 0.74, S * 0.46], fill=90)
	img.alpha_composite(glow(hm, (255, 255, 255), 1, 1.0))
	return img.resize((px, px), Image.LANCZOS)


def checkbox(on, px, f):
	img = Image.new("RGBA", (px, px), (0, 0, 0, 0))
	m = rmask((px, px), int(px * 0.3))
	if on:
		img.alpha_composite(apply_mask(grad((px, px), PAL["teal"][0], PAL["teal"][1], 60), m))
		gm = glyph("check", int(px * 0.7))
		gl = Image.new("RGBA", gm.size, (255, 255, 255, 255))
		gl.putalpha(gm)
		o = (px - gm.size[0]) // 2
		img.alpha_composite(gl, (o, o))
	else:
		img.alpha_composite(apply_mask(Image.new("RGBA", (px, px), (255, 255, 255, 14)), m))
		img.alpha_composite(apply_mask(Image.new("RGBA", (px, px), (255, 255, 255, 90)), ring_mask((px, px), int(px * 0.3), max(1, int(2 * f)))))
	return img


def row_card(w, h, f, selected=False):
	img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
	pad = int(6 * f)
	inner = (w, h - 2 * pad)
	r = int(22 * f)
	m = rmask(inner, r)
	if selected:
		body = apply_mask(grad(inner, (0x7C, 0x5C, 0xFF, 120), (0x3E, 0x63, 0xDD, 70), 0), m)
		img.alpha_composite(body, (0, pad))
		sheen = apply_mask(grad(inner, (255, 255, 255, 34), (255, 255, 255, 0), 90), m)
		img.alpha_composite(sheen, (0, pad))
		b = grad(inner, (0x9B, 0x7B, 0xFF, 255), (0x2E, 0xF2, 0xCF, 255), 0)
		b.putalpha(ring_mask(inner, r, max(2, int(2 * f))))
		img.alpha_composite(b, (0, pad))
	else:
		img.alpha_composite(apply_mask(grad(inner, (255, 255, 255, 16), (255, 255, 255, 7), 90), m), (0, pad))
		img.alpha_composite(apply_mask(grad(inner, (255, 255, 255, 30), (255, 255, 255, 8), 90),
			ring_mask(inner, r, max(1, int(1.2 * f)))), (0, pad))
	return img


def header_bar(f):
	w, h = max(4, int(6 * f)), int(30 * f)
	return apply_mask(grad((w, h), PAL["violet"][0], PAL["teal"][0], 90), rmask((w, h), w // 2))


# ---------------------------------------------------------------- flags
ARFONT = os.path.join(ROOT, "THAMER7", "fonts", "t7_display.ttf")


def _star(d, cx, cy, R, fill, n=5, rot=-90, inner=0.4):
	d.polygon(star_pts(cx, cy, R, R * inner, n, rot), fill=fill)


def _crescent(d, cx, cy, r, fill, bg, dx):
	d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=fill)
	d.ellipse([cx - r * 0.8 + dx, cy - r * 0.8, cx + r * 0.8 + dx, cy + r * 0.8], fill=bg)


def _hstripes(d, W, H, cols, weights=None):
	weights = weights or [1] * len(cols)
	tot = float(sum(weights))
	y = 0
	for c, w in zip(cols, weights):
		h = H * w / tot
		d.rectangle([0, int(y), W, int(y + h) + 1], fill=c)
		y += h


def _arabic(img, text, cx, cy, size, fill):
	try:
		f = ImageFont.truetype(ARFONT, int(size), layout_engine=ImageFont.Layout.RAQM)
	except Exception:
		return
	ImageDraw.Draw(img).text((cx, cy), text, font=f, fill=fill, anchor="mm")


def draw_flag(code, W, H):
	img = Image.new("RGB", (W, H), (255, 255, 255))
	d = ImageDraw.Draw(img)
	R, G, K, Wt = (206, 17, 38), (0, 122, 61), (0, 0, 0), (255, 255, 255)
	if code == "IQ":
		_hstripes(d, W, H, [R, Wt, K])
		_arabic(img, u"الله أكبر", W / 2, H / 2, H * 0.2, (0, 122, 61))
	elif code == "SA":
		d.rectangle([0, 0, W, H], fill=(0, 108, 53))
		_arabic(img, u"لا إله إلا الله", W / 2, H * 0.42, H * 0.17, Wt)
		d.rectangle([W * 0.28, H * 0.66, W * 0.72, H * 0.69], fill=Wt)
	elif code == "AE":
		_hstripes(d, W, H, [G, Wt, K])
		d.rectangle([0, 0, W * 0.25, H], fill=R)
	elif code == "KW":
		_hstripes(d, W, H, [(0, 122, 61), Wt, R])
		d.polygon([(0, 0), (W * 0.25, H / 3.0), (W * 0.25, H * 2 / 3.0), (0, H)], fill=K)
	elif code in ("QA", "BH"):
		col = (138, 21, 56) if code == "QA" else R
		d.rectangle([0, 0, W, H], fill=col)
		n = 9 if code == "QA" else 5
		x0, x1 = W * (0.3 if code == "QA" else 0.25), W * (0.42 if code == "QA" else 0.38)
		pts = [(0, 0), (x0, 0)]
		for i in range(n):
			pts += [(x1, H * (i + 0.5) / n), (x0, H * (i + 1.0) / n)]
		pts += [(0, H)]
		d.polygon(pts, fill=Wt)
	elif code == "OM":
		_hstripes(d, W, H, [Wt, R, G])
		d.rectangle([0, 0, W * 0.25, H], fill=R)
		d.rectangle([W * 0.25, H / 3.0, W, H * 2 / 3.0], fill=R)
	elif code == "EG":
		_hstripes(d, W, H, [R, Wt, K])
		d.ellipse([W / 2 - H * 0.12, H / 2 - H * 0.12, W / 2 + H * 0.12, H / 2 + H * 0.12], fill=(192, 147, 0))
	elif code == "JO":
		_hstripes(d, W, H, [K, Wt, G])
		d.polygon([(0, 0), (W * 0.5, H / 2), (0, H)], fill=R)
		_star(d, W * 0.17, H / 2, H * 0.1, Wt, 7, inner=0.45)
	elif code == "SY":
		_hstripes(d, W, H, [G, Wt, K])
		for x in (0.3, 0.5, 0.7):
			_star(d, W * x, H / 2, H * 0.1, R)
	elif code == "LB":
		_hstripes(d, W, H, [R, Wt, R], [1, 2, 1])
		d.polygon([(W / 2, H * 0.3), (W * 0.62, H * 0.62), (W * 0.38, H * 0.62)], fill=G)
		d.rectangle([W * 0.49, H * 0.6, W * 0.51, H * 0.7], fill=G)
	elif code == "PS":
		_hstripes(d, W, H, [K, Wt, G])
		d.polygon([(0, 0), (W * 0.42, H / 2), (0, H)], fill=R)
	elif code == "YE":
		_hstripes(d, W, H, [R, Wt, K])
	elif code == "LY":
		_hstripes(d, W, H, [(231, 0, 19), K, (35, 158, 70)], [1, 2, 1])
		_crescent(d, W * 0.48, H / 2, H * 0.16, Wt, K, H * 0.06)
		_star(d, W * 0.58, H / 2, H * 0.07, Wt)
	elif code == "TN":
		d.rectangle([0, 0, W, H], fill=(231, 0, 19))
		d.ellipse([W / 2 - H * 0.25, H / 2 - H * 0.25, W / 2 + H * 0.25, H / 2 + H * 0.25], fill=Wt)
		_crescent(d, W / 2, H / 2, H * 0.19, (231, 0, 19), Wt, H * 0.05)
		_star(d, W / 2 + H * 0.05, H / 2, H * 0.1, (231, 0, 19))
	elif code == "DZ":
		d.rectangle([0, 0, W / 2, H], fill=(0, 98, 51))
		d.rectangle([W / 2, 0, W, H], fill=Wt)
		_crescent(d, W / 2, H / 2, H * 0.25, (210, 16, 52), Wt if False else None, 0)
		d.ellipse([W / 2 - H * 0.25, H / 2 - H * 0.25, W / 2 + H * 0.25, H / 2 + H * 0.25], fill=(210, 16, 52))
		d.ellipse([W / 2 - H * 0.18, H / 2 - H * 0.2, W / 2 + H * 0.24, H / 2 + H * 0.2], fill=None)
		mask = Image.new("L", (W, H), 0)
		md = ImageDraw.Draw(mask)
		md.ellipse([W / 2 - H * 0.17, H / 2 - H * 0.21, W / 2 + H * 0.25, H / 2 + H * 0.21], fill=255)
		bgimg = Image.new("RGB", (W, H), (0, 98, 51))
		bgimg.paste(Image.new("RGB", (W // 2 + 1, H), Wt), (W // 2, 0))
		img.paste(bgimg, (0, 0), mask)
		d = ImageDraw.Draw(img)
		_star(d, W / 2 + H * 0.13, H / 2, H * 0.11, (210, 16, 52))
	elif code == "MA":
		d.rectangle([0, 0, W, H], fill=(193, 39, 45))
		pts = star_pts(W / 2, H / 2, H * 0.28, H * 0.28, 5)
		order = [pts[0], pts[4], pts[8], pts[2], pts[6], pts[0]]
		d.line(order, fill=(0, 98, 51), width=max(1, int(H * 0.05)))
	elif code == "SD":
		_hstripes(d, W, H, [(210, 16, 52), Wt, K])
		d.polygon([(0, 0), (W * 0.33, H / 2), (0, H)], fill=(0, 114, 41))
	elif code == "TR":
		d.rectangle([0, 0, W, H], fill=(227, 10, 23))
		_crescent(d, W * 0.38, H / 2, H * 0.25, Wt, (227, 10, 23), H * 0.07)
		_star(d, W * 0.53, H / 2, H * 0.11, Wt, rot=180)
	elif code == "IR":
		_hstripes(d, W, H, [(35, 159, 64), Wt, (218, 0, 0)])
		d.ellipse([W / 2 - H * 0.08, H / 2 - H * 0.1, W / 2 + H * 0.08, H / 2 + H * 0.1], fill=(218, 0, 0))
	elif code == "MR":
		_hstripes(d, W, H, [(210, 16, 52), (0, 161, 92), (210, 16, 52)], [1, 6, 1])
		d.pieslice([W / 2 - H * 0.24, H * 0.2, W / 2 + H * 0.24, H * 0.68], 0, 180, fill=(255, 214, 0))
		d.ellipse([W / 2 - H * 0.2, H * 0.12, W / 2 + H * 0.2, H * 0.6], fill=(0, 161, 92))
		_star(d, W / 2, H * 0.34, H * 0.08, (255, 214, 0))
	elif code == "SO":
		d.rectangle([0, 0, W, H], fill=(65, 137, 221))
		_star(d, W / 2, H / 2, H * 0.22, Wt)
	elif code == "KRD":
		_hstripes(d, W, H, [(237, 35, 36), Wt, (39, 138, 61)])
		_star(d, W / 2, H / 2, H * 0.14, (254, 189, 17), 21, inner=0.6)
	else:  # international / other
		d.rectangle([0, 0, W, H], fill=(46, 80, 150) if code == "INT" else (90, 96, 120))
		gm = glyph("globe", int(H * 0.78))
		gl = Image.new("RGB", gm.size, Wt)
		img.paste(gl, ((W - gm.size[0]) // 2, (H - gm.size[1]) // 2), gm)
	return img


FLAG_CODES = ["IQ", "SA", "AE", "KW", "QA", "BH", "OM", "EG", "JO", "SY", "LB", "PS", "YE", "LY", "TN", "DZ",
	"MA", "SD", "MR", "SO", "TR", "IR", "KRD", "INT", "XX"]


def flag_image(code, w, h, f):
	S = 4
	base = draw_flag(code, w * S, h * S).convert("RGBA")
	sheen = grad((w * S, h * S), (255, 255, 255, 50), (255, 255, 255, 0), 90)
	sheen = sheen.crop((0, 0, w * S, h * S // 2))
	base.alpha_composite(sheen, (0, 0))
	base = base.resize((w, h), Image.LANCZOS)
	r = max(2, int(h * 0.18))
	out = apply_mask(base, rmask((w, h), r))
	out.alpha_composite(apply_mask(Image.new("RGBA", (w, h), (255, 255, 255, 70)), ring_mask((w, h), r, max(1, int(1 * f)))))
	return out


# ---------------------------------------------------------------- intro
def wave_frame(px, phase, f):
	S = px * 2
	img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
	rmax = S / 2.0 - 4 * f * 2
	col = grad((S, S), (0x9B, 0x7B, 0xFF), (0x2E, 0xF2, 0xCF), 30)
	for k in range(3):
		t = (phase + k / 3.0) % 1.0
		r = rmax * (0.22 + 0.78 * t)
		a = int(210 * (1 - t) ** 1.6)
		m = Image.new("L", (S, S), 0)
		w = max(2, int((7 - 4 * t) * f * 2))
		ImageDraw.Draw(m).ellipse([S / 2 - r, S / 2 - r, S / 2 + r, S / 2 + r], outline=255, width=w)
		m = m.filter(ImageFilter.GaussianBlur(1.2 * f * 2)).point(lambda v, a=a: v * a // 255)
		layer = col.copy()
		layer.putalpha(m)
		img.alpha_composite(layer)
	return img.resize((px, px), Image.LANCZOS)


def letter_images(f):
	"""Returns [(char, image, x, y)] in design units for the logo letters + layout json."""
	size = spec.SPLASH_LOGO_SIZE
	font = ImageFont.truetype(BOLD, size * SS)
	pad = 30
	bb = font.getbbox("THAMER7", anchor="ls")
	top, bottom = bb[1] / SS, bb[3] / SS   # relative to baseline (top negative)
	asc = -top
	items = []
	x = 0
	for ch in "THAMER7":
		if ch == "7":
			x += 34
		adv = font.getlength(ch) / SS
		w, h = int(adv + 2 * pad), int(bottom - top + 2 * pad)
		big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
		m = Image.new("L", big.size, 0)
		ImageDraw.Draw(m).text((pad * SS, (pad + asc) * SS), ch, font=font, fill=255, anchor="ls")
		m = m.resize((w, h), Image.LANCZOS)
		img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
		if ch == "7":
			img.alpha_composite(glow(m, (0x00, 0xD4, 0xB4), 14, 1.2))
			body = grad((w, h), (0x9B, 0x7B, 0xFF), (0x2E, 0xF2, 0xCF), 60)
		else:
			sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
			sh.putalpha(m.filter(ImageFilter.GaussianBlur(6)).point(lambda v: v * 140 // 255))
			img.alpha_composite(sh, (0, 6))
			img.alpha_composite(glow(m, (0x7C, 0x5C, 0xFF), 10, 0.45))
			body = grad((w, h), (255, 255, 255), (0xC6, 0xCC, 0xEE), 90)
		body.putalpha(m)
		img.alpha_composite(body)
		items.append((ch, img, x - pad, 0))
		x += adv
	total = x
	left = 960 - total / 2.0
	out = []
	for ch, img, dx, _y in items:
		out.append((ch, img, int(round(left + dx)), spec.SPLASH_LOGO_Y))
	return out


def build_splash(out, f):
	import json
	sz = lambda v: int(round(v * f))
	dish = tile("dish", "teal", sz(spec.SPLASH_DISH), radius_ratio=0.5, glow_pad=sz(spec.SPLASH_DISH_PAD))
	save(dish, os.path.join(out, "sp_dish.png"))
	n = spec.SPLASH_WAVE_FRAMES
	for i in range(n):
		save(wave_frame(sz(spec.SPLASH_WAVE), i / float(n) / 3.0, f), os.path.join(out, "sp_wave%d.png" % i))
	for glyph_name, color in spec.SPLASH_ORBIT:
		save(tile(glyph_name, color, sz(spec.SPLASH_TILE_F), glow_pad=sz(spec.SPLASH_TILE_F_PAD)),
			os.path.join(out, "sp_f_%s.png" % glyph_name))
		b = tile(glyph_name, color, sz(spec.SPLASH_TILE_B))
		b.putalpha(b.getchannel("A").point(lambda v: v * 120 // 255))
		save(b, os.path.join(out, "sp_b_%s.png" % glyph_name))
	layout = []
	for i, (ch, img, x, y) in enumerate(letter_images(1.0)):
		w, h = img.size
		if f != 1.0:
			img = img.resize((sz(w), sz(h)), Image.LANCZOS)
		save(img, os.path.join(out, "sp_l%d.png" % i))
		layout.append({"ch": ch, "x": x, "y": y, "w": w, "h": h})
	with open(os.path.join(out, "splash.json"), "w") as fp:
		json.dump(layout, fp)
	bw, bh = sz(spec.SPLASH_BAR[0]), max(4, sz(spec.SPLASH_BAR[1]))
	save(apply_mask(Image.new("RGBA", (bw, bh), (255, 255, 255, 30)), rmask((bw, bh), bh // 2)), os.path.join(out, "sp_track.png"))
	save(apply_mask(grad((bw, bh), (0x7C, 0x5C, 0xFF), (0x2E, 0xF2, 0xCF), 0), rmask((bw, bh), bh // 2)), os.path.join(out, "sp_fill.png"))
	for i, inten in enumerate((0.35, 0.6, 0.85, 1.0)):
		gw, gh = sz(1000), sz(300)
		m = Image.new("L", (gw, gh), 0)
		ImageDraw.Draw(m).ellipse([gw * 0.12, gh * 0.28, gw * 0.88, gh * 0.72], fill=int(150 * inten))
		m = m.filter(ImageFilter.GaussianBlur(sz(46)))
		g2 = grad((gw, gh), (0x7C, 0x5C, 0xFF), (0x00, 0xD4, 0xB4), 0)
		g2.putalpha(m)
		save(g2, os.path.join(out, "sp_glow%d.png" % i))


# ---------------------------------------------------------------- main
def build(tag, f):
	out = os.path.join(ROOT, "THAMER7", "images", tag)
	sz = lambda v: int(round(v * f))
	save(background(1920 if f == 1 else sz(1920), 1080 if f == 1 else sz(1080), f), os.path.join(out, "bg.png"), quant=True)
	save(background(sz(1920), sz(1080), f, plain=True), os.path.join(out, "sp_bg.png"), quant=True)
	save(logo(f), os.path.join(out, "logo.png"))
	for name, size, accent, corner in spec.GLASS:
		save(glass((sz(size[0]), sz(size[1])), sz(spec.RADIUS[name]), f, accent=accent, accent_corner=corner),
			os.path.join(out, name + ".png"))
	for i, inten in enumerate(spec.PULSE):
		save(select_ring((sz(spec.CW + 36), sz(spec.CH + 36)), sz(30), f, inten), os.path.join(out, "sel%d.png" % i))
	for i in range(21):
		save(health_ring(sz(spec.RING), i / 20.0, f), os.path.join(out, "ring%02d.png" % i))
	for glyph_name, color in spec.CARD_TILES:
		save(tile(glyph_name, color, sz(spec.TILE_BIG), glow_pad=sz(16)), os.path.join(out, "tb_%s_%s.png" % (glyph_name, color)))
		save(tile(glyph_name, color, sz(spec.TILE_HDR), glow_pad=sz(12)), os.path.join(out, "th_%s_%s.png" % (glyph_name, color)))
	for glyph_name, color in spec.ROW_ICONS:
		save(tile(glyph_name, color, sz(spec.TILE_ROW), soft=True), os.path.join(out, "ti_%s_%s.png" % (glyph_name, color)))
	for glyph_name, color in spec.CHIP_ICONS:
		save(tile(glyph_name, color, sz(spec.TILE_CHIP)), os.path.join(out, "tc_%s_%s.png" % (glyph_name, color)))
	for c in PAL:
		save(pill((sz(spec.BADGE[0]), sz(spec.BADGE[1])), c, f), os.path.join(out, "badge_%s.png" % c))
	for k in ("red", "green", "yellow", "blue"):
		save(key_dot(k, sz(36)), os.path.join(out, "key_%s.png" % k))
	save(checkbox(True, sz(40), f), os.path.join(out, "chk_on.png"))
	save(checkbox(False, sz(40), f), os.path.join(out, "chk_off.png"))
	save(row_card(sz(1760), sz(spec.ROW_H), f), os.path.join(out, "row.png"))
	save(row_card(sz(1760), sz(spec.ROW_H), f, True), os.path.join(out, "row_sel.png"))
	save(row_card(sz(1760), sz(spec.CFG_H), f, True), os.path.join(out, "cfg_sel.png"))
	save(header_bar(f), os.path.join(out, "hdr_bar.png"))
	for n in (2, 3, 4, 5):
		tw = 1760 // n
		save(row_card(sz(tw - 24), sz(64), f, True), os.path.join(out, "tab%d.png" % n))
	for code in FLAG_CODES:
		save(flag_image(code, sz(spec.FLAG[0]), sz(spec.FLAG[1]), f), os.path.join(out, "flag_%s.png" % code))
		save(flag_image(code, sz(spec.FLAG_S[0]), sz(spec.FLAG_S[1]), f), os.path.join(out, "flags_%s.png" % code))
	build_splash(out, f)
	return out


if __name__ == "__main__":
	for tag, f in (("fhd", 1.0), ("hd", 1280 / 1920.0)):
		print(build(tag, f))
