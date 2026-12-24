#!/usr/bin/env python3
"""Write dialogs/layouts.mjs: position, size and wording of the Outlook Express 5 dialogs that oedialogs/ rebuilds.
usage: python3 -I make_layouts.py <dir with acctres.dlg.json msoeres.dlg.json wab32res.dlg.json ...> <out layouts.mjs>
(the JSON files come from dlgres.py; only the dialogs named below are written, in our own compact form)"""
import json, os, sys
USE = {
    "acctres": "101 102 103 105 106 107 108 109 110 111 112 113 116 117 2207 2208 2209 2210 2224 2225 2226 2230 2231 2232 2240",
    "msoeres": "1 4 7 8 12 14 16 41 45 47 48 49 50 51 52 53 54 55 58 60 70 71 72 73 74 75 77 79 80 81 82 83 84 85 86 87 88 90 95 96 105 106 "
               "115 116 120 121 133 134 143 144 146 151 152 157 159 160 161 162 165 166 167 169 170 180 183 201 203 204 205 206 "
               "220 221 225 226 227 228 232 233 602",
    "wab32res": "",
    "comdlg32": "1540 1543",
    "inetcplc": "1620 1100 4452",
    "msidntld": "101 107 188",
}
KEY = {"acctres": "a", "msoeres": "o", "wab32res": "w", "comdlg32": "c", "inetcplc": "i", "msidntld": "m"}
CLS = {"STATIC": "S", "BUTTON": "B", "EDIT": "E", "COMBOBOX": "C", "LISTBOX": "L"}
src, out = sys.argv[1:3]
res = ["// Outlook Express 5 dialog layouts in dialog units, written by oedialogs/tools/make_layouts.py. Do not edit by hand.",
       "// id: [title, width, height, [[control id, class, text, x, y, w, h, style], ...]]", "export const LAYOUT = {"]
for f, ids in USE.items():
    d = json.load(open(os.path.join(src, f + ".dlg.json"), encoding="utf-8"))
    for k in (ids.split() or d):
        v = d[k]
        items = [[-1 if i["id"] in (65535, 4294967295) else i["id"], CLS.get(i["cls"], i["cls"]), i["text"], i["x"], i["y"], i["w"], i["h"],
                  int(i["style"], 16)] for i in v["items"] if i["cls"] != "NativeFontCtl"]
        res.append("%s: %s," % (json.dumps(KEY[f] + k), json.dumps([v["title"], v["w"], v["h"], items], ensure_ascii=False, separators=(",", ":"))))
res.append("};")
open(out, "w", encoding="utf-8").write("\n".join(res) + "\n")
print(out, os.path.getsize(out))
