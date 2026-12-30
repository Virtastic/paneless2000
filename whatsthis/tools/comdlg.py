#!/usr/bin/env python3
"""Original texts of the common dialogs (Open, Save As, Print) from the CD's windows.hlp -> comdlg.json, {topic name: text | [text, bitmap...]}.
Used by filedlg/ through paneless_whatsthis.topic(name)."""
import json, os, re, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import hlptext
SRC = os.path.join(HERE, '../src/hdec/windows'); OUT = os.path.join(HERE, '../rootfs/usr/share/paneless/whatsthis')
ctx = hlptext.load(SRC + '/windows.hpj', SRC + '/windows.rtf')[1]
out = {}
for k, (t, imgs) in ctx.items():
    if re.match(r'IDH_(OPEN_|SAVE_|PRINT|OK$|CANCEL$|COMM_APPLYNOW|PAGE_|BROWSE)', k) and t.strip():
        for b in imgs:
            shutil.copy(os.path.join(SRC, b), os.path.join(OUT, 'img', 'windows-' + b)); os.chmod(os.path.join(OUT, 'img', 'windows-' + b), 0o644)
        out[k] = [t] + ['windows-' + b for b in imgs] if imgs else t
json.dump(out, open(os.path.join(OUT, 'comdlg.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1, sort_keys=True)
print(len(out), 'topics')
