#!/usr/bin/python3 -I
"""make-map.py: the five MAP.tsv -> MAP.html (one page: search, filter by state, both directions). Run it in qa/round9."""
import collections, html, json, os
HERE = os.path.dirname(os.path.abspath(__file__))
AREAS = [('shellnet', 'Desktop, Explorer, files, network'), ('controlpanel', 'Control Panel'), ('programs', 'Programs and accessories'),
         ('consoles', 'Administrative tools'), ('cmdline', 'Command Prompt and commands')]
STATES = [('works', 'Works'), ('partial', 'Partly'), ('missing', 'Missing'), ('greyed', 'Greyed out'), ('untested', 'Not tested'), ('impossible', 'Not possible'), ('n/a', 'Not in Professional')]
rows = []
for a, _ in AREAS:
    for l in open(os.path.join(HERE, a, 'MAP.tsv')):
        f = l.rstrip('\n').split('\t')
        rows.append([a, 1 if f[0] == 'xubuntu' else 0, f[1], f[2], f[4], f[5], f[7]])
n = collections.Counter(r[5] for r in rows if not r[1]); x = collections.Counter(r[5] for r in rows if r[1])
page = '''<!DOCTYPE html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Windows 2000 Function Map</title>
<style>
body{margin:0;background:#3a6ea5;font:13px Tahoma,"DejaVu Sans",Arial,sans-serif;color:#000}
main{max-width:1200px;margin:12px auto;background:#d4d0c8;border:1px solid;border-color:#d4d0c8 #404040 #404040 #d4d0c8;box-shadow:inset 1px 1px #fff,inset -1px -1px #808080;padding:3px}
h1{margin:0;font-size:13px;color:#fff;background:linear-gradient(90deg,#0a246a,#a6caf0);padding:4px 6px}
#top{padding:10px 8px}p{margin:0 0 8px;max-width:75ch;line-height:1.45}
.bar{display:flex;flex-wrap:wrap;gap:6px;margin:6px 0}
button,select,input{font:inherit;padding:5px 9px;background:#d4d0c8;border:1px solid;border-color:#fff #404040 #404040 #fff;box-shadow:inset -1px -1px #808080;color:#000;border-radius:0}
button[aria-pressed=true]{border-color:#404040 #fff #fff #404040;box-shadow:inset 1px 1px #808080;background:#ece9e2;font-weight:bold}
button:focus-visible{outline:1px dotted #000;outline-offset:-5px}
input{background:#fff;flex:1 1 220px;min-width:0;border-color:#808080 #fff #fff #808080;box-shadow:inset 1px 1px #404040}
#list{background:#fff;border:1px solid;border-color:#808080 #fff #fff #808080;box-shadow:inset 1px 1px #404040}
h2{font-size:13px;margin:0;padding:8px;background:#ece9e2;border-bottom:1px solid #aaa;position:sticky;top:0}
.r{display:grid;grid-template-columns:minmax(0,3fr) minmax(0,2.2fr) 96px;gap:4px 14px;padding:7px 8px;border-bottom:1px solid #e3e0d8;overflow-wrap:anywhere}
.r small{display:block;color:#555;margin-top:2px;font-size:12px}.s{font-weight:bold}
.works{color:#0a6a12}.partial,.untested{color:#8a5a00}.missing{color:#a81010}.greyed,.impossible,.na{color:#666}
#none{padding:20px}@media(max-width:640px){main{margin:0}.r{grid-template-columns:1fr auto}.r>div:nth-child(2){grid-row:2;grid-column:1/3}}
</style><main><h1>Windows 2000 Function Map</h1><div id="top">
<p>Every Windows 2000 function looked at, and what does the work underneath. The grey line under a function says where to find it, the one on the right what is still open. States include the repairs of this scan, which come with a later update.</p>
<div class="bar" id="dir"></div><div class="bar" id="st"></div><div class="bar"><select id="area" aria-label="Area"></select><input id="q" type="search" placeholder="Search, for example printer" aria-label="Search"></div></div><div id="list" aria-live="polite"></div></main>
<script>
const R=__ROWS__,A=__AREAS__,S=__STATES__;let d=0,st='',$=i=>document.getElementById(i),e=t=>t.replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
$('area').innerHTML='<option value="">All areas</option>'+A.map(a=>`<option value="${a[0]}">${a[1]}</option>`).join('');
function draw(){
 const base=R.filter(r=>r[1]==d),q=$('q').value.toLowerCase(),ar=$('area').value,m=base.filter(r=>(!ar||r[0]==ar)&&(!q||(r[2]+' '+r[3]+' '+r[4]+' '+r[6]).toLowerCase().includes(q)));
 $('dir').innerHTML=['Windows 2000 functions','Xubuntu features'].map((t,i)=>`<button data-d="${i}" aria-pressed="${d==i}">${t} (${R.filter(r=>r[1]==i).length})</button>`).join('');
 $('st').innerHTML=`<button data-s="" aria-pressed="${st==''}">All (${m.length})</button>`+S.map(s=>[s,m.filter(r=>r[5]==s[0]).length]).filter(z=>z[1]||st==z[0][0]).map(z=>`<button data-s="${z[0][0]}" aria-pressed="${st==z[0][0]}">${z[0][1]} (${z[1]})</button>`).join('');
 let h='';for(const a of A){const l=m.filter(r=>r[0]==a[0]&&(!st||r[5]==st));if(l.length)h+=`<h2>${a[1]} (${l.length})</h2>`+l.map(r=>`<div class="r"><div>${e(r[2])}<small>${e(r[3])}</small></div><div>${e(r[4])||'&ndash;'}<small>${e(r[6])}</small></div><div class="s ${r[5].replace('/','')}">${S.find(s=>s[0]==r[5])[1]}</div></div>`).join('')}
 $('list').innerHTML=h||'<div id="none">Nothing found. Try another word or state.</div>'}
$('dir').onclick=v=>{const b=v.target.closest('button');if(b){d=+b.dataset.d;st='';draw()}};$('st').onclick=v=>{const b=v.target.closest('button');if(b){st=b.dataset.s;draw()}};$('q').oninput=$('area').onchange=draw;draw()
</script></html>'''
dump = lambda o: json.dumps(o, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
page = page.replace('__AREAS__', dump(AREAS)).replace('__STATES__', dump(STATES)).replace('__ROWS__', dump(rows))
open(os.path.join(HERE, 'MAP.html'), 'w').write(page)
print(len(rows), 'rows; Windows 2000:', dict(n), 'Xubuntu:', dict(x))
