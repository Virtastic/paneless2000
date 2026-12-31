#!/usr/bin/env python3
"""make-boxes.py: writes ie5/skin/boxes.css and the slider part of lists.css' neighbour from the pictures that exist already
(oe/skin/ctl/*.svg = the check boxes and radio buttons of Windows 2000; paneless-trackbar.svg = the slider's thumb).
Run it after a change of those pictures; the results go into both copies (oesweep/rootfs and rootfs)."""
import os, re, sys
P = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CTL = P + "/rootfs/usr/share/paneless/oe/skin/ctl/"; THUMB = P + "/theme-fixes/rootfs/usr/share/themes/PANELESS/gtk-3.0/assets/paneless-trackbar.svg"
def pixels(name):
    return [(c, int(x), int(y), int(w)) for c, x, y, w in re.findall(r'fill="(#\w+)" d="M(\d+) (\d+)h(\d+)v1', open(CTL + name + ".svg").read())]
def url(px, w, h):
    by = {}
    for c, x, y, n in px: by.setdefault(c, []).append(f"M{x} {y}h{n}v1h-{n}z")
    body = "".join(f"<path fill='%23{c[1:]}' d='{''.join(d)}'/>" for c, d in by.items())
    return f"url(\"data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' width='{w}' height='{h}' shape-rendering='crispEdges'>{body}</svg>\")"
def pressed(px):      # held down: grey inside, the tick stays black
    grey = {(x + i, y) for c, x, y, n in px if c == "#ffffff" for i in range(n)}; out = []
    edge = {(x + i, y) for c, x, y, n in OFF if c == "#ffffff" for i in range(n)} & {(x + i, y) for c, x, y, n in DIS if c == "#ffffff" for i in range(n)}
    for c, x, y, n in px:
        for i in range(n): out.append(("#d4d0c8" if c == "#ffffff" and (x + i, y) not in edge else c, x + i, y, 1))
    return out
css = []
for kind, sel in (("check", "checkbox"), ("radio", "radio")):
    OFF, DIS = pixels(kind + "-off"), pixels(kind + "-off-dis"); on, ondis = pixels(kind + "-on"), pixels(kind + "-on-dis"); t = f'input[type="{sel}" i]'
    for state, px in (("", OFF), (":checked", on), (":active:hover", DIS), (":checked:active:hover", pressed(on)), (":indeterminate", ondis if kind == "check" else OFF), (":disabled", DIS), (":disabled:checked", ondis)):
        css.append(f":root {t}{state}@NOT@ {{ background-image: {url(px, 13, 13)} !important; }}")
base = ':root input:is([type="checkbox" i], [type="radio" i])'
head = "\n".join((
 base + "@NOT@ { appearance: none !important; background: none center / min(13px, 100%) min(13px, 100%) no-repeat !important; border: 0 !important; border-radius: 0 !important; box-shadow: none !important; padding: 0 !important; box-sizing: border-box !important; min-width: 13px !important; min-height: 13px !important; transition: none !important; }",
 base + "@NOT@ { line-height: 0 !important; text-indent: 0 !important; }",      # the bottom of the box stands on the line of the text, whatever margins the page sets
 base + "@NOT@::before { content: \"\" !important; display: inline-block !important; position: static !important; float: none !important; width: 0 !important; height: 100% !important; min-height: 13px !important; max-height: 48px !important; margin: 0 !important; padding: 0 !important; border: 0 !important; vertical-align: baseline !important; visibility: hidden !important; }",
 base + "@NOT@::after { content: none !important; }",
 base + "@NOT@:focus-visible { outline: 1px dotted #000; outline-offset: 1px; }"))
thumb = url([(c, int(x), int(y), int(w)) for x, y, w, c in re.findall(r'<rect x="(\d+)" y="(\d+)" width="(\d+)" height="1" fill="(#\w+)"', open(THUMB).read())], 11, 21)
FIELD = re.search(r'border-image: (url\(".*?"\)) 2 stretch', open(P + "/rootfs/usr/share/paneless/ie5/skin/lists.css").read()).group(1)
slide = f'''/* PANELESS: sliders and progress bars of web pages as Windows 2000 draws them (made by oesweep/tools/make-boxes.py). An author sheet, as lists.css:
 * Firefox gives up its own drawing only for a page's rules, and :where() lets every rule of the page itself win. */
@namespace url("http://www.w3.org/1999/xhtml");
@-moz-document url-prefix("http://"), url-prefix("https://"), url-prefix("file://"), url-prefix("data:"), url-prefix("about:srcdoc") {{
:where(input[type="range" i]) {{ appearance: none; background: none; height: 21px; }}
:where(input[type="range" i])::-moz-range-track {{ box-sizing: border-box; height: 4px; border: 2px inset #d4d0c8; border-image: {FIELD} 2 stretch; background: #fff; border-radius: 0; }}
:where(input[type="range" i])::-moz-range-thumb {{ box-sizing: border-box; width: 11px; height: 21px; border: 0; border-radius: 0; background: {thumb} center / 11px 21px no-repeat; }}
:where(input[type="range" i]:focus-visible) {{ outline: 1px dotted #000; outline-offset: 1px; }}
:where(progress, meter) {{ appearance: none; box-sizing: border-box; height: 16px; border: 1px solid; border-color: #808080 #fff #fff #808080; border-radius: 0; background: #d4d0c8; padding: 1px; }}
:where(progress)::-moz-progress-bar {{ border-radius: 0; background: repeating-linear-gradient(90deg, #0a246a 0 8px, #d4d0c8 8px 10px); }}
:where(meter)::-moz-meter-bar {{ border-radius: 0; background: repeating-linear-gradient(90deg, #0a246a 0 8px, #d4d0c8 8px 10px); }}
}}
'''
actor = open(os.path.dirname(os.path.abspath(__file__)) + "/boxes.sys.mjs.in").read().replace("@CSS@", (head + "\n" + "\n".join(css)).replace("\\", "\\\\").replace("`", "\\`"))
for r in ("/oesweep/rootfs", "/rootfs"):
    d = P + r + "/usr/share/paneless/ie5/"
    open(d + "boxes.sys.mjs", "w").write(actor); open(d + "skin/sliders.css", "w").write(slide)
