# -*- coding: utf-8 -*-
"""Smart channel classification: category, country and language."""
from .arabic import normalize, detect_lang, is_hd

# (code, arabic, english)
CATEGORIES = [
	("sports", u"رياضة", "Sports"),
	("news", u"أخبار", "News"),
	("general", u"عامة", "General"),
	("series", u"مسلسلات", "Series"),
	("movies", u"أفلام", "Movies"),
	("kids", u"أطفال", "Kids"),
	("documentary", u"وثائقية", "Documentary"),
	("music", u"موسيقى", "Music"),
	("religious", u"دينية", "Religious"),
	("cooking", u"طبخ", "Cooking"),
	("shopping", u"تسوق", "Shopping"),
	("radio", u"إذاعات", "Radio"),
]
CATEGORY_CODES = [c[0] for c in CATEGORIES]

# checked in this order: the first category that matches wins
CATEGORY_KEYWORDS = [
	("sports", u"sport sports spor رياضه رياضيه الرياضيه kass alkass ssc ad sport ad sports dubai racing "
		u"bein arryadia ryadia sharjah sport koora كاس الكاس مباريات ملاعب ksa sports yas abu dhabi sports "
		u"iraqia sport on sport time sport nile sport"),
	("kids", u"kids kid cartoon toyor طيور spacetoon سبيستون سبيس تون majid ماجد karameesh كراميش baraem براعم "
		u"jeem جيم mbc 3 mbc3 semsem سمسم atfal اطفال الاطفال cn arabia cartoon network nickelodeon nick "
		u"tiji cbeebies kidzone bein junior"),
	("religious", u"quran قران القران القرءان sunnah sunna سنه السنه iqraa اقرا makkah مكه madinah المدينه "
		u"islam اسلام الاسلاميه hussein حسين الحسين karbala kerbala كربلاء كربلا imam امام الامام majd المجد "
		u"resalah الرساله noor النور ahlulbayt اهل البيت thaqalayn الثقلين kawthar الكوثر forat الفرات "
		u"anwar الانوار zahra الزهراء sat7 aghapy اغابي ctv miracle coptic معجزه "
		u"wesal وصال safa صفا rahma الرحمه fajr الفجر huda الهدى"),
	("news", u"news اخبار الاخبار اخباريه الاخباريه ekhbariya akhbar jazeera الجزيره arabiya العربيه hadath "
		u"الحدث sky news سكاي نيوز bbc arabic france 24 فرانس rt arabic روسيا اليوم alhurra الحره cnn "
		u"al ghad الغد asharq الشرق trt arabi dw arabia mayadeen الميادين alalam العالم al araby العربي "
		u"mubasher مباشر euronews bloomberg cnbc"),
	("documentary", u"documentary وثائقي وثائقيه الوثائقيه wathaeqia national geographic nat geo natgeo "
		u"discovery history animal planet docu"),
	("cooking", u"fatafeat فتافيت cooking cook طبخ الطبخ مطبخ samira سميره food"),
	("music", u"music موسيقى aghani اغاني الاغاني mazzika مزيكا melody ميلودي clip كليب wanasah وناسه "
		u"mtv hits radio fm nogoum نجوم tarab طرب"),
	("series", u"drama دراما الدراما مسلسلات musalsalat mosalsalat series alwan الوان zee alwan mbc4 mbc 4 "
		u"mbc drama hekayat حكايات"),
	("movies", u"movie movies film films aflam افلام الافلام cinema سينما السينما mbc2 mbc 2 mbc max "
		u"mbc action action اكشن zee aflam rotana cinema osn"),
	("shopping", u"shop shopping تسوق citrus ruwad market"),
]

# code -> (arabic, english, keywords)
COUNTRIES = [
	("IQ", u"العراق", "Iraq", u"iraq iraqi iraqia عراق العراق العراقيه sharqiya الشرقيه sumaria السومريه "
		u"dijlah دجله baghdad بغداد بغداديه rasheed الرشيد ahd العهد afaq افاق hona baghdad karbala كربلاء "
		u"kerbala forat الفرات rudaw روداو kurdistan كردستان kurdsat zagros nrt al mosul الموصل najaf النجف "
		u"basra البصره anbar الانبار utv iraq sharqiya news turkmeneli imam hussein ahlulbayt thaqalayn "
		u"masar المسار aletejah الاتجاه nujaba النجباء beladi بلادي asia اسيا ishtar عشتار"),
	("SA", u"السعودية", "Saudi Arabia", u"saudi ksa sbc السعوديه سعوديه ekhbariya الاخباريه thikrayat ذكريات "
		u"rotana روتانا mbc ام بي سي arabiya العربيه hadath الحدث majd المجد iqraa اقرا makkah madinah "
		u"wesal resalah الرساله ksa sports ssc asharq الشرق"),
	("AE", u"الإمارات", "UAE", u"abu dhabi ابوظبي ابو ظبي dubai دبي sharjah الشارقه ajman عجمان sama dubai "
		u"سما دبي dafrah الظفره emarat الامارات uae sky news arabia yas ad sport noor dubai baynounah fujairah"),
	("EG", u"مصر", "Egypt", u"egypt masr misr مصر المصريه cbc نهار nahar on tv dmc الحياه hayah sada el balad "
		u"صدى البلد mehwar المحور nile النيل al kahera القاهره ten channel extra news قناه الشمس aghapy "
		u"ctv koshary ltc nogoum mazzika melody"),
	("KW", u"الكويت", "Kuwait", u"kuwait الكويت كويت al rai الراي alrai"),
	("QA", u"قطر", "Qatar", u"qatar قطر jazeera الجزيره alkass الكاس kass rayyan الريان al araby العربي beout "
		u"bein"),
	("BH", u"البحرين", "Bahrain", u"bahrain البحرين"),
	("OM", u"عُمان", "Oman", u"oman عمان"),
	("JO", u"الأردن", "Jordan", u"jordan الاردن اردن roya رؤيا mamlaka المملكه"),
	("SY", u"سوريا", "Syria", u"syria سوريا السوريه سما sama lana لنا"),
	("LB", u"لبنان", "Lebanon", u"lebanon لبنان lbc mtv lebanon الجديد jadeed otv nbn manar المنار tele liban "
		u"mayadeen الميادين"),
	("PS", u"فلسطين", "Palestine", u"palestine فلسطين aqsa الاقصى quds القدس maan"),
	("YE", u"اليمن", "Yemen", u"yemen اليمن saeeda السعيده suhail سهيل belqees بلقيس maseera المسيره"),
	("LY", u"ليبيا", "Libya", u"libya ليبيا الليبيه 218 wasat"),
	("TN", u"تونس", "Tunisia", u"tunisie tunisia تونس watania الوطنيه nessma نسمه hannibal حنبعل attessia"),
	("DZ", u"الجزائر", "Algeria", u"algerie algeria الجزائر ennahar النهار echorouk الشروق bilad البلاد "
		u"djazairia الجزائريه canal algerie"),
	("MA", u"المغرب", "Morocco", u"maroc morocco المغرب المغربيه 2m medi1 aoula الاولى arryadia tamazight"),
	("SD", u"السودان", "Sudan", u"sudan السودان blue nile"),
	("MR", u"موريتانيا", "Mauritania", u"mauritanie mauritania موريتانيا الموريتانيه mouritaniya chinguit شنقيط"),
	("SO", u"الصومال", "Somalia", u"somali somalia الصومال الصوماليه"),
	("TR", u"تركيا", "Turkey", u"turk trt turkiye türk kanal d atv"),
	("IR", u"إيران", "Iran", u"iran irib ایران alalam العالم kawthar الكوثر press tv"),
	("INT", u"دولية", "International", u"bbc cnn france 24 dw rt euronews bloomberg cnbc alhurra الحره "
		u"national geographic discovery"),
]
COUNTRY_CODES = [c[0] for c in COUNTRIES]




MULTI = [u"ad sport", u"ad sports", u"abu dhabi", u"sky news", u"bbc arabic", u"france 24", u"rt arabic",
	u"al ghad", u"dw arabia", u"al araby", u"national geographic", u"nat geo", u"animal planet",
	u"mbc 3", u"mbc 2", u"mbc 4", u"mbc max", u"mbc action", u"mbc drama", u"zee alwan", u"zee aflam",
	u"rotana cinema", u"cartoon network", u"cn arabia", u"bein junior", u"hona baghdad", u"utv iraq",
	u"imam hussein", u"sharqiya news", u"sama dubai", u"sky news arabia", u"on tv", u"sada el balad",
	u"al kahera", u"ten channel", u"extra news", u"al rai", u"mtv lebanon", u"tele liban", u"blue nile",
	u"canal algerie", u"press tv", u"ksa sports", u"al mosul", u"dubai racing", u"iraqia sport",
	u"on sport", u"time sport", u"nile sport", u"noor dubai", u"abu dhabi sports", u"اهل البيت",
	u"سكاي نيوز", u"روسيا اليوم", u"صدى البلد", u"قناه الشمس", u"ابو ظبي", u"سما دبي", u"ام بي سي",
	u"hekayat", u"gali kurdistan", u"mtv hits", u"show tv"]


def _phrases(text):
	norm = normalize(text)
	multi = sorted(set(normalize(m) for m in MULTI), key=lambda m: -len(m))  # longest phrase wins
	found = []
	for m in multi:
		if m and (u" " + m + u" ") in (u" " + norm + u" "):
			found.append(m)
			norm = (u" " + norm + u" ").replace(u" " + m + u" ", u" ").strip()
	for w in norm.split():
		if len(w) >= 2:
			found.append(w)
	return found


_CAT = [(c, _phrases(kw)) for c, kw in CATEGORY_KEYWORDS]
_CTRY = [(c, _phrases(kw)) for c, _a, _e, kw in COUNTRIES]


def _match(norm, phrases):
	padded = u" " + norm + u" "
	compact = norm.replace(u" ", u"")
	for p in phrases:
		if len(p) <= 3 or u" " in p:
			if (u" " + p + u" ") in padded or (u" " in p and p.replace(u" ", u"") in compact):
				return p
		elif p in norm:
			return p
	return None


def category_of(name, provider="", is_radio=False):
	if is_radio:
		return "radio"
	norm = normalize(name)
	for code, phrases in _CAT:
		if _match(norm, phrases):
			return code
	return "general"


def country_of(name, provider=""):
	norm = normalize(name)
	for code, phrases in _CTRY:
		if _match(norm, phrases):
			return code
	pn = normalize(provider)
	if pn:
		for code, phrases in _CTRY:
			if _match(pn, phrases):
				return code
	return None


def category_label(code, lang="ar"):
	for c, ar, en in CATEGORIES:
		if c == code:
			return ar if lang == "ar" else en
	return code


def country_label(code, lang="ar"):
	for c, ar, en, _k in COUNTRIES:
		if c == code:
			return ar if lang == "ar" else en
	return u"أخرى" if lang == "ar" else "Other"


LANG_LABELS = {"ar": (u"عربي", "Arabic"), "ku": (u"كردي", "Kurdish"), "tr": (u"تركي", "Turkish"),
	"fa": (u"فارسي", "Persian"), "en": (u"إنجليزي", "English"), "fr": (u"فرنسي", "French"),
	"tk": (u"تركماني", "Turkmen")}


def lang_label(code, lang="ar"):
	v = LANG_LABELS.get(code)
	if not v:
		return code or "?"
	return v[0] if lang == "ar" else v[1]


class Tags(object):
	__slots__ = ("category", "country", "lang", "hd", "radio")

	def __init__(self, category, country, lang, hd, radio):
		self.category, self.country, self.lang, self.hd, self.radio = category, country, lang, hd, radio

	def as_dict(self):
		return {"category": self.category, "country": self.country, "lang": self.lang, "hd": self.hd}


class Classifier(object):
	"""Combines community data, learned audio languages and keyword rules."""

	def __init__(self, community=None, learned_langs=None, overrides=None):
		self.community = community
		self.learned = learned_langs or {}
		self.overrides = overrides or {}
		self._cache = {}

	def classify(self, name, provider="", stype=1, key=None):
		ck = (name, provider, stype, key)
		if ck in self._cache:
			return self._cache[ck]
		radio = stype in (2, 10)
		cat = category_of(name, provider, radio)
		ctry = country_of(name, provider)
		lang = detect_lang(name)
		hd = is_hd(name) or stype in (0x11, 0x19, 0x1F, 0x20)
		if self.community is not None:
			ent = self.community.lookup(name)
			if ent:
				cat = ent.get("category") or cat
				ctry = ent.get("country") or ctry
				lang = ent.get("lang") or lang
		if key is not None:
			ks = key if isinstance(key, str) else ":".join("%x" % v for v in key)
			if ks in self.learned:
				lang = self.learned[ks]
			ov = self.overrides.get(ks)
			if ov:
				cat = ov.get("category", cat)
				ctry = ov.get("country", ctry)
		if lang is None and ctry in COUNTRY_CODES and ctry not in ("TR", "IR", "INT"):
			lang = "ar"
		t = Tags(cat, ctry, lang, hd, radio)
		self._cache[ck] = t
		return t
