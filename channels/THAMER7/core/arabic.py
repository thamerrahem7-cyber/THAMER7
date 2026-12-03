# -*- coding: utf-8 -*-
"""Arabic-aware channel name normalisation and fuzzy matching."""
import re
from difflib import SequenceMatcher

try:
	from functools import lru_cache
except ImportError:  # python 2
	def lru_cache(maxsize=None):
		def deco(fn):
			cache = {}

			def inner(*a):
				if a not in cache:
					if len(cache) > 60000:
						cache.clear()
					cache[a] = fn(*a)
				return cache[a]
			return inner
		return deco

TASHKEEL = re.compile(u"[ؐ-ًؚ-ٰٟۖ-ۭـ]")
LETTERS = {
	u"أ": u"ا", u"إ": u"ا", u"آ": u"ا", u"ٱ": u"ا", u"ة": u"ه", u"ى": u"ي", u"ئ": u"ي",
	u"ؤ": u"و", u"ک": u"ك", u"ی": u"ي", u"ڤ": u"ف", u"ۀ": u"ه",
}
DIGITS = {}
for _i in range(10):
	DIGITS[0x0660 + _i] = u"%d" % _i
	DIGITS[0x06F0 + _i] = u"%d" % _i

NOISE = set(u"""hd fhd uhd sd 4k 8k hevc h265 h264 tv channel ch live hq backup test
قناه قناة تي في اتش دي فضائيه فضائية الفضائيه الفضائية""".split())

HD_RX = re.compile(r"(?:^|[\s\-_(\[])(hd|fhd|uhd|4k|hevc|h265)(?:$|[\s\-_)\]])", re.I)

TRANSLIT = {
	u"ا": "a", u"ب": "b", u"ت": "t", u"ث": "th", u"ج": "j", u"ح": "h", u"خ": "kh", u"د": "d",
	u"ذ": "dh", u"ر": "r", u"ز": "z", u"س": "s", u"ش": "sh", u"ص": "s", u"ض": "d", u"ط": "t",
	u"ظ": "z", u"ع": "a", u"غ": "gh", u"ف": "f", u"ق": "q", u"ك": "k", u"ل": "l", u"م": "m",
	u"ن": "n", u"ه": "h", u"و": "w", u"ي": "y", u"ء": "", u"پ": "p", u"چ": "ch", u"ژ": "zh",
	u"گ": "g", u"ڕ": "r", u"ڵ": "l", u"ۆ": "o", u"ێ": "e", u"ە": "a",
}
DIGRAPHS = [("sh", "s"), ("ch", "s"), ("th", "t"), ("dh", "d"), ("kh", "h"), ("gh", "g"),
	("ph", "f"), ("ck", "k"), ("ou", "w"), ("ee", "i"), ("oo", "u")]
SINGLE = {"q": "k", "c": "k", "x": "ks", "v": "f", "p": "b", "j": "g", "z": "s"}
VOWELS = set("aeiouyw")

KURDISH = re.compile(u"[ڕڵۆێەڤ]")
PERSIAN = re.compile(u"[پچژگ]")
ARABIC = re.compile(u"[؀-ۿ]")
TURKISH = re.compile(u"[şğıİŞĞ]")


def _u(s):
	if s is None:
		return u""
	if isinstance(s, bytes):
		return s.decode("utf-8", "replace")
	return s


def strip_control(s):
	return re.sub(u"[\u0080-\u009f­​-‏‪-‮]", u"", _u(s))


@lru_cache(maxsize=60000)
def is_hd(name):
	n = strip_control(name)
	return bool(HD_RX.search(" " + n + " ")) or u"اتش دي" in n


@lru_cache(maxsize=60000)
def normalize(name):
	s = strip_control(name).lower().translate(DIGITS)
	s = TASHKEEL.sub(u"", s)
	s = u"".join(LETTERS.get(c, c) for c in s)
	s = re.sub(r"(\d)\s*\+\s*(\d)", r"\1plus\2", s)
	s = re.sub(u"[^\\w+]+", u" ", s, flags=re.U).replace(u"_", u" ")
	words = [w for w in s.split() if w not in NOISE]
	return u" ".join(words)


def digits_of(norm):
	return tuple(re.findall(r"\d+", norm))


def transliterate(s):
	return u"".join(TRANSLIT.get(c, c) for c in s)


@lru_cache(maxsize=60000)
def skeleton(name):
	"""Consonant skeleton that survives Arabic<->Latin spelling differences."""
	s = transliterate(normalize(name))
	s = re.sub(r"\d+", " ", s)
	out = []
	for w in s.split():
		if w in ("al", "el", "ad", "as", "an", "ar", "at", "ash"):
			continue
		if len(w) > 3 and (w.startswith("al") or w.startswith("el")):
			w = w[2:]
		for a, b in DIGRAPHS:
			w = w.replace(a, b)
		w = "".join(SINGLE.get(c, c) for c in w)
		if len(w) > 2 and w.endswith("h"):
			w = w[:-1]
		core = "".join(c for c in w if c not in VOWELS and c.isalpha())
		core = re.sub(r"(.)\1+", r"\1", core)
		out.append(core)
	return "".join(out)


def similarity(a, b):
	na, nb = normalize(a), normalize(b)
	if not na or not nb:
		return 0.0
	if na == nb:
		return 1.0
	s1 = SequenceMatcher(None, na.replace(" ", ""), nb.replace(" ", "")).ratio()
	ka, kb = skeleton(a), skeleton(b)
	s2 = 0.0
	if len(ka) >= 2 and len(kb) >= 2:
		s2 = 0.93 if ka == kb else SequenceMatcher(None, ka, kb).ratio() * 0.9
	score = max(s1, s2)
	if digits_of(na) != digits_of(nb):
		score *= 0.4
	return score


def detect_lang(name):
	n = _u(name)
	low = n.lower()
	if KURDISH.search(n) or any(k in low for k in ("kurd", "rudaw", "kurdsat", "zagros", "waar", "gali kurdistan")):
		return "ku"
	if PERSIAN.search(n):
		return "fa"
	if ARABIC.search(n):
		return "ar"
	if TURKISH.search(n):
		return "tr"
	return None
