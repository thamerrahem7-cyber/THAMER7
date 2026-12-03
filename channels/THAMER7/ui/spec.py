# -*- coding: utf-8 -*-
"""Design sizes and icon sets shared by the skins and the asset generator (design units = FHD pixels)."""

CW, CH = 410, 255          # dashboard card
RING = 150                 # health ring
TILE_BIG = 92              # dashboard card icon tile
TILE_HDR = 72              # screen header icon tile
TILE_ROW = 58              # list row icon tile
TILE_CHIP = 40             # stat chip icon
BADGE = (200, 46)          # rounded badge pill in rows
ROW_H = 100                # list row height
CFG_H = 58                 # settings row height
CHIP = (250, 64)

# dashboard cards: (id, glyph, colour)
CARDS = [
	("repair", "wrench", "red"),
	("sort", "sort", "violet"),
	("locks", "lock", "gold"),
	("clean", "sparkle", "teal"),
	("signal", "dish", "blue"),
	("smart", "bulb", "pink"),
	("services", "star", "green"),
	("settings", "gear", "grey"),
]

# big / header tiles
CARD_TILES = [(g, c) for _i, g, c in CARDS] + [("flag", "teal"), ("sort", "teal"), ("globe", "teal"), ("list", "blue"),
	("shield", "green"), ("ball", "red"), ("child", "pink"), ("users", "violet"), ("share", "teal"), ("image", "blue"),
	("phone", "violet"), ("report", "gold"), ("check", "green"), ("clock", "green"), ("lock", "gold"), ("save", "green")]

# list row icons (soft tiles)
ROW_ICONS = [
	("dish", "green"), ("dish", "gold"), ("dish", "red"), ("dish", "grey"), ("dish", "teal"), ("x", "red"),
	("sat", "violet"), ("globe", "teal"), ("fire", "red"), ("sparkle", "pink"), ("list", "blue"), ("trend", "gold"),
	("star", "green"), ("chat", "orange"), ("flag", "grey"), ("flag", "teal"),
	("eye_off", "grey"), ("up", "green"), ("down", "gold"),
	("lock", "gold"), ("unlock", "grey"),
	("copy", "gold"), ("hd", "teal"), ("plus", "green"), ("trend", "orange"),
	("check", "green"), ("dish", "blue"), ("warn", "gold"), ("warn", "red"), ("chart", "teal"), ("chart", "red"),
	("chart", "blue"), ("chart", "green"), ("chart", "gold"), ("chart", "grey"),
	("list", "blue"), ("globe", "blue"), ("tv", "pink"), ("star", "orange"), ("live", "red"), ("down", "gold"),
	("moon", "pink"), ("calendar", "pink"), ("live", "red"), ("clock", "teal"), ("clock", "grey"), ("tv", "violet"),
	("star", "gold"), ("wrench", "violet"), ("sort", "teal"), ("undo", "gold"), ("sync", "blue"), ("list", "violet"),
	("shield", "green"), ("ball", "red"), ("ball", "green"), ("ball", "gold"), ("child", "pink"), ("users", "violet"),
	("share", "teal"), ("image", "blue"), ("phone", "violet"), ("report", "gold"), ("qr", "teal"), ("save", "green"),
	("clock", "green"), ("lock", "gold"), ("check", "grey"), ("warn", "grey"), ("x", "grey"), ("plus", "teal"),
	("star", "violet"), ("trend", "teal"), ("hd", "gold"),
]

CHIP_ICONS = [("tv", "violet"), ("x", "red"), ("warn", "gold"), ("copy", "teal")]

RADIUS = {"picon_bg": 12, "panel": 30, "chip": 20, "infobar": 26, "cfgpanel": 26}
for _cid, _g, _c in CARDS:
	RADIUS["card_%s_r" % _c] = 30
	RADIUS["card_%s_l" % _c] = 30

GLASS = [("picon_bg", (108, 68), None, "tr"), ("panel", (1760, 170), None, "tr"), ("chip", CHIP, None, "tr"), ("infobar", (1760, 104), None, "tr"), ("cfgpanel", (1760, 650), None, "tr")]
for _cid, _g, _c in CARDS:
	GLASS.append(("card_%s_r" % _c, (CW, CH), _c, "tr"))
	GLASS.append(("card_%s_l" % _c, (CW, CH), _c, "tl"))

PULSE = [0.55, 0.7, 0.85, 1.0, 1.15, 1.3]

# ---------------------------------------------------------------- intro (splash)
SPLASH_CENTER = (960, 350)        # orbit / dish centre
SPLASH_RX, SPLASH_RY = 440, 128   # orbit ellipse
SPLASH_DISH = 200                 # dish emblem (glow pad 40 each side)
SPLASH_DISH_PAD = 40
SPLASH_WAVE = 600                 # wave sprite size
SPLASH_WAVE_FRAMES = 10
SPLASH_TILE_F, SPLASH_TILE_F_PAD = 86, 14
SPLASH_TILE_B = 56
SPLASH_LOGO_Y = 560               # top of the letter images
SPLASH_LOGO_SIZE = 150            # font size of the letters
SPLASH_BAR = (620, 10)
# orbiting channel categories: (glyph, colour)
SPLASH_ORBIT = [("ball", "red"), ("globe", "blue"), ("star", "gold"), ("film", "violet"),
	("note", "pink"), ("moon", "green"), ("tv", "teal"), ("dish", "orange")]

FLAG = (66, 44)      # flag in picker rows
FLAG_S = (36, 24)    # small flag next to a channel's details
PICON = (100, 60)    # channel logo slot in rows
