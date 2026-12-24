"""polkit-all.py ACTIONS_DIR WORDS_DIR: every action that can ask for a password, its message and what the box will say."""
import glob, os, sys, xml.etree.ElementTree as ET
sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[2])
from polkit_words import words
n = same = 0
for f in sorted(glob.glob(sys.argv[1] + '/*.policy')):
    try:
        root = ET.parse(f).getroot()
    except (ET.ParseError, OSError) as e:
        print('!!', os.path.basename(f), e); continue
    for a in root.iter('action'):
        msg = next((m.text or '' for m in a.findall('message') if not m.attrib), '')
        if 'auth_' not in ' '.join(x.text or '' for x in a.iter() if x.tag.startswith('allow_')):
            continue
        n += 1
        new = words(a.get('id'), msg, {})
        same += new == msg
        print('%s\n    - %s\n    + %s' % (a.get('id'), ' '.join(msg.split()), new))
print(n, 'actions,', same, 'unchanged')
