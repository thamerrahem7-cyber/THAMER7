# -*- coding: utf-8 -*-
"""Mimics Enigma2/FriBidi: Arabic -> presentation forms, then visual (reversed) order, no OpenType."""
import unicodedata
FORMS = {}
for cp in list(range(0xFB50, 0xFE00)) + list(range(0xFE70, 0xFF00)):
    d = unicodedata.decomposition(chr(cp)).split()
    if len(d) == 2 and d[0] in ("<isolated>", "<final>", "<initial>", "<medial>"):
        FORMS.setdefault(int(d[1], 16), {})[d[0][1:-1]] = chr(cp)
LAMALEF = {0x0622: (0xFEF5, 0xFEF6), 0x0623: (0xFEF7, 0xFEF8), 0x0625: (0xFEF9, 0xFEFA), 0x0627: (0xFEFB, 0xFEFC)}
def dual(c): return "initial" in FORMS.get(ord(c), {})
def arabic(c): return ord(c) in FORMS
def shape(s):
    out = []; i = 0; chars = list(s)
    while i < len(chars):
        c = chars[i]
        if not arabic(c): out.append(c); i += 1; continue
        prev = chars[i-1] if i > 0 else ""
        joins_prev = bool(prev) and arabic(prev) and dual(prev)
        nxt = chars[i+1] if i + 1 < len(chars) else ""
        if c == "ل" and nxt and ord(nxt) in LAMALEF:
            out.append(chr(LAMALEF[ord(nxt)][1 if joins_prev else 0])); i += 2; continue
        joins_next = dual(c) and bool(nxt) and arabic(nxt)
        f = FORMS[ord(c)]
        form = ("medial" if joins_next else "final") if joins_prev else ("initial" if joins_next else "isolated")
        out.append(f.get(form) or f.get("isolated") or c); i += 1
    return "".join(out)
def visual(s):
    # good enough for Arabic lines with embedded latin/digit runs
    import re
    runs = re.findall(r"[A-Za-z0-9%:.\-+]+(?: [A-Za-z0-9%:.\-+]+)*|[^A-Za-z0-9%:.\-+]+", shape(s))
    return "".join(r if re.match(r"[A-Za-z0-9]", r) else r[::-1] for r in reversed(runs))
