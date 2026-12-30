"""build2.py WT_SRC WT2_SRC OUT_JSON FULL_JSON

What's This? texts for the registry-driven lists that have no HELPINFO table:
  - Folder Options > View > Advanced settings tree (HKLM\\...\\Explorer\\Advanced\\Folder\\*)
  - Taskbar and Start Menu Properties > Advanced > Start Menu Settings (...\\Advanced\\StartMenu\\*)
Win2K's regtreeop code reads "Text" and "HelpID" ("shell.hlp#51130") from these keys. They are written by
the REGINST INF resources inside shell32.dll and mydocs.dll on the CD. We parse those INFs as data (PE
resources, never executed), expand [Strings], and resolve each HelpID against the decoded .hlp [MAP].

Also writes the small control fix-ups (extra assoc / unlabeled first entry) as data with their provenance.
Run with python3 -I.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'whatsthis', 'tools'))
import pe        # noqa: E402  (whatsthis/tools: data-only PE reader)
import hlptext   # noqa: E402

WT_SRC, WT2_SRC, OUT, FULL = sys.argv[1:5]


def reginst(path):
    for t, n, l, b in pe.PE(path).resources():
        if t == 'REGINST':
            return b.decode('cp1252')
    raise SystemExit('no REGINST in ' + path)


def parse_inf(txt):
    strings = {}
    sec = None
    lines = []
    for raw in txt.splitlines():
        line = raw.strip()
        if not line or line.startswith(';'):
            continue
        if line.startswith('['):
            sec = line.strip('[]').lower()
            continue
        if sec == 'strings':
            m = re.match(r'(\w+)\s*=\s*(.*)$', line)
            if m:
                v = m.group(2).strip()
                if v.startswith('"'):
                    v = v[1:v.rfind('"')] if v.count('"') >= 2 else v[1:]
                strings[m.group(1).lower()] = v
        else:
            lines.append((sec, line))
    return strings, lines


def expand(s, strings):
    return re.sub(r'%(\w+)%', lambda m: strings.get(m.group(1).lower(), m.group(0)), s)


def csv(line):
    out, cur, q = [], '', False
    for ch in line:
        if ch == '"':
            q = not q
        elif ch == ',' and not q:
            out.append(cur.strip()); cur = ''
            continue
        elif ch == ';' and not q:
            break
        else:
            cur += ch
    out.append(cur.strip())
    return out


def regkeys(path):
    strings, lines = parse_inf(reginst(path))
    keys = {}
    for sec, line in lines:
        if not line.upper().startswith('HKLM,'):
            continue
        f = csv(expand(line, strings))
        if len(f) < 5 or f[2] not in ('Text', 'HelpID', 'Type'):
            continue
        k = f[1]
        val = expand(f[4], strings)
        keys.setdefault(k, {})[f[2]] = val
    return keys


hlp = {}
for name in ('shell', 'windows'):
    d = os.path.join(WT_SRC, 'hdec', name)
    hlp[name + '.hlp'] = hlptext.load(os.path.join(d, name + '.hpj'), os.path.join(d, name + '.rtf'))[2]

EXP = r'Software\Microsoft\Windows\CurrentVersion\Explorer'   # Win2K: ...\Advanced\Folder, ...\StartMenu
lists = {'folder': ('^Folder Options$', 'View', 'Advanced settings'),
         'startmenu': ('^Taskbar and Start Menu Properties$', 'Advanced', 'Start Menu Settings')}
sources = [os.path.join(WT_SRC, 'exp', 'shell32.dll'), os.path.join(WT2_SRC, 'exp', 'mydocs.dll')]
out = {'items': [], 'assoc': {}, 'first_entry': {}}
full = []
groups = {}
for src in sources:
    for k, v in regkeys(src).items():
        m = re.match(re.escape(EXP) + r'\\(?:Advanced\\)?(Folder|StartMenu)(\\.*)?$', k, re.I)
        if not m or 'HelpID' not in v or 'Text' not in v:
            continue
        lst = m.group(1).lower()
        hf, _, num = v['HelpID'].partition('#')
        ent = hlp[hf.lower()].get(int(num))
        if ent is None:
            print('unresolved', k, v['HelpID'])
            continue
        ctx, (text, imgs) = ent
        groups.setdefault(lst, {})[v['Text']] = [text] + imgs if imgs else text
        full.append({'list': lists[lst][2], 'key': 'HKLM\\' + k, 'text': v['Text'], 'type': v.get('Type'),
                     'help_id': v['HelpID'], 'context': ctx, 'help': text, 'inf': os.path.basename(src)})


def norm(s):     # same as paneless_whatsthis.norm
    s = (s or '').replace('&&', '\0').replace('&', '').replace('\0', '&')
    s = re.sub(r'_(?=\w)', '', s).replace('__', '_')
    s = re.sub(r'\s+', ' ', s).strip().rstrip(':').strip()
    s = re.sub(r'(\.\.\.|…)$', '', s).strip()
    return s.lower()


for lst, (title, tab, what) in lists.items():
    out['items'].append({'title': title, 'tab': tab, 'list': what,
                         'items': {norm(t): h for t, h in sorted(groups.get(lst, {}).items())}})

# Control fix-ups (all IDs/texts come from whatsthis' own tables; see INTEGRATION.md):
# - Drive Hardware tab: shell32 replaces devmgr's "&Devices:" label with its string 9044 "All disk &drives:"
#   (DeviceCreateHardwarePage...), so that label names devmgr dialog 1410's list view (1412).
out['assoc']['devmgr:1410'] = {norm('All disk &drives:'): 1412}
# - Unlabeled edit at the top of the General tab ("&Label:"/"File name:" statics exist but are hidden):
out['first_entry']['shell32:1080'] = 'shell32:1080:14401'      # IDH_FCAB_DRV_LABEL
out['first_entry']['shell32:1041'] = 'shell32:1041:13156'      # IDH_FPROP_GEN_NAME
# folder variant (1044) has the same edit ID 13156 and the same dialog proc / help table in shell32;
# the text itself says "the name of the file or folder"
out['first_entry']['shell32:1044'] = 'shell32:1041:13156'

os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, 'w', encoding='utf-8') as f:
    json.dump(out, f, ensure_ascii=False, indent=1)
with open(FULL, 'w', encoding='utf-8') as f:
    json.dump(full, f, ensure_ascii=False, indent=1)
print(len(full), 'registry items resolved')
