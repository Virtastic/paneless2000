#!/usr/bin/env python3
"""Builds guide/GUIDE.html and guide/GUIDE.txt from content.py. Needs only the Python standard library."""
import base64, html, re, struct, sys, textwrap
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import content as C

OUT = HERE.parent
TOK = re.compile(r"`([^`]+)`|\*\*(.+?)\*\*|\[((?:[^\[\]])+)\]\(((?:[^()\s]|\([^()\s]*\))+)\)|(?<![\w*])\*([^*\s][^*]*)\*(?![\w*])")

# ---------------------------------------------------------------- HTML
def esc(t): return html.escape(t, quote=False)

def inl(t):
    out, pos = [], 0
    for m in TOK.finditer(t):
        out.append(esc(t[pos:m.start()]))
        code, bold, ltext, url, ital = m.groups()
        if code is not None: out.append("<code>%s</code>" % esc(code))
        elif bold is not None: out.append("<strong>%s</strong>" % inl(bold))
        elif ltext is not None:
            ext = "" if url.startswith("#") else ' target="_blank" rel="noopener"'
            out.append('<a href="%s"%s>%s</a>' % (html.escape(url), ext, inl(ltext)))
        else: out.append("<em>%s</em>" % inl(ital))
        pos = m.end()
    out.append(esc(t[pos:]))
    return "".join(out)

def webp_size(b):
    if b[12:16] == b"VP8 ": w, h = struct.unpack("<HH", b[26:30]); return w & 0x3FFF, h & 0x3FFF
    if b[12:16] == b"VP8L": v = struct.unpack("<I", b[21:25])[0]; return (v & 0x3FFF) + 1, ((v >> 14) & 0x3FFF) + 1
    return 1 + int.from_bytes(b[24:27], "little"), 1 + int.from_bytes(b[27:30], "little")

def words(line):
    """Break a command only at its spaces; words too long for a phone are shaded, so a split inside one is visible."""
    return " ".join('<i%s>%s</i>' % (' class="l"' if len(w) > 27 else "", esc(w)) for w in line.split(" "))

KIND = {"stop": "Stop", "care": "Careful", "note": "Note"}
nsteps = 0

def tick(key, label):
    return '<label class="tick"><input type="checkbox" data-k="%s"><span class="sr">Done: %s</span></label>' % (key, esc(label))

def h(blocks): return "\n".join(block(b) for b in blocks)

def block(b):
    k = b[0]
    if k == "h3": return "<h3%s>%s</h3>" % (' id="%s"' % b[2] if b[2] else "", inl(b[1]))
    if k == "p": return "<p>%s</p>" % inl(b[1])
    if k in ("ul", "ol"): return "<%s>%s</%s>" % (k, "".join("<li>%s</li>" % inl(x) for x in b[1]), k)
    if k == "steps":
        li = "".join('<li>%s<div>%s</div></li>' % (tick("%s-%d" % (b[1], i), "step %d" % i), inl(x)) for i, x in enumerate(b[2], 1))
        return '<ol class="steps">%s</ol>' % li
    if k in ("cmd", "out"):
        lines = "".join("<span>%s</span>" % (words(l) if k == "cmd" else esc(l)) for l in b[1].split("\n"))
        note = '<p class="cap">%s</p>' % inl(b[2]) if b[2] else ""
        lab = "Type" if k == "cmd" else "Example"
        return '<div class="term %s"><b>%s</b><pre>%s</pre></div>%s' % (k, lab, lines, note)
    if k == "box": return '<aside class="box %s"><p class="bt"><b>%s</b> %s</p>%s</aside>' % (b[1], KIND[b[1]], inl(b[2]), h(b[3]))
    if k == "rows": return '<dl class="rows">%s</dl>' % "".join("<div><dt>%s</dt><dd>%s</dd></div>" % (inl(a), inl(c)) for a, c in b[1])
    if k == "fig":
        raw = (HERE / "img" / b[1]).read_bytes(); w, hh = webp_size(raw)
        return '<figure><img src="data:image/webp;base64,%s" alt="%s" width="%d" height="%d" loading="lazy"><figcaption>%s</figcaption></figure>' % (
            base64.b64encode(raw).decode(), html.escape(b[2]), w, hh, inl(b[3]))
    if k == "more": return "<details><summary>%s</summary>%s</details>" % (inl(b[1]), h(b[2]))
    if k == "check":
        n = b[1][1:]
        parts = (("Do", "do", b[3]), ("You should get", "ex", b[4]), ("If not", "no", b[5]), ("Undo", "un", b[6]))
        body = "".join('<div class="part %s"><h4>%s</h4><div>%s</div></div>' % (c, t, h(x)) for t, c, x in parts)
        return '<article class="check" id="check-%s"><header>%s<h3><span>Check %s</span> %s</h3></header>%s</article>' % (n, tick(b[1], b[2]), n, inl(b[2]), body)
    raise ValueError(k)

CSS = """
:root{--bg:#f3f1ec;--card:#fff;--ink:#1b1d22;--mut:#5a5e68;--line:#d4d0c8;--navy:#0a246a;--link:#0b3fa8;--code:#ebe8e1;
--stop:#a3161a;--stopb:#fdeceb;--care:#7a4b00;--careb:#fff4d9;--note:#1d4f86;--noteb:#e8f0fa;--ok:#1e6b34;--term:#101216;--termi:#e6e6e6;color-scheme:light}
@media(prefers-color-scheme:dark){:root{--bg:#15171c;--card:#1e2128;--ink:#e8e8ea;--mut:#a5a9b4;--line:#383c46;--navy:#a9c4f5;--link:#8db4ff;--code:#2b2f39;
--stop:#ff9a94;--stopb:#3a1c1e;--care:#ffcf70;--careb:#352a12;--note:#9cc6f7;--noteb:#18283b;--ok:#86d49b;--term:#0b0c0f;color-scheme:dark}}
*{box-sizing:border-box}
html{scroll-padding-top:64px;-webkit-text-size-adjust:100%}
@media(prefers-reduced-motion:no-preference){html{scroll-behavior:smooth}}
body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
a{color:var(--link);text-underline-offset:2px}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
.top{background:linear-gradient(90deg,#0a246a,#2f5f9b);color:#fff;padding:28px 18px 24px}
.top>div{max-width:720px;margin:auto}
h1,h2,h3,h4{font-family:Tahoma,Verdana,system-ui,sans-serif;line-height:1.25;text-wrap:balance}
h1{font-size:1.75rem;margin:0 0 6px}
.top p{margin:0;opacity:.94}
.top .up{font-size:.85rem;margin-top:10px;opacity:.85}
nav{position:sticky;top:0;z-index:5;background:var(--card);border-bottom:1px solid var(--line)}
nav ul{list-style:none;display:flex;gap:4px;margin:0 auto;padding:4px 10px;overflow-x:auto;scrollbar-width:none;max-width:740px}
nav ul::-webkit-scrollbar{display:none}
nav a{display:flex;align-items:center;min-height:44px;padding:0 12px;white-space:nowrap;text-decoration:none;color:var(--ink);border-radius:6px;font-size:.93rem}
nav a b{color:var(--mut);font-weight:600;margin-right:6px}
nav a.on{background:#0a246a;color:#fff}nav a.on b{color:#cfdcf5}
main{max-width:720px;margin:auto;padding:4px 18px 72px}
section{padding-top:22px}
h2{font-size:1.45rem;margin:22px 0 12px;padding-bottom:8px;border-bottom:3px solid var(--navy);color:var(--navy)}
h2 span{opacity:.75;margin-right:6px}
h3{font-size:1.13rem;margin:30px 0 8px}
p{margin:10px 0}
ul,ol{padding-left:1.35em;margin:10px 0}li{margin:7px 0}
code{background:var(--code);border-radius:4px;padding:.08em .34em;font:.88em/1.4 ui-monospace,Menlo,Consolas,"DejaVu Sans Mono",monospace;overflow-wrap:anywhere}
.steps{list-style:none;padding:0;counter-reset:s}
.steps li{counter-increment:s;display:flex;align-items:flex-start;gap:4px;margin:0;padding:9px 0;border-bottom:1px solid var(--line)}
.steps li>div{flex:1;min-width:0;padding-top:9px;overflow-wrap:break-word}
.steps li>div::before{content:counter(s) ". ";font-weight:700;color:var(--navy)}
.steps li:has(:checked)>div{color:var(--mut)}
.tick{flex:none;display:grid;place-items:center;width:44px;height:44px;margin-left:-10px;cursor:pointer}
.tick input{width:23px;height:23px;margin:0;accent-color:#1e6b34}
.term{background:var(--term);color:var(--termi);border-radius:8px;margin:10px 0;overflow:hidden}
.term b{display:block;font:600 .72rem/1 system-ui,sans-serif;letter-spacing:.03em;color:#aeb6c6;padding:10px 14px 0}
.term pre{margin:0;padding:6px 14px 13px;font:.86rem/1.5 ui-monospace,Menlo,Consolas,"DejaVu Sans Mono",monospace}
.term span{display:block;white-space:pre-wrap;overflow-wrap:anywhere;padding-left:1.4em;text-indent:-1.4em}
.term i{font-style:normal;white-space:nowrap}
.term i.l{white-space:pre-wrap;background:#2a2f3b;border-radius:3px;-webkit-box-decoration-break:clone;box-decoration-break:clone}
.term.cmd span+span{margin-top:7px;padding-top:7px;border-top:1px solid #2c303a}
.term.out{background:transparent;color:var(--ink);border:1px dashed var(--line)}.term.out b{color:var(--mut)}
.term.out pre{overflow-x:auto}.term.out span{white-space:pre;overflow-wrap:normal;padding:0;text-indent:0}
.cap,figcaption{font-size:.88rem;color:var(--mut);margin:-3px 0 14px}
.box{border-left:5px solid;border-radius:0 8px 8px 0;padding:11px 15px;margin:16px 0}
.box>:last-child{margin-bottom:0}
.bt{font-weight:700;margin:0 0 4px}.bt b{display:inline-block;margin-right:5px;text-transform:none}
.bt b::after{content:":"}
.stop{border-color:var(--stop);background:var(--stopb)}.stop .bt{color:var(--stop)}
.care{border-color:var(--care);background:var(--careb)}.care .bt{color:var(--care)}
.note{border-color:var(--note);background:var(--noteb)}.note .bt{color:var(--note)}
.box code{background:color-mix(in srgb,var(--ink) 9%,transparent)}
.rows{margin:14px 0;border-top:1px solid var(--line)}
.rows>div{padding:10px 0;border-bottom:1px solid var(--line)}
dt{font-weight:650}dd{margin:3px 0 0}
figure{margin:18px 0}
img{display:block;max-width:100%;height:auto;border:1px solid var(--line);border-radius:4px}
figcaption{margin:7px 0 0}
details{background:var(--card);border:1px solid var(--line);border-radius:8px;margin:10px 0;padding:0 15px}
summary{cursor:pointer;font-weight:650;padding:12px 0;min-height:44px}
details[open]>summary{border-bottom:1px solid var(--line)}
details .rows{border-top:0;margin:0}details .rows>div:last-child{border-bottom:0}
.check{background:var(--card);border:1px solid var(--line);border-radius:10px;margin:18px 0;padding:4px 15px 8px}
.check header{display:flex;align-items:center;gap:4px;border-bottom:1px solid var(--line)}
.check header h3{margin:8px 0;font-size:1.12rem}.check header h3 span{color:var(--mut);font-weight:400;font-size:.88rem;display:block}
.part{padding:9px 0;border-bottom:1px solid var(--line)}.part:last-child{border:0}
.part h4{margin:0;font-size:.9rem;color:var(--navy)}
.part.ex h4{color:var(--ok)}.part.no h4{color:var(--stop)}.part.un h4{color:var(--mut)}
.part>div>:first-child{margin-top:4px}.part>div>:last-child{margin-bottom:3px}
.prog{font-size:.9rem;color:var(--mut);display:flex;flex-wrap:wrap;gap:4px 14px;align-items:center;margin:14px 0 0}
button{font:inherit;min-height:44px;padding:0 14px;border:1px solid var(--line);border-radius:6px;background:var(--card);color:var(--ink);cursor:pointer}
.src{columns:1;padding-left:1.2em;font-size:.93rem}
:focus-visible{outline:3px solid #4b8bf5;outline-offset:2px}
@media(min-width:600px){
.rows>div{display:grid;grid-template-columns:210px 1fr;gap:18px}dd{margin:0}
.part{display:grid;grid-template-columns:112px 1fr;gap:14px}.part>div{min-width:0}.part h4{padding-top:4px}
.part .rows>div{grid-template-columns:180px 1fr}}
@media(min-width:1060px){
html{scroll-padding-top:20px}
.top>div{max-width:980px}
.wrap{display:grid;grid-template-columns:210px 720px;gap:50px;max-width:980px;margin:auto}
main{margin:0;padding:4px 0 90px}
nav{background:none;border:0;align-self:start;top:18px;margin-top:34px}
nav ul{display:block;padding:0}nav a{border-radius:6px}}
@media print{nav,.prog,.tick{display:none}body{background:#fff;font-size:11pt}.check,figure,.box,.term{break-inside:avoid}}
"""

JS = """
(function(){
var K='pixelbook-guide-ticks',s={},b=[].slice.call(document.querySelectorAll('input[data-k]')),n=document.getElementById('n');
try{s=JSON.parse(localStorage.getItem(K))||{}}catch(e){}
function show(){n.textContent=b.filter(function(x){return x.checked}).length+' of '+b.length+' steps ticked'}
function save(){try{localStorage.setItem(K,JSON.stringify(s))}catch(e){}}
b.forEach(function(x){x.checked=!!s[x.dataset.k];x.addEventListener('change',function(){if(x.checked)s[x.dataset.k]=1;else delete s[x.dataset.k];save();show()})});
document.getElementById('clr').addEventListener('click',function(){if(confirm('Clear all ticks?')){s={};b.forEach(function(x){x.checked=false});save();show()}});
show();
var L={};[].forEach.call(document.querySelectorAll('nav a'),function(a){L[a.hash.slice(1)]=a});
var S=[].slice.call(document.querySelectorAll('section[id]')).filter(function(x){return L[x.id]}),cur=null;
function spy(){var c=null;S.forEach(function(x){if(x.getBoundingClientRect().top<140)c=x});
if(innerHeight+scrollY>=document.documentElement.scrollHeight-4)c=S[S.length-1];
if(c===cur)return;if(cur){L[cur.id].classList.remove('on');L[cur.id].removeAttribute('aria-current')}cur=c;if(!c)return;var a=L[c.id];a.classList.add('on');a.setAttribute('aria-current','true');
var u=a.closest('ul');if(u.scrollWidth>u.clientWidth)u.scrollLeft=a.offsetLeft-(u.clientWidth-a.offsetWidth)/2}
addEventListener('scroll',spy,{passive:true});spy();
function openTo(){var t=location.hash&&document.getElementById(location.hash.slice(1));if(t&&t.id==='undo'){var d=t.parentNode.querySelector('#undo~details');if(d)d.open=true}}
addEventListener('hashchange',openTo);openTo();
addEventListener('beforeprint',function(){[].forEach.call(document.querySelectorAll('details'),function(d){d.open=true})});
})();
"""

def build_html():
    nav = "".join('<li><a href="#%s"><b>%s</b>%s</a></li>' % (sid, n, esc(short)) for n, sid, short, _, _ in C.SECTIONS)
    body = ['<section id="start">%s<p class="prog"><span id="n"></span><button type="button" id="clr">Clear ticks</button></p>'
            '<p class="cap" style="margin-top:4px">Tick the steps as you go. This browser remembers them.</p></section>' % h(C.INTRO)]
    for n, sid, _, title, bl in C.SECTIONS:
        body.append('<section id="%s"><h2><span>%s</span> %s</h2>%s</section>' % (sid, n, esc(title), h(bl)))
    src = "".join('<li><a href="%s" target="_blank" rel="noopener">%s</a></li>' % (html.escape(u), esc(t)) for t, u in C.SOURCES)
    body.append('<section id="sources"><h2>Sources</h2><p>Opened and checked on %s. Everything about the image itself comes from its '
                'own project notes and test reports.</p><ul class="src">%s</ul></section>' % (C.UPDATED, src))
    return ('<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width,initial-scale=1">\n'
            '<title>%s: owner\'s guide</title>\n<style>%s</style>\n</head>\n<body>\n<header class="top"><div><h1>%s</h1><p>%s</p>'
            '<p class="up">Updated %s</p></div></header>\n<div class="wrap"><nav aria-label="Sections"><ul>%s</ul></nav>\n<main>\n%s\n</main></div>\n<script>%s</script>\n</body>\n</html>\n'
            % (esc(C.TITLE), CSS, esc(C.TITLE), esc(C.SUBTITLE), C.UPDATED, nav, "\n".join(body), JS))

# ---------------------------------------------------------------- plain text
W = 76

def flat(t):
    def f(m):
        code, bold, ltext, url, ital = m.groups()
        if code is not None: return "`%s`" % code
        if bold is not None: return flat(bold)
        if ltext is not None: return flat(ltext) if url.startswith("#") else "%s <%s>" % (flat(ltext), url)
        return flat(ital)
    return TOK.sub(f, t)

def wrap(t, first="", rest=None):
    rest = first if rest is None else rest
    return textwrap.fill(flat(t), W, initial_indent=first, subsequent_indent=rest, break_long_words=False, break_on_hyphens=False)

def tx(blocks, ind=""):
    out = []
    for b in blocks:
        k = b[0]
        if k == "h3": out.append("%s\n%s" % (flat(b[1]), "-" * len(flat(b[1]))))
        elif k == "p": out.append(wrap(b[1], ind))
        elif k == "ul": out.append("\n".join(wrap(x, ind + "- ", ind + "  ") for x in b[1]))
        elif k == "ol": out.append("\n".join(wrap(x, "%s%2d. " % (ind, i), ind + "    ") for i, x in enumerate(b[1], 1)))
        elif k == "steps": out.append("\n".join(wrap(x, "%s[ ] %2d. " % (ind, i), ind + " " * 8) for i, x in enumerate(b[2], 1)))
        elif k in ("cmd", "out"):
            s = "\n".join(ind + "    " + l for l in b[1].split("\n"))
            if b[2]: s += "\n" + wrap("(%s)" % b[2], ind + "  ")
            out.append(s)
        elif k == "box": out.append(wrap("%s: %s" % (KIND[b[1]].upper(), b[2]), ind + "!! ", ind + "   ") + "\n" + tx(b[3], ind + "   "))
        elif k == "rows": out.append("\n".join(wrap("%s: %s" % (a, c), ind + "* ", ind + "    ") for a, c in b[1]))
        elif k == "fig": continue
        elif k == "more": out.append(wrap(b[1] + ":", ind) + "\n\n" + tx(b[2], ind + "  "))
        elif k == "check":
            t = "[ ] CHECK %s: %s" % (b[1][1:], flat(b[2]))
            parts = [t + "\n" + "-" * len(t)]
            for name, x in (("Do", b[3]), ("You should get", b[4]), ("If not", b[5]), ("Undo", b[6])):
                parts.append("  %s:\n%s" % (name, tx(x, "    ")))
            out.append("\n\n".join(parts))
    return "\n\n".join(out)

def build_txt():
    o = ["%s\n%s\nUpdated %s" % (C.TITLE.upper(), wrap(C.SUBTITLE), C.UPDATED), "In the text below, `these marks` surround things to type or press exactly.\n"
         "Do not type the marks themselves. Commands stand on lines of their own,\nindented; each line is one command.",
         tx([b for b in C.INTRO if not (b[0] == "h3" and b[2] == "reading")
             and not (b[0] == "p" and b[1].startswith("Things to type are in dark boxes"))])]
    o.append("CONTENTS\n" + "\n".join("  %s  %s" % (n, t) for n, _, _, t, _ in C.SECTIONS))
    for n, _, _, title, bl in C.SECTIONS:
        t = "%s. %s" % (n, title.upper())
        o.append("\n%s\n%s\n%s" % ("=" * W, t, "=" * W)); o.append(tx(bl))
    o.append("\n%s\nSOURCES (checked %s)\n%s" % ("=" * W, C.UPDATED, "=" * W))
    o.append("Everything about the image itself comes from its own project notes and\ntest reports.\n\n" + "\n".join("- %s\n  %s" % s for s in C.SOURCES))
    return "\n\n".join(o) + "\n"

(OUT / "GUIDE.html").write_text(build_html(), encoding="utf-8")
(OUT / "GUIDE.txt").write_text(build_txt(), encoding="utf-8")
print("GUIDE.html %d KB, GUIDE.txt %d KB" % ((OUT / "GUIDE.html").stat().st_size // 1024, (OUT / "GUIDE.txt").stat().st_size // 1024))
