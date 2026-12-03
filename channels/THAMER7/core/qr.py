# -*- coding: utf-8 -*-
"""Small pure-Python QR code encoder (byte mode, versions 1-10, levels L/M) and a PNG writer.
Used to show the phone-panel address as a QR code on the TV - no extra packages needed on the receiver."""
import struct
import zlib

TOTAL = [0, 26, 44, 70, 100, 134, 172, 196, 242, 292, 346]
# (ecc codewords per block, number of blocks)
ECC = {
	"L": [None, (7, 1), (10, 1), (15, 1), (20, 1), (26, 1), (18, 2), (20, 2), (24, 2), (30, 2), (18, 4)],
	"M": [None, (10, 1), (16, 1), (26, 1), (18, 2), (24, 2), (16, 4), (18, 4), (22, 4), (22, 5), (26, 5)],
}
FORMAT_BITS = {"L": 1, "M": 0}
ALIGN = [None, [], [6, 18], [6, 22], [6, 26], [6, 30], [6, 34], [6, 22, 38], [6, 24, 42], [6, 26, 46], [6, 28, 50]]
REMAINDER = [0, 0, 7, 7, 7, 7, 7, 0, 0, 0, 0]


def _gf_mul(x, y):
	z = 0
	for i in range(7, -1, -1):
		z = (z << 1) ^ ((z >> 7) * 0x11D)
		z ^= ((y >> i) & 1) * x
	return z & 0xFF


def _rs_divisor(degree):
	result = [0] * (degree - 1) + [1]
	root = 1
	for _i in range(degree):
		for j in range(len(result)):
			result[j] = _gf_mul(result[j], root)
			if j + 1 < len(result):
				result[j] ^= result[j + 1]
		root = _gf_mul(root, 0x02)
	return result


def _rs_remainder(data, divisor):
	result = [0] * len(divisor)
	for b in data:
		factor = b ^ result.pop(0)
		result.append(0)
		for i, coef in enumerate(divisor):
			result[i] ^= _gf_mul(coef, factor)
	return result


def _data_capacity(ver, ecl):
	ec, nb = ECC[ecl][ver]
	return TOTAL[ver] - ec * nb


def _encode_data(payload, ver, ecl):
	bits = []

	def put(val, n):
		for i in range(n - 1, -1, -1):
			bits.append((val >> i) & 1)
	put(0b0100, 4)
	put(len(payload), 8 if ver < 10 else 16)
	for b in bytearray(payload):
		put(b, 8)
	cap = _data_capacity(ver, ecl) * 8
	put(0, min(4, cap - len(bits)))
	while len(bits) % 8:
		bits.append(0)
	out = [int("".join(str(b) for b in bits[i:i + 8]), 2) for i in range(0, len(bits), 8)]
	pad = 0xEC
	while len(out) < cap // 8:
		out.append(pad)
		pad ^= 0xEC ^ 0x11
	return out


def _interleave(data, ver, ecl):
	ec, nb = ECC[ecl][ver]
	total_data = len(data)
	short = total_data // nb
	n_long = total_data % nb
	blocks, k = [], 0
	div = _rs_divisor(ec)
	for i in range(nb):
		ln = short + (1 if i >= nb - n_long else 0)
		d = data[k:k + ln]
		k += ln
		blocks.append((d, _rs_remainder(d, div)))
	out = []
	for i in range(short + 1):
		for d, _e in blocks:
			if i < len(d):
				out.append(d[i])
	for i in range(ec):
		for _d, e in blocks:
			out.append(e[i])
	return out


class QR(object):
	def __init__(self, ver):
		self.ver = ver
		self.size = ver * 4 + 17
		self.m = [[False] * self.size for _ in range(self.size)]
		self.fn = [[False] * self.size for _ in range(self.size)]

	def set_fn(self, x, y, dark):
		self.m[y][x] = bool(dark)
		self.fn[y][x] = True

	def draw_function(self, ecl, mask):
		n = self.size
		for i in range(n):
			self.set_fn(6, i, i % 2 == 0)
			self.set_fn(i, 6, i % 2 == 0)
		for cx, cy in ((3, 3), (n - 4, 3), (3, n - 4)):
			for dy in range(-4, 5):
				for dx in range(-4, 5):
					x, y = cx + dx, cy + dy
					if 0 <= x < n and 0 <= y < n:
						dist = max(abs(dx), abs(dy))
						self.set_fn(x, y, dist not in (2, 4))
		al = ALIGN[self.ver]
		for i, a in enumerate(al):
			for j, b in enumerate(al):
				if (i == 0 and j == 0) or (i == 0 and j == len(al) - 1) or (i == len(al) - 1 and j == 0):
					continue
				for dy in range(-2, 3):
					for dx in range(-2, 3):
						self.set_fn(a + dx, b + dy, max(abs(dx), abs(dy)) != 1)
		self.draw_format(ecl, mask)
		if self.ver >= 7:
			rem = self.ver
			for _i in range(12):
				rem = (rem << 1) ^ ((rem >> 11) * 0x1F25)
			bits = self.ver << 12 | rem
			for i in range(18):
				bit = (bits >> i) & 1
				a, b = n - 11 + i % 3, i // 3
				self.set_fn(a, b, bit)
				self.set_fn(b, a, bit)

	def draw_format(self, ecl, mask):
		n = self.size
		data = FORMAT_BITS[ecl] << 3 | mask
		rem = data
		for _i in range(10):
			rem = (rem << 1) ^ ((rem >> 9) * 0x537)
		bits = (data << 10 | rem) ^ 0x5412
		g = lambda i: (bits >> i) & 1
		for i in range(6):
			self.set_fn(8, i, g(i))
		self.set_fn(8, 7, g(6))
		self.set_fn(8, 8, g(7))
		self.set_fn(7, 8, g(8))
		for i in range(9, 15):
			self.set_fn(14 - i, 8, g(i))
		for i in range(8):
			self.set_fn(n - 1 - i, 8, g(i))
		for i in range(8, 15):
			self.set_fn(8, n - 15 + i, g(i))
		self.set_fn(8, n - 8, True)

	def draw_codewords(self, cw):
		n = self.size
		i = 0
		total = len(cw) * 8
		right = n - 1
		while right >= 1:
			if right == 6:
				right = 5
			for vert in range(n):
				for j in range(2):
					x = right - j
					upward = ((right + 1) & 2) == 0
					y = (n - 1 - vert) if upward else vert
					if not self.fn[y][x] and i < total:
						self.m[y][x] = bool((cw[i >> 3] >> (7 - (i & 7))) & 1)
						i += 1
			right -= 2

	def apply_mask(self, mask):
		f = [lambda x, y: (x + y) % 2 == 0, lambda x, y: y % 2 == 0, lambda x, y: x % 3 == 0,
			lambda x, y: (x + y) % 3 == 0, lambda x, y: (x // 3 + y // 2) % 2 == 0,
			lambda x, y: x * y % 2 + x * y % 3 == 0, lambda x, y: (x * y % 2 + x * y % 3) % 2 == 0,
			lambda x, y: ((x + y) % 2 + x * y % 3) % 2 == 0][mask]
		for y in range(self.size):
			for x in range(self.size):
				if not self.fn[y][x] and f(x, y):
					self.m[y][x] = not self.m[y][x]

	def penalty(self):
		n, m, p = self.size, self.m, 0
		for lines in (m, [list(c) for c in zip(*m)]):
			for row in lines:
				run, prev = 0, None
				for v in row:
					if v == prev:
						run += 1
						if run == 5:
							p += 3
						elif run > 5:
							p += 1
					else:
						run, prev = 1, v
				s = "".join("1" if v else "0" for v in row)
				p += 40 * (s.count("10111010000") + s.count("00001011101"))
		for y in range(n - 1):
			for x in range(n - 1):
				c = m[y][x]
				if c == m[y][x + 1] == m[y + 1][x] == m[y + 1][x + 1]:
					p += 3
		dark = sum(sum(1 for v in r if v) for r in m)
		k = abs(dark * 20 - n * n * 10) // (n * n)
		p += k * 10
		return p


def encode(text, ecl="M"):
	"""Returns a square list of lists of booleans (True = dark), without the quiet zone."""
	payload = text.encode("utf-8") if not isinstance(text, bytes) else text
	for lvl in ([ecl, "L"] if ecl != "L" else ["L"]):
		for ver in range(1, 11):
			need = 4 + (8 if ver < 10 else 16) + 8 * len(payload)
			if need <= _data_capacity(ver, lvl) * 8:
				data = _encode_data(payload, ver, lvl)
				cw = _interleave(data, ver, lvl)
				best = None
				for mask in range(8):
					q = QR(ver)
					q.draw_function(lvl, mask)
					q.draw_codewords(cw)
					q.apply_mask(mask)
					pen = q.penalty()
					if best is None or pen < best[0]:
						best = (pen, q)
				return best[1].m
	raise ValueError("text too long for a QR code")


def png(matrix, scale=8, border=4, dark=(16, 20, 40), light=(255, 255, 255)):
	"""PNG bytes (RGB) for a QR matrix."""
	n = len(matrix)
	w = (n + 2 * border) * scale
	rows = []
	for y in range(w):
		my = y // scale - border
		line = bytearray(b"\x00")
		for x in range(w):
			mx = x // scale - border
			on = 0 <= mx < n and 0 <= my < n and matrix[my][mx]
			line += bytearray(dark if on else light)
		rows.append(bytes(line))
	raw = zlib.compress(b"".join(rows), 9)

	def chunk(tag, data):
		c = struct.pack(">I", len(data)) + tag + data
		return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
	return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, w, 8, 2, 0, 0, 0)) +
		chunk(b"IDAT", raw) + chunk(b"IEND", b""))


def save_png(text, path, size_px=300, **kw):
	m = encode(text)
	scale = max(2, size_px // (len(m) + 8))
	with open(path, "wb") as f:
		f.write(png(m, scale=scale, **kw))
	return path
