#!/usr/bin/python3 -I
"""Regional Options for the programs that do not read paneless_region.py.

  formats.py wine      Windows programs: HKEY_CURRENT_USER\\Control Panel\\International of the user's drive C
  formats.py office    Word, Excel and PowerPoint: before their first window (paneless-office); live() does it in an Office that runs

Regional Options calls both at once; apply-look calls the first at every log on (a new drive C, one from an earlier release, an update). Nothing is
written when everything is right already. A program reads its formats when it starts, or when a document is opened (Office).
Office takes the locale, the order in which a date is typed and the unit of measurement; its dates and numbers look as the locale's do:
it has no setting for single symbols."""
import json
import os
import re
import subprocess
import sys

import paneless_region as region

CONF = os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config'), 'paneless')
KEY = 'Control Panel\\International'
STATE = os.path.join(CONF, 'office-formats')
XCU = os.path.join(os.path.dirname(CONF), 'libreoffice/4/user/registrymodifications.xcu')


def values(r=None):
    """The names and values as Windows 2000's Regional Options writes them"""
    r = r or region.get()
    bare = re.sub(r"'[^']*'", '', r['time'])
    return {
        'sShortDate': r['sdate'], 'sLongDate': r['ldate'], 'sTimeFormat': r['time'], 'sShortTime': region.no_seconds(r['time']), 'sDate': r['dsep'], 'sTime': r['tsep'],
        's1159': r['am'], 's2359': r['pm'], 'iTime': '0' if 'h' in bare else '1', 'iTLZero': '1' if 'hh' in bare.lower() else '0',
        'iTimePrefix': '1' if re.match(r'\s*t', bare) else '0', 'iDate': {'M': '0', 'd': '1', 'y': '2'}.get(region.date_order(r)[:1], '0'),
        'sDecimal': r['dec'], 'sThousand': r['tho'], 'sGrouping': r['grp'], 'iDigits': r['digits'], 'iLZero': r['lzero'], 'sNegativeSign': r['neg'],
        'iNegNumber': r['negnum'], 'sList': r['list'], 'iMeasure': r['measure'], 'sCurrency': region.money(r), 'sMonDecimalSep': r['mdec'],
        'sMonThousandSep': r['mtho'], 'sMonGrouping': r['mgrp'], 'iCurrDigits': r['cdig'], 'iCurrency': r['icur'], 'iNegCurr': r['ineg']}


def wine(wait=False):
    prefix = os.environ.get('WINEPREFIX') or os.path.expanduser('~/.wine')
    if not os.path.isfile(os.path.join(prefix, 'system.reg')):
        return
    want = values()
    if wait:                                        # at log on: is it all there? (without starting Wine)
        sys.path.append('/usr/lib/paneless/wine')
        import winreg_file
        k = winreg_file.read(os.path.join(prefix, 'user.reg'), [KEY]).get(KEY.lower())
        if k and all((k.values.get(n.lower()) or (0, 0, None))[2] == v for n, v in want.items()):
            return
    quote = lambda s: '"%s"' % s.replace('\\', '\\\\').replace('"', '\\"')
    reg = os.path.join(prefix, 'drive_c', 'windows', 'temp', 'paneless-formats.reg')
    try:
        os.makedirs(os.path.dirname(reg), exist_ok=True)
        with open(reg, 'w', encoding='utf-16', newline='') as f:
            f.write('\r\n'.join(['Windows Registry Editor Version 5.00', '', '[HKEY_CURRENT_USER\\%s]' % KEY] + ['%s=%s' % (quote(n), quote(v)) for n, v in want.items()] + ['', '']))
        p = subprocess.Popen(['wine', 'regedit', '/S', 'C:\\windows\\temp\\paneless-formats.reg'], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             start_new_session=True, env=dict(os.environ, WINEPREFIX=prefix, WINEDEBUG='-all', WINEDLLOVERRIDES='mscoree,mshtml='))
        if wait:
            p.wait(60)
    except (OSError, subprocess.SubprocessError):
        pass


# ---------------------------------------------------------------------------------------------------------------------------- Office
def wanted():
    """What Office shall know: locale (de-DE), typed dates ('' = the locale's own), measurement ('1' = inches)"""
    r = region.get()
    base = region.chosen(r['locale'])
    typed = ''
    if (region.date_order(r), r['dsep']) != (region.date_order(base), base['dsep']):
        order = [c.upper() for c in region.date_order(r)]
        typed = '%s;%s' % (r['dsep'].join(order), r['dsep'].join(c for c in order if c != 'Y'))
    return {'locale': r['locale'].partition('@')[0].replace('_', '-'), 'typed': typed, 'measure': r['measure']}


def changes():
    """[(path, name, value)] that Office does not have yet, and what to remember"""
    now = wanted()
    try:
        with open(STATE, encoding='utf-8') as f:
            old = json.load(f)
    except (OSError, ValueError):
        old = {'locale': 'en-US', 'typed': '', 'measure': '1'}          # what the image starts with
    out = []
    if now['locale'] != old.get('locale'):
        out.append(('/org.openoffice.Setup/L10N', 'ooSetupSystemLocale', now['locale']))
    if now['typed'] != old.get('typed') or out:                         # a new locale drops the patterns of the old one
        out.append(('/org.openoffice.Setup/L10N', 'DateAcceptancePatterns', now['typed']))
    if now['measure'] != old.get('measure'):                            # only when it changes: the unit chosen in Word's Options stays
        unit = 8 if now['measure'] == '1' else 2                        # FieldUnit: inch, centimetre
        out.append(('/org.openoffice.Office.Writer/Layout/Other', 'MeasureUnit', unit))
        out += [('/org.openoffice.Office.Writer/Layout/Window', n, unit) for n in ('HorizontalRulerUnit', 'VerticalRulerUnit')]
        out += [('/org.openoffice.Office.%s/Layout/Other/MeasureUnit' % a, n, unit) for a in ('Calc', 'Impress') for n in ('Metric', 'NonMetric')]
    return out, now


def remember(now):
    os.makedirs(CONF, exist_ok=True)
    with open(STATE + '.new', 'w', encoding='utf-8') as f:
        json.dump(now, f)
    os.replace(STATE + '.new', STATE)


def office():
    """Office does not run: into its settings file"""
    out, now = changes()
    if not out:
        return
    try:
        with open(XCU, encoding='utf-8') as f:
            s = f.read()
    except OSError:
        return                                      # paneless-office has made one before it asks
    if '</oor:items>' not in s:
        return
    for path, name, v in out:
        s = re.sub(r'<item oor:path="%s"><prop oor:name="%s"[^>]*>.*?</prop></item>\n?' % (re.escape(path), name), '', s, flags=re.S)
        text = str(v).replace('&', '&amp;').replace('<', '&lt;')
        s = s.replace('</oor:items>', '<item oor:path="%s"><prop oor:name="%s" oor:op="fuse"><value>%s</value></prop></item>\n</oor:items>' % (path, name, text))
    with open(XCU + '.new', 'w', encoding='utf-8') as f:
        f.write(s)
    os.replace(XCU + '.new', XCU)
    remember(now)


def live(ctx):
    """In an Office that runs, at each document that is opened (paneless_titles.py)"""
    out, now = changes()
    if not out:
        return
    from com.sun.star.beans import PropertyValue
    provider = ctx.ServiceManager.createInstanceWithContext('com.sun.star.configuration.ConfigurationProvider', ctx)
    for path, name, v in out:
        node = PropertyValue()
        node.Name, node.Value = 'nodepath', path
        a = provider.createInstanceWithArguments('com.sun.star.configuration.ConfigurationUpdateAccess', (node,))
        a.setPropertyValue(name, v)
        a.commitChanges()
    remember(now)


if __name__ == '__main__':
    if sys.argv[1:] == ['wine']:
        wine(True)
    elif sys.argv[1:] == ['office']:
        office()
    else:
        sys.exit(__doc__)
