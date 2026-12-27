#!/usr/bin/env python3
"""make-tables.py INTL.INF OUTFOLDER : the input locales and keyboard layouts of Windows 2000's INTL.INF as two small tables, each layout with the
keyboard (XKB) or the input method that does its work here. A layout without either is left out and named on the screen."""
import re
import sys

# KLT id: XKB layout(variant), or @input method
WORK = {
    '00000401': 'ara', '00020401': 'ara(azerty)', '00000402': 'bg', '00010402': 'us', '00000404': 'us', '00000405': 'cz',
    '00010405': 'cz(qwerty)', '00000406': 'dk', '00000407': 'de', '00000408': 'gr',
    '00060408': 'gr(polytonic)', '00000409': 'us',
    '00010409': 'us(dvorak)', '00020409': 'us(intl)', '00030409': 'us(dvorak-l)', '00040409': 'us(dvorak-r)', '0000040a': 'es',
    '0001040a': 'es(deadtilde)', '0000040b': 'fi(classic)', '0000040c': 'fr(azerty)', '0000040d': 'il', '0000040e': 'hu', '0001040e': 'hu(101_qwertz_comma_dead)',
    '0000040f': 'is', '00000410': 'it', '00010410': 'it(ibm)', '00000411': 'jp', '00000412': 'kr', '00000413': 'nl', '00000414': 'no',
    '00000415': 'pl', '00010415': 'pl(qwertz)', '00000416': 'br', '00010416': 'br', '00000418': 'ro(winkeys)', '00000419': 'ru',
    '00010419': 'ru(typewriter)', '0000041a': 'hr', '0000041b': 'sk', '0001041b': 'sk(qwerty)', '0000041c': 'al', '0000041d': 'se',
    '0000041e': 'th', '0001041e': 'th(pat)', '0000041f': 'tr', '0001041f': 'tr(f)', '00000422': 'ua(winkeys)',
    '00000423': 'by', '00000424': 'si', '00000425': 'ee', '00000426': 'lv', '00010426': 'lv(apostrophe)', '00000427': 'lt(ibm)', '00010427': 'lt',
    '00000429': 'ir', '0000042a': 'vn', '0000042b': 'am(eastern)', '0001042b': 'am(western)', '0000042c': 'az', '0000042f': 'mk', '00000437': 'ge',
    '00000438': 'fo', '00000439': 'in', '00010439': 'in(bolnagri)', '0000043f': 'kz', '00000444': 'ru(tt)', '00000449': 'in(tam)', '0000044e': 'in(marathi)',
    '00000804': 'us', '00000807': 'ch', '00000809': 'gb', '0000080a': 'latam', '0000080c': 'be', '00000813': 'be', '00000816': 'pt',
    '0000081a': 'rs(latin)', '0000082c': 'az(cyrillic)', '00000843': 'uz', '00000c0c': 'ca(fr-legacy)', '00000c1a': 'rs', '00001009': 'ca',
    '0000100c': 'ch(fr)', '00001809': 'ie', '00011009': 'ca(multix)', '00011809': 'gb(gla)',
    'e0010411': '@mozc', 'e0010412': '@hangul', 'e00e0804': '@mspy', 'e0010804': '@quanpin', 'e0020804': '@shuangpin', 'e0030804': '@zhengma',
    'e0080404': '@newphonetic', 'e0010404': '@phonetic', 'e0090404': '@newchangjie', 'e0020404': '@changjie', 'e0030404': '@quick', 'e0050404': '@array'}
# LOCALE_SABBREVLANGNAME, the first two letters: what internat.exe writes on the taskbar
CODE = {'01': 'AR', '02': 'BG', '03': 'CA', '04': 'CH', '05': 'CS', '06': 'DA', '07': 'DE', '08': 'EL', '09': 'EN', '0a': 'ES', '0b': 'FI', '0c': 'FR',
        '0d': 'HE', '0e': 'HU', '0f': 'IS', '10': 'IT', '11': 'JP', '12': 'KO', '13': 'NL', '14': 'NO', '15': 'PL', '16': 'PT', '18': 'RO', '19': 'RU',
        '1a': 'HR', '1b': 'SK', '1c': 'SQ', '1d': 'SV', '1e': 'TH', '1f': 'TR', '20': 'UR', '21': 'IN', '22': 'UK', '23': 'BE', '24': 'SL', '25': 'ET',
        '26': 'LV', '27': 'LT', '29': 'FA', '2a': 'VI', '2b': 'HY', '2c': 'AZ', '2d': 'EU', '2f': 'MK', '36': 'AF', '37': 'GE', '38': 'FO', '39': 'HI',
        '3e': 'MS', '3f': 'KK', '41': 'SW', '43': 'UZ', '44': 'TT', '49': 'TA', '4e': 'MA', '4f': 'SA', '57': 'KN'}
CODE_FULL = {'0000081a': 'SR', '00000c1a': 'SR'}

inf, out = sys.argv[1:]
text = open(inf, encoding='latin-1').read()
strings = dict(re.findall(r'^(\w+)\s*=\s*"([^"]*)"', text[text.index('\n[Strings]'):], re.M))
names = {k.lower(): strings[s] for k, s in re.findall(r'Keyboard Layouts\\([0-9a-fA-F]{8})","?Layout Text"?,[0-9a-fx]*,"?%(\w+)%', text)}
names['00000409'] = 'US'                                      # in the registry from the start (hivesys.inf), not in this file
with open(out + '/layouts.tsv', 'w', encoding='utf-8') as f:
    f.write('# id\tname (Windows 2000)\tkeyboard layout(variant), or @input method\n')
    for k in sorted(names, key=lambda k: names[k]):
        if k in WORK:
            f.write('%s\t%s\t%s\n' % (k, names[k], WORK[k]))
        else:
            print('left out:', k, names[k])
body = text[text.index('\n[Locales]'):]
body = body[:body.index('\n[', 5)]
with open(out + '/locales.tsv', 'w', encoding='utf-8') as f:
    f.write('# id\ttaskbar letters\tlanguage group\tname (Windows 2000)\tits layouts, the usual one first\n')
    rows = []
    for lcid, name, grp, rest in re.findall(r'^([0-9a-f]{8})\s*=\s*%(\w+)%\s*,\s*\d+\s*,\s*(\d+)\s*,([^\n]*)', body, re.M):
        name = strings.get(name) or strings[name.capitalize()]
        pairs = [p.strip().lower().split(':') for p in rest.split(',')[1:] if ':' in p]
        own = [k.zfill(8) for l, k in pairs if l == lcid[4:]] or [k.zfill(8) for l, k in pairs if l != '0409'] or [pairs[0][1].zfill(8)]
        own = ['0000040a' if k == '0000040a' else k for k in own if k in WORK] or ['00000409']
        rows.append((name, '%s\t%s\t%s\t%s\t%s\n' % (lcid, CODE_FULL.get(lcid) or CODE[lcid[6:]], grp, name, ' '.join(own))))
    f.writelines(r for _n, r in sorted(rows))
