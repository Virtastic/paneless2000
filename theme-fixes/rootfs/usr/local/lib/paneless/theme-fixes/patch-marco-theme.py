#!/usr/bin/env python3
"""PANELESS theme-fixes: make the Redmond97 Millennium marco/metacity theme Windows 2000 exact.
usage: patch-marco-theme.py "THEME_DIR"  (e.g. "/usr/share/themes/Redmond97 Millennium")
- caption gradients: active #0A246A->#A6CAF0, inactive #808080->#C0C0C0 (Win2K Standard)
- frame edges: #000000 -> #404040 (ButtonDkShadow), #94918C -> #808080 (ButtonShadow)
- 18 px caption (title_vertical_pad 5->7, maximized 2->4), title vertically centred
- close button drawn with width="width" (object_width squeezed it at window-scaling 2)
- caption button PNGs recoloured the same way (#000000 -> #404040, #94918C -> #808080)
- dialog / modal_dialog windows: no title-bar icon (Win2K dialogs have none), title at the left edge
Patches metacity-theme-1.xml AND, if fonts/marco-vectorize-buttons.py already ran, its .orig
source; then re-runs the vectorizer so both stay in sync. Idempotent."""
import os, re, sys, subprocess
from PIL import Image
d = os.path.join(sys.argv[1], "metacity-1")
VEC = "/usr/local/lib/paneless/marco-vectorize-buttons.py"
MARK = "<!-- paneless-theme-fixes -->"

def patch(s):
    if MARK in s:
        return s
    def grad(m):
        g = m.group(0)
        for a, b in (("#000060", "#0A246A"), ("#A1C4E9", "#A6CAF0"), ("#7D7A73", "#808080"), ("#D4D0C8", "#C0C0C0")):
            g = re.sub(a, b, g, flags=re.I)
        return g
    s = re.sub(r"<gradient\b.*?</gradient>", grad, s, flags=re.S)
    s = re.sub(r'color="#000000"', 'color="#404040"', s, flags=re.I)
    s = re.sub(r'color="#94918C"', 'color="#808080"', s, flags=re.I)
    # 18 px caption
    s = s.replace('<frame_geometry name="normal_geometry"', '<frame_geometry name="normal_geometry"', 1)
    s = re.sub(r'(<frame_geometry name="normal_geometry".*?<distance name="title_vertical_pad" value=")5(")', r"\g<1>7\2", s, flags=re.S)
    s = re.sub(r'(<frame_geometry name="borderless_geometry".*?<distance name="title_vertical_pad" value=")2(")', r"\g<1>4\2", s, flags=re.S)
    s = s.replace('<title x="3" y="1"', '<title x="3" y="(height-title_height)/2"')
    s = s.replace('filename="close_normal.png" x="0" y="0" width="object_width"', 'filename="close_normal.png" x="0" y="0" width="width"')
    # dialogs: no icon; the title is drawn by the titlebar piece from the left edge
    dlg = '''
	<frame_style name="dialog_focused_style" geometry="normal_geometry" parent="normal_focused_style">
		<piece position="titlebar">
			<draw_ops>
				<rectangle color="#D4D0C8" x="0" y="0" width="width" height="height" filled="true"/>
				<line color="#FFFFFF" x1="1" y1="1" x2="1" y2="height" width="1"/>
				<line color="#FFFFFF" x1="1" y1="1" x2="width-2" y2="1" width="1"/>
				<line color="#404040" x1="width-1" y1="0" x2="width-1" y2="height" width="1"/>
				<line color="#808080" x1="width-2" y1="1" x2="width-2" y2="height" width="1"/>
				<gradient type="horizontal" x="4" y="4" width="width-8" height="height-5">
					<color value="#0A246A"/>
					<color value="#A6CAF0"/>
				</gradient>
				<title x="4+2" y="4+(height-5-title_height)/2" color="#ffffff"/>
			</draw_ops>
		</piece>
		<piece position="title"><draw_ops/></piece>
		<button function="menu" state="normal"><draw_ops/></button>
		<button function="menu" state="pressed"><draw_ops/></button>
	</frame_style>
	<frame_style name="dialog_unfocused_style" geometry="normal_geometry" parent="normal_unfocused_style">
		<piece position="titlebar">
			<draw_ops>
				<rectangle color="#D4D0C8" x="0" y="0" width="width" height="height" filled="true"/>
				<line color="#FFFFFF" x1="1" y1="1" x2="1" y2="height" width="1"/>
				<line color="#FFFFFF" x1="1" y1="1" x2="width-2" y2="1" width="1"/>
				<line color="#404040" x1="width-1" y1="0" x2="width-1" y2="height" width="1"/>
				<line color="#808080" x1="width-2" y1="1" x2="width-2" y2="height" width="1"/>
				<gradient type="horizontal" x="4" y="4" width="width-8" height="height-5">
					<color value="#808080"/>
					<color value="#C0C0C0"/>
				</gradient>
				<title x="4+2" y="4+(height-5-title_height)/2" color="#D4D0C8"/>
			</draw_ops>
		</piece>
		<piece position="title"><draw_ops/></piece>
		<button function="menu" state="normal"><draw_ops/></button>
		<button function="menu" state="pressed"><draw_ops/></button>
	</frame_style>
	<frame_style_set name="dialog_set" parent="normal_set">
		<frame focus="yes" state="normal" resize="both" style="dialog_focused_style"/>
		<frame focus="no" state="normal" resize="both" style="dialog_unfocused_style"/>
		<frame focus="yes" state="normal" resize="none" style="dialog_focused_style"/>
		<frame focus="no" state="normal" resize="none" style="dialog_unfocused_style"/>
		<frame focus="yes" state="shaded" style="dialog_focused_style"/>
		<frame focus="no" state="shaded" style="dialog_unfocused_style"/>
	</frame_style_set>
'''
    s = s.replace('\t<window type="normal" style_set="normal_set"/>', dlg + '\n\t<window type="normal" style_set="normal_set"/>', 1)
    s = s.replace('<window type="dialog" style_set="normal_set"/>', '<window type="dialog" style_set="dialog_set"/>')
    s = s.replace('<window type="modal_dialog" style_set="normal_set"/>', '<window type="modal_dialog" style_set="dialog_set"/>')
    s = s.replace("<metacity_theme>", "<metacity_theme>\n" + MARK, 1)
    return s

xml = os.path.join(d, "metacity-theme-1.xml"); orig = xml + ".orig"
for f in (xml, orig):
    if os.path.exists(f):
        t = open(f, encoding="utf-8").read(); n = patch(t)
        if n != t: open(f, "w", encoding="utf-8").write(n)

# caption button PNGs: Win2K bevel colours (white TL, face, #808080 inner BR, #404040 outer BR)
pm = os.path.join(d, ".paneless-theme-fixes-png")
if not os.path.exists(pm):
    for f in os.listdir(d):
        if not f.endswith(".png"): continue
        p = os.path.join(d, f); im = Image.open(p).convert("RGBA"); px = im.load(); w, h = im.size
        for y in range(h):
            for x in range(w):
                c = px[x, y]
                if c[3] == 0: continue
                if c[:3] == (148, 145, 140): px[x, y] = (128, 128, 128, c[3])
                elif c[:3] == (0, 0, 0):
                    edge = (x == w-1 or y == h-1 or (x+1 < w and px[x+1, y][3] == 0) or (y+1 < h and px[x, y+1][3] == 0))
                    if edge: px[x, y] = (64, 64, 64, c[3])
        im.save(p)
    open(pm, "w").write("x\n")

if os.path.exists(orig) and os.path.exists(VEC):
    subprocess.run([sys.executable, VEC, sys.argv[1]], check=True)
print("patched", xml)
