# -*- coding: utf-8 -*-
"""Plugin-browser icon (plugin.png, 220x132) + a large preview. Run: python3 tools/make_icon.py"""
import os
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_assets as A  # noqa: E402

ROOT = A.ROOT


def blob(size, cx, cy, r, color, alpha, blur):
	m = Image.new("L", size, 0)
	ImageDraw.Draw(m).ellipse([cx - r, cy - r, cx + r, cy + r], fill=alpha)
	m = m.filter(ImageFilter.GaussianBlur(blur))
	layer = Image.new("RGBA", size, color + (0,))
	layer.putalpha(m)
	return layer


def icon(k=1):
	W, H, S = 220 * k, 132 * k, 4 * k
	w, h = W * 4, H * 4
	R = int(24 * S)
	img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
	card = Image.new("RGBA", (w, h), (0, 0, 0, 0))
	card.alpha_composite(A.grad((w, h), (0x24, 0x16, 0x5E), (0x07, 0x10, 0x26), 35))
	# aurora light
	card.alpha_composite(blob((w, h), int(w * 0.18), int(h * 0.15), int(h * 0.75), (0x7C, 0x5C, 0xFF), 150, 28 * S))
	card.alpha_composite(blob((w, h), int(w * 0.95), int(h * 1.0), int(h * 0.8), (0x00, 0xD4, 0xB4), 120, 30 * S))
	card.alpha_composite(blob((w, h), int(w * 0.62), int(h * 0.0), int(h * 0.45), (0xFF, 0x5C, 0xC8), 55, 24 * S))
	# fine orbit lines behind the dish
	orb = Image.new("RGBA", (w, h), (0, 0, 0, 0))
	od = ImageDraw.Draw(orb)
	ox, oy = int(w * 0.195), int(h * 0.5)
	for k, a in ((1.0, 34), (1.45, 22), (1.9, 14)):
		rr = int(h * 0.36 * k)
		od.ellipse([ox - rr, oy - rr, ox + rr, oy + rr], outline=(255, 255, 255, a), width=max(1, int(1.2 * S)))
	card.alpha_composite(orb)
	# a few satellites / stars on the orbits
	sd = ImageDraw.Draw(card)
	for (px, py, pr, col) in ((0.43, 0.13, 2.6, (0x2E, 0xF2, 0xCF)), (0.05, 0.88, 2.2, (0x9B, 0x7B, 0xFF)),
			(0.36, 0.93, 1.8, (255, 255, 255)), (0.92, 0.18, 1.6, (255, 255, 255))):
		cx, cy, r = int(w * px), int(h * py), pr * S
		sd.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col + (230,))
	# top sheen
	sheen = A.grad((w, h // 2), (255, 255, 255, 26), (255, 255, 255, 0), 90)
	card.alpha_composite(sheen, (0, 0))
	mask = A.rmask((w, h), R)
	img.alpha_composite(A.apply_mask(card, mask))
	# gradient border
	ring = A.grad((w, h), (0x9B, 0x7B, 0xFF, 230), (0x2E, 0xF2, 0xCF, 230), 20)
	img.alpha_composite(A.apply_mask(ring, A.ring_mask((w, h), R, int(2.2 * S))))

	# dish tile with glow
	ts = int(h * 0.50)
	pad = int(ts * 0.22)
	orig = A.glyph
	A.glyph = lambda n, px: A._fit(orig(n, px), 0.98) if n == "dish" else orig(n, px)
	try:
		t = A.tile("dish", "violet", ts, glow_pad=pad)
	finally:
		A.glyph = orig
	img.alpha_composite(t, (ox - ts // 2 - pad, oy - ts // 2 - pad))

	# wordmark: sized to fit the space right of the tile
	x0 = int(w * 0.385)
	room = int(w * 0.955) - x0
	d = ImageDraw.Draw(img)
	size = 30.0
	while True:
		ft = ImageFont.truetype(A.BOLD, int(size * S))
		f7 = ImageFont.truetype(A.BOLD, int(size * 1.9 * S))
		bt = d.textbbox((0, 0), "THAMER", font=ft)
		b7 = d.textbbox((0, 0), "7", font=f7)
		gap = int(size * 0.18 * S)
		if (bt[2] - bt[0]) + gap + (b7[2] - b7[0]) <= room or size < 12:
			break
		size -= 0.5
	fs = ImageFont.truetype(A.BOLD, int(size * 0.42 * S))
	base = int(h * 0.585)
	shadow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
	ImageDraw.Draw(shadow).text((x0 - bt[0], base - bt[3] + 2 * S), "THAMER", font=ft, fill=(0, 0, 0, 150))
	img.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(2 * S)))
	d.text((x0 - bt[0], base - bt[3]), "THAMER", font=ft, fill=(246, 247, 255, 255))
	x7 = x0 + (bt[2] - bt[0]) + gap
	m7 = Image.new("L", (w, h), 0)
	ImageDraw.Draw(m7).text((x7 - b7[0], base - b7[3]), "7", font=f7, fill=255)
	g7 = A.grad((w, h), (0xB5, 0x9B, 0xFF), (0x2E, 0xF2, 0xCF), 60)
	g7.putalpha(m7)
	img.alpha_composite(A.glow(m7, (0x00, 0xD4, 0xB4), 8 * S, 0.8))
	img.alpha_composite(g7)
	# underline bar + tagline
	bw = bt[2] - bt[0]
	bar = A.apply_mask(A.grad((bw, int(4 * S)), (0x7C, 0x5C, 0xFF), (0x00, 0xD4, 0xB4), 0), A.rmask((bw, int(4 * S)), int(2 * S)))
	img.alpha_composite(bar, (x0, base + int(6 * S)))
	tag = "SMART CHANNELS"
	x = x0
	ty = base + int(15 * S)
	for ch in tag:
		d.text((x, ty), ch, font=fs, fill=(0x9F, 0xF5, 0xE6, 235))
		x += d.textlength(ch, font=fs) + int(size * 0.05 * S)
	return img.resize((W, H), Image.LANCZOS)


if __name__ == "__main__":
	out = os.path.join(ROOT, "THAMER7", "plugin.png")
	A.save(icon(), out)
	prev = sys.argv[1] if len(sys.argv) > 1 else "/home/claude/shots/plugin_icon_preview.png"
	big = icon(3)
	bg = Image.new("RGBA", (760, 496), (0x0B, 0x10, 0x22, 255))
	bg.alpha_composite(big, (50, 50))
	bg.convert("RGB").save(prev)
	print(out, prev)
