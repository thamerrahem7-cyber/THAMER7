# -*- coding: utf-8 -*-
"""Arabic / English interface strings."""
LANG = ["ar"]

S = {
	"app": (u"THAMER 7", u"THAMER 7"),
	"tagline": (u"مدير القنوات الذكي", u"Smart channel manager"),
	"health": (u"صحة القائمة", u"List health"),
	"loading": (u"جارٍ تجهيز قنواتك...", u"Preparing your channels..."),
	"skip_hint": (u"اضغط OK للتخطي", u"Press OK to skip"),
	"s_intro": (u"شاشة البداية المتحركة", u"Animated intro"),
	"health_short": (u"الصحة", u"Health"),
	"channels": (u"قناة", u"channels"),
	"broken": (u"معطلة", u"broken"),
	"dead": (u"متوقفة", u"dead"),
	"dups": (u"مكررة", u"duplicates"),
	"healthy": (u"قائمتك سليمة بنسبة %d%%", u"Your list is %d%% healthy"),
	# dashboard cards
	"c_repair": (u"الإصلاح", u"Repair"),
	"c_repair_s": (u"اكتشاف وإصلاح القنوات المنتقلة", u"Find and fix moved channels"),
	"c_sort": (u"الترتيب الذكي", u"Smart sort"),
	"c_sort_s": (u"رتّب حسب القمر أو الدولة أو النوع", u"By satellite, country or type"),
	"c_locks": (u"تثبيت القنوات", u"Lock channels"),
	"c_locks_s": (u"قنوات لا يتغير رقمها أبداً", u"Channels that never move"),
	"c_clean": (u"التنظيف", u"Clean up"),
	"c_clean_s": (u"المتوقفة والمكررة وترقية HD", u"Dead, duplicates, HD upgrades"),
	"c_signal": (u"الإشارة والطبق", u"Signal & dish"),
	"c_signal_s": (u"كشف انحراف الطبق وضعف LNB", u"Dish drift & LNB check"),
	"c_smart": (u"الذكاء", u"Smart"),
	"c_smart_s": (u"الآن لك، المواسم، حدث اليوم", u"For you, seasons, today's events"),
	"c_history": (u"السجل والتراجع", u"History & undo"),
	"c_history_s": (u"كل تغيير محفوظ ويمكن التراجع عنه", u"Every change can be undone"),
	"c_settings": (u"الإعدادات", u"Settings"),
	"c_settings_s": (u"المجتمع، الويب، المزامنة", u"Community, web, sync"),
	# keys
	"k_back": (u"رجوع", u"Back"),
	"k_apply": (u"تطبيق", u"Apply"),
	"k_scan": (u"بحث الأقمار", u"Scan"),
	"k_community": (u"المجتمع", u"Community"),
	"k_preview": (u"معاينة", u"Preview"),
	"k_bouquet": (u"المفضلة", u"Bouquet"),
	"k_type": (u"اكتب أمراً", u"Type command"),
	"k_toggle": (u"تحديد", u"Toggle"),
	"k_all": (u"تحديد الكل", u"Select all"),
	"k_undo": (u"تراجع", u"Undo"),
	"k_refresh": (u"تحديث", u"Refresh"),
	"k_save": (u"حفظ", u"Save"),
	"k_lock": (u"تثبيت", u"Lock"),
	"k_tab": (u"القسم التالي", u"Next tab"),
	"k_fix": (u"تنفيذ", u"Fix"),
	"k_pull": (u"سحب من جهاز", u"Pull from box"),
	"k_up": (u"للأعلى", u"Up"),
	"k_down": (u"للأسفل", u"Down"),
	"order_hint": (u"OK = نقل إلى الأول   ·   الأصفر/الأزرق = تحريك", u"OK = move to first   ·   yellow/blue = move"),
	"saved": (u"تم الحفظ", u"Saved"),
	# repair
	"repair_title": (u"الإصلاح الشامل", u"Full repair"),
	"repair_none": (u"لا توجد قنوات معطلة في المفضلة. كل شيء يعمل.", u"No broken channels. Everything works."),
	"repair_found": (u"وُجدت %d قناة معطلة، منها %d جاهزة للإصلاح التلقائي", u"%d broken channels, %d ready for auto-fix"),
	"repair_done": (u"تم إصلاح %d قناة\nالمفضلة: %d   الصور: %d   الدليل: %d   المؤقتات: %d",
		u"Fixed %d channels\nBouquets: %d   Picons: %d   EPG: %d   Timers: %d"),
	"repair_scan_q": (u"سيُحفظ وضع القنوات الحالي ثم تُفتح شاشة البحث. بعد انتهاء البحث ارجع وسيكتشف البلجن القنوات المنتقلة. متابعة؟",
		u"Your current channels will be saved, then the scan screen opens. When it finishes, come back and THAMER 7 will find moved channels. Continue?"),
	"repair_nosel": (u"لم تحدد أي قناة", u"Nothing selected"),
	"conf": (u"ثقة", u"conf."),
	"was": (u"كانت: %s", u"was: %s"),
	"new_badge": (u"جديدة", u"New"),
	"understood": (u"فهمت أمرك هكذا", u"Here is what I understood"),
	"from_scan": (u"من البحث", u"from scan"),
	"from_comm": (u"من المجتمع", u"from community"),
	"not_found": (u"لم يُعثر على بديل", u"No replacement found"),
	"low_conf": (u"تطابق ضعيف - تحقق", u"Weak match - check"),
	# sort
	"sort_title": (u"الترتيب الذكي", u"Smart sort"),
	"sort_pick": (u"اختر طريقة الترتيب", u"Choose a sort style"),
	"sort_preview": (u"معاينة التغييرات", u"Preview changes"),
	"sort_moved": (u"%d قناة ستتحرك، %d فاصل جديد، %d مثبتة لن تتحرك", u"%d will move, %d new headers, %d locked stay put"),
	"sort_nochange": (u"الترتيب الحالي مطابق، لا تغيير", u"Already in this order"),
	"sort_done": (u"تم الترتيب بنجاح", u"Sorted successfully"),
	"sort_cmd": (u"اكتب كيف تريد الترتيب، مثلاً: العراقية أولاً ثم الرياضة", u"Describe the order, e.g. sports first then Iraq"),
	"sort_cmd_bad": (u"لم أفهم الأمر. جرّب: الرياضة أولاً ثم العراقية", u"Didn't understand. Try: sports first then Iraq"),
	"sort_country": (u"ترتيب الدول", u"Country order"),
	"custom": (u"أمر مكتوب", u"Typed command"),
	"moved_from_to": (u"من المكان %d إلى %d", u"from position %d to %d"),
	"hidden_n": (u"%d قناة نُقلت إلى قائمة المخفية", u"%d channels moved to Hidden bouquet"),
	# locks
	"locks_title": (u"تثبيت القنوات", u"Lock channels"),
	"locked": (u"مثبتة", u"Locked"),
	"locks_hint": (u"القنوات المثبتة تبقى في رقمها مهما رتبت", u"Locked channels keep their number when sorting"),
	# cleanup
	"clean_title": (u"التنظيف", u"Clean up"),
	"t_dead": (u"المتوقفة", u"Dead"),
	"t_dups": (u"المكررة", u"Duplicates"),
	"t_hd": (u"ترقية HD", u"HD upgrade"),
	"t_new": (u"قنوات جديدة", u"New channels"),
	"t_unstable": (u"غير مستقرة", u"Unstable"),
	"empty": (u"لا شيء هنا، ممتاز", u"Nothing here - great"),
	"last_ok": (u"آخر عمل: %s", u"Last worked: %s"),
	"never": (u"غير معروف", u"unknown"),
	"missing": (u"غير موجودة في الجهاز", u"Missing from receiver"),
	"keep": (u"الإبقاء على: %s", u"Keep: %s"),
	"remove_q": (u"حذف %s من المفضلة؟", u"Remove %s from the bouquet?"),
	"replace_q": (u"استبدال %s بـ %s؟", u"Replace %s with %s?"),
	"add_q": (u"إضافة %s إلى المفضلة؟", u"Add %s to the bouquet?"),
	"moves_n": (u"انتقلت %d مرات هذا العام", u"Moved %d times this year"),
	# signal
	"signal_title": (u"الإشارة والطبق", u"Signal & dish"),
	"sig_ok": (u"الإشارة مستقرة", u"Signal stable"),
	"sig_dish": (u"يبدو أن الطبق انحرف عن اتجاهه", u"The dish seems to have moved"),
	"sig_lnb": (u"انخفاض على كل الأقمار: غالباً LNB أو الكابل", u"Drop on all satellites: likely LNB or cable"),
	"sig_partial": (u"انخفاض في بعض الترددات", u"Drop on some transponders"),
	"sig_weather": (u"انخفاضات قصيرة متكررة: طقس (مطر/غيوم)", u"Short repeated dips: weather"),
	"sig_empty": (u"لا توجد قياسات بعد. شاهد بعض القنوات وسيبدأ البلجن بالقياس تلقائياً.",
		u"No measurements yet. Watch some channels and THAMER 7 will start measuring."),
	"avg_db": (u"المعدل %.1f dB", u"avg %.1f dB"),
	"change_db": (u"تغير %+.1f dB خلال 30 يوماً", u"%+.1f dB over 30 days"),
	# smart
	"smart_title": (u"الذكاء", u"Smart"),
	"now_for_you": (u"الآن لك", u"Now for you"),
	"now_built": (u"تم تحديث قائمة \"الآن لك\" (%d قناة)", u"\"Now for you\" updated (%d channels)"),
	"season_on": (u"الموسم الحالي: %s، قنوات %s في الأعلى", u"Season: %s, %s on top"),
	"season_off": (u"لا يوجد موسم نشط", u"No active season"),
	"events_today": (u"حدث اليوم", u"Today's events"),
	"no_events": (u"لا توجد أحداث مهمة في الدليل خلال الساعات القادمة", u"No big events in the EPG soon"),
	"live": (u"مباشر", u"LIVE"),
	"peak": (u"ذروة مشاهدتك الساعة %02d:00", u"Your peak hour is %02d:00"),
	"top_ch": (u"الأكثر مشاهدة", u"Most watched"),
	"hours": (u"%.1f ساعة", u"%.1f h"),
	"langs_learned": (u"لغات صوت تعلّمها البلجن: %d قناة", u"Audio languages learned: %d channels"),
	# history
	"history_title": (u"السجل والتراجع", u"History & undo"),
	"undo_q": (u"إرجاع القنوات كما كانت قبل:\n%s\n%s", u"Restore channels as they were before:\n%s\n%s"),
	"undo_done": (u"تم التراجع بنجاح", u"Undo complete"),
	"no_history": (u"لا يوجد سجل بعد", u"No history yet"),
	# settings
	"settings_title": (u"الإعدادات", u"Settings"),
	"s_lang": (u"لغة الواجهة", u"Interface language"),
	"s_auto_fix": (u"إصلاح تلقائي للتطابق المؤكد", u"Auto-fix confident matches"),
	"s_check": (u"فحص القنوات كل", u"Check channels every"),
	"s_standby": (u"فحص المفضلة وقت الاستاندباي", u"Probe favourites in standby"),
	"s_notify": (u"تنبيهات القنوات الجديدة", u"New channel alerts"),
	"s_countries": (u"دولك المفضلة (للتنبيهات والترتيب)", u"Your countries (alerts & sorting)"),
	"s_comm_url": (u"رابط قاعدة بيانات المجتمع", u"Community database URL"),
	"s_report": (u"مشاركة اكتشافات الترددات (مجهولة الهوية)", u"Share frequency findings (anonymous)"),
	"s_report_url": (u"رابط استقبال البلاغات", u"Report endpoint URL"),
	"s_now": (u"قائمة \"الآن لك\"", u"\"Now for you\" bouquet"),
	"s_season": (u"الأوضاع الموسمية (رمضان والبطولات)", u"Seasonal modes (Ramadan, tournaments)"),
	"s_events": (u"تثبيت حدث اليوم أعلى القائمة", u"Pin today's events"),
	"s_web": (u"لوحة التحكم من الهاتف", u"Phone control panel"),
	"s_port": (u"منفذ لوحة التحكم", u"Panel port"),
	"s_anim": (u"الحركات والانتقالات", u"Animations"),
	"s_keep": (u"عدد النسخ الاحتياطية", u"Snapshots to keep"),
	"s_peer": (u"عنوان الجهاز الآخر للمزامنة", u"Other receiver address"),
	"s_peer_pin": (u"رمز الجهاز الآخر", u"Other receiver PIN"),
	"web_info": (u"افتح من هاتفك:  http://%s:%d   الرمز: %s", u"Open on your phone:  http://%s:%d   PIN: %s"),
	"pull_done": (u"تمت المزامنة: %d ملف", u"Synced: %d files"),
	"pull_fail": (u"فشلت المزامنة: %s", u"Sync failed: %s"),
	"comm_status": (u"قاعدة المجتمع: %d قناة، آخر تحديث %s", u"Community DB: %d channels, updated %s"),
	"comm_none": (u"قاعدة المجتمع غير محمّلة", u"Community DB not loaded"),
	# notifications
	"n_new": (u"THAMER 7: ظهرت قناة جديدة: %s (%s)\nافتح التنظيف لإضافتها", u"THAMER 7: new channel: %s (%s)\nOpen Clean up to add it"),
	"n_broken": (u"THAMER 7: %d قناة في مفضلتك تحتاج إصلاحاً", u"THAMER 7: %d favourite channels need repair"),
	"n_autofixed": (u"THAMER 7: أُصلحت %d قناة تلقائياً", u"THAMER 7: %d channels fixed automatically"),
	"n_dish": (u"THAMER 7: %s", u"THAMER 7: %s"),
	"working": (u"جارٍ العمل...", u"Working..."),
	"error": (u"حدث خطأ: %s", u"Error: %s"),
	"yes": (u"نعم", u"Yes"),
	"no": (u"لا", u"No"),
	"other": (u"أخرى", u"Other"),
}


def set_lang(code):
	LANG[0] = "ar" if (code or "").startswith("ar") else "en"


def lang():
	return LANG[0]


def _(key, *args):
	v = S.get(key)
	if v is None:
		return key
	txt = v[0] if LANG[0] == "ar" else v[1]
	if args:
		try:
			return txt % args
		except (TypeError, ValueError):
			return txt
	return txt
