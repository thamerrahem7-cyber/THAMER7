# -*- coding: utf-8 -*-
"""Turn a typed sentence (Arabic or English) into a sort recipe.

Examples:
  ضع القنوات العراقية أولا ثم الرياضة ثم السعودية
  رتب حسب القمر ثم النوع
  الرياضة أولاً واخف التسوق
  sports first then iraq then news, hide shopping
"""
import re

from .arabic import normalize
from .classifier import COUNTRIES, CATEGORIES

COUNTRY_WORDS = {}
for _code, _ar, _en, _kw in COUNTRIES:
	for w in [_ar, _en, _en.lower()] + _kw.split()[:4]:
		COUNTRY_WORDS[normalize(w)] = _code
COUNTRY_WORDS.update({normalize(u"العراقيه"): "IQ", normalize(u"العراقية"): "IQ", normalize(u"عراقي"): "IQ",
	normalize(u"عراقيه"): "IQ", normalize(u"السعوديه"): "SA", normalize(u"سعودي"): "SA",
	normalize(u"المصريه"): "EG", normalize(u"مصري"): "EG", normalize(u"الاماراتيه"): "AE",
	normalize(u"اماراتي"): "AE", normalize(u"الكويتيه"): "KW", normalize(u"القطريه"): "QA",
	normalize(u"الاردنيه"): "JO", normalize(u"السوريه"): "SY", normalize(u"اللبنانيه"): "LB",
	normalize(u"التركيه"): "TR", normalize(u"الكرديه"): "IQ", "saudi": "SA", "emirates": "AE",
	"iraqi": "IQ", "egyptian": "EG"})

CATEGORY_WORDS = {}
for _code, _ar, _en in CATEGORIES:
	CATEGORY_WORDS[normalize(_ar)] = _code
	CATEGORY_WORDS[_en.lower()] = _code
CATEGORY_WORDS.update(dict((normalize(k), v) for k, v in {
	u"الرياضه": "sports", u"الرياضة": "sports", u"رياضيه": "sports", u"الرياضيه": "sports", u"sport": "sports",
	u"الاخبار": "news", u"الأخبار": "news", u"اخباريه": "news", u"الاخباريه": "news",
	u"العامه": "general", u"المسلسلات": "series", u"الدراما": "series", u"drama": "series",
	u"الافلام": "movies", u"الأفلام": "movies", u"السينما": "movies", u"film": "movies", u"movie": "movies",
	u"الاطفال": "kids", u"الأطفال": "kids", u"كرتون": "kids", u"cartoon": "kids", u"children": "kids",
	u"الوثائقيه": "documentary", u"وثائقي": "documentary", u"الموسيقى": "music", u"الاغاني": "music",
	u"اغاني": "music", u"songs": "music", u"الدينيه": "religious", u"دينيه": "religious", u"religion": "religious",
	u"islamic": "religious", u"الطبخ": "cooking", u"التسوق": "shopping", u"الاذاعات": "radio",
}.items()))

LANG_WORDS = {normalize(u"الكرديه"): "ku", normalize(u"كردي"): "ku", "kurdish": "ku",
	normalize(u"التركمانيه"): "tk", "turkmen": "tk", normalize(u"الانجليزيه"): "en", "english": "en"}

LEVEL_WORDS = {normalize(u"القمر"): "sat", normalize(u"الاقمار"): "sat", "satellite": "sat", "sat": "sat",
	normalize(u"الدوله"): "country", normalize(u"الدول"): "country", "country": "country",
	normalize(u"النوع"): "category", normalize(u"الفئه"): "category", normalize(u"التصنيف"): "category",
	"category": "category", "type": "category", normalize(u"اللغه"): "lang", "language": "lang"}

HIDE = [normalize(w) for w in (u"اخف", u"اخفي", u"اخفاء", u"احذف", u"ازل", u"شيل", u"hide", u"remove")]
LAST = [normalize(w) for w in (u"اخيرا", u"اخر", u"بالاخر", u"بالنهايه", u"last", u"end", u"bottom")]
BY = [normalize(w) for w in (u"حسب", u"by")]
POPULAR = [normalize(w) for w in (u"الاكثر مشاهده", u"most watched", u"popular", u"مشاهده")]
SPLIT = re.compile(u"\\s*(?:,|،|;|\\.|\\bثم\\b|\\bبعدها\\b|\\bبعده\\b|\\bthen\\b|\\band\\b)\\s*", re.U | re.I)


def _lookup(word):
	if word in COUNTRY_WORDS:
		return ("country", COUNTRY_WORDS[word])
	if word in CATEGORY_WORDS:
		return ("category", CATEGORY_WORDS[word])
	if word in LANG_WORDS:
		return ("lang", LANG_WORDS[word])
	if word.startswith(u"و") and len(word) > 2:
		return _lookup(word[1:])
	if word.startswith(u"ال") is False and (u"ال" + word) in CATEGORY_WORDS:
		return ("category", CATEGORY_WORDS[u"ال" + word])
	return None


def parse(text):
	"""Returns (recipe dict or None, summary tokens list, unknown words list)."""
	norm = normalize(text)
	if not norm:
		return None, [], []
	recipe = {"markers": "top"}
	if any(p in norm for p in POPULAR):
		return {"preset": "popular"}, [("popular", None)], []
	words = norm.split()
	if any(w in BY for w in words):
		levels = []
		for w in words:
			lv = LEVEL_WORDS.get(w)
			if lv and lv not in levels:
				levels.append(lv)
		if levels:
			recipe["levels"] = levels
			recipe["markers"] = "all" if len(levels) > 1 else "top"
			return recipe, [("levels", levels)], []
	sections, tail, hide, unknown = [], [], [], []
	for raw in SPLIT.split(text):
		chunk = normalize(raw or u"")
		if not chunk:
			continue
		cw = chunk.split()
		is_hide = any(w in HIDE for w in cw)
		is_last = any(w in LAST for w in cw)
		found = []
		for w in cw:
			hit = _lookup(w)
			if hit:
				found.append(hit)
			elif len(w) > 2 and w not in HIDE and w not in LAST and w not in BY:
				unknown.append(w)
		for field, val in found:
			if is_hide and field == "category":
				hide.append(val)
			elif is_last:
				tail.append({field: val})
			else:
				sec = {field: val}
				if sec not in sections:
					sections.append(sec)
	if not sections and not tail and not hide:
		return None, [], unknown
	recipe["sections"] = sections + [{"rest": True, "levels": ["category"]}] + tail
	if hide:
		recipe["hide"] = hide
	countries = [s["country"] for s in sections if "country" in s]
	if countries:
		recipe["country_order"] = countries
	summary = [("section", s) for s in sections] + [("last", t) for t in tail] + [("hide", h) for h in hide]
	noise = set(normalize(w) for w in (u"ضع", u"رتب", u"خلي", u"اجعل", u"القنوات", u"قنوات", u"اولا", u"اول",
		u"في", u"البدايه", u"put", u"first", u"channels", u"sort", u"top", u"the", u"then", u"ثم", u"على", u"من"))
	unknown = [w for w in unknown if w not in noise]
	return recipe, summary, unknown


def describe(summary, lang="ar"):
	from .classifier import category_label, country_label, lang_label
	out = []
	for kind, v in summary:
		if kind == "popular":
			out.append(u"الأكثر مشاهدة أولاً" if lang == "ar" else "Most watched first")
		elif kind == "levels":
			names = {"sat": (u"القمر", "satellite"), "country": (u"الدولة", "country"),
				"category": (u"النوع", "type"), "lang": (u"اللغة", "language")}
			parts = [names.get(x, (x, x))[0 if lang == "ar" else 1] for x in v]
			out.append((u"ترتيب حسب " if lang == "ar" else "Sort by ") + (u" ثم " if lang == "ar" else " then ").join(parts))
		else:
			field, val = list(v.items())[0] if isinstance(v, dict) else ("category", v)
			label = {"category": category_label, "country": country_label, "lang": lang_label}[field](val, lang)
			if kind == "hide":
				out.append((u"إخفاء: " if lang == "ar" else "Hide: ") + label)
			elif kind == "last":
				out.append((u"في النهاية: " if lang == "ar" else "At the end: ") + label)
			else:
				out.append(label)
	return out
