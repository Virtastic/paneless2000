"""Build PANELESS What's This? data from original Win2K files.

usage: python3 -I build.py X_DIR DEC_DIR OUT_DIR REPORT_JSON AUDIT_DIR
  X_DIR    expanded Win2K binaries + .hlp (cabextract of the CD's *.CP_/*.DL_/*.EX_/*.HL_)
  DEC_DIR  helpdeco output, one sub-dir per .hlp (<name>/<name>.hpj + .rtf)
  OUT_DIR  receives <module>.json (-> /usr/share/paneless/whatsthis/)

For every binary: dialogs (RT_DIALOG) + HELPINFO tables (ctrlId, helpId pairs ending 0,0 in data
sections). Each table is resolved against the [MAP] numbers of every .hlp and attached to the dialog(s)
whose control IDs it covers. Output per module:
  {"module", "binary", "dialogs": {dlg_id: {"title", "controls": {ctrl_id: {"text", "help_id",
   "context", "hlp", "label", "cls"}}}}}
Only text decoded from the original .hlp popup topics is written; nothing is invented.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hlptext  # noqa: E402
import pe       # noqa: E402

MODULES = {          # module name used by PANELESS (cpl2 dlg/ dirs) -> binary
    'desk': 'desk.cpl', 'plustab': 'plustab.dll', 'deskperf': 'deskperf.dll',
    'access': 'access.cpl', 'timedate': 'timedate.cpl', 'intl': 'intl.cpl', 'main': 'main.cpl',
    'powercfg': 'powercfg.cpl', 'batmeter': 'batmeter.dll', 'shell32': 'shell32.dll',
    'explorer': 'explorer.exe', 'sysdm': 'sysdm.cpl', 'cscui': 'cscui.dll', 'ntshrui': 'ntshrui.dll', 'devmgr': 'devmgr.dll',
}

# PANELESS windows that are not built from a Win2K template (cpl2 DlgPages are matched by control ID):
# window title regex (+ optional Python class name) and tab -> the original Win2K dialog(s), "module:id".
WINDOWS = [
    {'title': r'^Taskbar and Start Menu Properties$',
     'tabs': {'General': ['explorer:6'], 'Advanced': ['explorer:9']}},
    {'title': r'^Folder Options$',
     'tabs': {'General': ['shell32:29957'], 'View': ['shell32:29960'], 'File Types': ['shell32:1099'],
              'Offline Files': ['cscui:1315']}},
    {'title': r'^Edit File Type$', 'tabs': {'*': ['shell32:1100']}},
    {'title': r'^Create New Extension$', 'tabs': {'*': ['shell32:1111']}},
    {'title': r'^Run$', 'tabs': {'*': ['shell32:1003']}},
    {'title': r'^Mouse Properties$',
     'tabs': {'Buttons': ['main:100'], 'Pointers': ['main:101'], 'Motion': ['main:103'],
              'Hardware': ['devmgr:1410']}},
    {'title': r' Properties$', 'needs_tab': 'Tools',
     'tabs': {'General': ['shell32:1080'], 'Tools': ['shell32:1081'], 'Hardware': ['devmgr:1410'],
              'Sharing': ['ntshrui:1000']}},
    {'title': r' Properties$', 'class': 'PropertiesDialog',
     'tabs': {'General': ['shell32:1041', 'shell32:1044']}},
]
NOHELP = {0xffffffff}   # NO_HELP: Win2K shows no popup for these controls
TRIVIAL = {1, 2, 3, 9, 12}   # IDOK, IDCANCEL, ... appear in every table


def slim(out):
    """Runtime format for paneless_whatsthis: per dialog
    c: {ctrl_id: text | "" (NO_HELP) | [text, img...]}, own: {caption: ctrl_id}, assoc: {label in front: ctrl_id}"""
    import re
    def norm(s):
        s = (s or '').replace('&&', '\0').replace('&', '').replace('\0', '&')
        s = re.sub(r'\s+', ' ', s).strip().rstrip(':').strip()
        s = re.sub(r'(\.\.\.|\u2026)$', '', s).strip()
        return s.lower()
    res = {'module': out['module'], 'dialogs': {}}
    for did, d in out['dialogs'].items():
        c, own, assoc = {}, {}, {}
        for cid, r in d['controls'].items():
            if cid == '-1' or 'help_id' not in r:
                continue
            if r.get('text'):
                c[cid] = [r['text']] + r['images'] if r.get('images') else r['text']
            elif r['help_id'] in NOHELP:
                c[cid] = ''
            else:
                continue
            if r.get('label') and norm(r['label']):
                own.setdefault(norm(r['label']), int(cid))
            for pl in reversed(r.get('prev_labels', [])):   # nearest caption first
                if norm(pl):
                    assoc.setdefault(norm(pl), int(cid))
        res['dialogs'][did] = {'title': d['title'], 'c': c, 'own': own, 'assoc': assoc}
    return res


def main(xdir, decdir, outdir, report, auditdir):
    hlps = {}
    for d in sorted(os.listdir(decdir)):
        hpj = os.path.join(decdir, d, d + '.hpj')
        rtf = os.path.join(decdir, d, d + '.rtf')
        if os.path.exists(hpj) and os.path.exists(rtf):
            hlps[d + '.hlp'] = hlptext.load(hpj, rtf)[2]
    os.makedirs(outdir, exist_ok=True)
    os.makedirs(auditdir, exist_ok=True)
    rep = {}
    for mod, binary in MODULES.items():
        path = os.path.join(xdir, binary)
        if not os.path.exists(path):
            print('missing', binary, file=sys.stderr)
            continue
        p = pe.PE(path)
        dlgs = p.dialogs()
        tables = []
        for off, pairs in p.help_tables():
            hits = {}
            for c, h in pairs:
                for hn, m in hlps.items():
                    if h in m:
                        hits[hn] = hits.get(hn, 0) + 1
            if not hits:
                continue
            best = max(hits, key=hits.get)
            if hits[best] < max(1, len([1 for c, h in pairs if h not in NOHELP]) // 3):
                continue
            tables.append((off, best, pairs))
        out = {'module': mod, 'binary': binary, 'dialogs': {}}
        for did, dlg in dlgs.items():
            ids = {c['id'] for c in dlg['ctrls'] if c['id'] not in (-1, 0)}
            if not ids:
                continue
            scored = []
            for off, hn, pairs in tables:
                tids = {c for c, h in pairs if c not in (0xffffffff,)} - TRIVIAL
                ov = len((ids - TRIVIAL) & tids)
                if (ov >= 2 and ov >= 0.5 * len(tids)) or (ov >= 1 and ov == len(tids)) \
                        or (ov >= 3 and ov >= 0.6 * len(ids - TRIVIAL)):
                    scored.append((ov / max(1, len(tids)) + ov / max(1, len(ids - TRIVIAL)), ov, off, hn, pairs))
            scored.sort(reverse=True)
            ctrls = {}
            pending = []                 # captions in front of the next caption-less control
            for c in dlg['ctrls']:
                cid = c['id']
                label = c['text'] if c['cls'] in ('STATIC', 'BUTTON') else ''
                entry = None
                for _, _, off, hn, pairs in scored[:1]:   # the dialog's own table only
                    for tc, th in pairs:
                        if tc == cid:
                            if th in NOHELP:
                                entry = {'help_id': th, 'text': None}
                            elif th == 0:          # no topic: WinHelp says "No Help topic is associated..."
                                entry = {'help_id': 0, 'text': None, 'unresolved': True}
                            else:
                                src = hn if th in hlps[hn] else next((k for k, m in hlps.items() if th in m), None)
                                if src:
                                    name, (txt, imgs) = hlps[src][th]
                                    entry = {'help_id': th, 'context': name, 'hlp': src, 'text': txt}
                                    if imgs:
                                        entry['images'] = ['%s-%s' % (src[:-4], i) for i in imgs]
                                else:
                                    entry = {'help_id': th, 'text': None, 'unresolved': True}
                            break
                    if entry:
                        break
                rec = {'cls': c['cls'] if isinstance(c['cls'], str) else str(c['cls']), 'label': c['text'],
                       'style': c['style']}
                is_group = c['cls'] == 'BUTTON' and c['style'] & 0xf == 7
                if (c['cls'] not in ('STATIC',) and not label) and pending:
                    rec['prev_label'] = pending[-1]
                    rec['prev_labels'] = list(pending)
                if entry:
                    rec.update(entry)
                if cid not in (-1,):
                    ctrls[str(cid)] = rec
                else:
                    ctrls.setdefault('-1', {'cls': 'STATIC', 'text': None, 'labels': []})['labels'].append(c['text'])
                if (c['cls'] == 'STATIC' or is_group) and c['text']:
                    pending.append(c['text'])
                elif c['cls'] != 'STATIC':
                    pending = []
            out['dialogs'][str(did)] = {'title': dlg['title'], 'style': dlg['style'], 'controls': ctrls,
                                        'tables': [hex(s[2]) for s in scored]}
        with open(os.path.join(auditdir, mod + '.json'), 'w', encoding='utf-8') as f:
            json.dump(out, f, indent=1, ensure_ascii=False, sort_keys=True)
        with open(os.path.join(outdir, mod + '.json'), 'w', encoding='utf-8') as f:
            json.dump(slim(out), f, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
        rep[mod] = {did: {'title': d['title'],
                          'controls': len([k for k in d['controls'] if k != '-1']),
                          'with_text': len([k for k, v in d['controls'].items() if v.get('text')])}
                    for did, d in out['dialogs'].items()}
    # property-sheet frame buttons (comctl32): Apply -> IDH_COMM_APPLYNOW is comctl32's own HELPINFO table;
    # OK/Cancel -> windows.hlp IDH_OK / IDH_CANCEL (the standard Win2K texts for these buttons)
    w = hlps.get('windows.hlp', {})
    ps = {'module': 'propsheet', 'dialogs': {'frame': {'title': 'property sheet frame', 'c': {}, 'own': {}, 'assoc': {}}}}
    for cid, hid, cap in ((1, 28443, 'ok'), (2, 28444, 'cancel'), (12321, 28447, 'apply')):
        if hid in w:
            ps['dialogs']['frame']['c'][str(cid)] = w[hid][1][0]
            ps['dialogs']['frame']['own'][cap] = cid
    with open(os.path.join(outdir, 'propsheet.json'), 'w', encoding='utf-8') as f:
        json.dump(ps, f, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    # inline bitmaps ({bmc bmN.bmp}) referenced by the texts
    import shutil
    used = set()
    for fn in os.listdir(outdir):
        if fn.endswith('.json') and fn != 'windows.json':
            used |= set(re.findall(r'"([a-z0-9]+-bm\d+\.bmp)"', open(os.path.join(outdir, fn), encoding='utf-8').read()))
    os.makedirs(os.path.join(outdir, 'img'), exist_ok=True)
    for u in sorted(used):
        h, b = u.split('-', 1)
        shutil.copyfile(os.path.join(decdir, h, b), os.path.join(outdir, 'img', u))
    with open(os.path.join(outdir, 'windows.json'), 'w', encoding='utf-8') as f:
        json.dump(WINDOWS, f, indent=1)
    with open(report, 'w') as f:
        json.dump(rep, f, indent=1)


if __name__ == '__main__':
    main(*sys.argv[1:6])
