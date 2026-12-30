"""The security zones (Internet Options > Security). They are one setting of the browser, paneless.ie.zones, checked in section 4 of
/usr/lib/firefox/paneless.cfg and carried out by /usr/share/paneless/ie5/zones.sys.mjs. A zone can take something away from a Web site
(scripts, cookies, downloads, plug-in content, fonts, open forms); it can never allow more than the browser allows by itself."""
import json
import re

PREF = 'paneless.ie.zones'
ORDER = ('internet', 'intranet', 'trusted', 'restricted')
DEFAULT = {'internet': 2, 'intranet': 3, 'trusted': 4, 'restricted': 1}
KEYS = ('plugins', 'cookies', 'session', 'download', 'font', 'submit', 'script')
OK, NO = 0, 3
HIGH = dict.fromkeys(KEYS, NO) | {'submit': OK}
FREE = dict.fromkeys(KEYS, OK)

BAD = ('The site name you entered is not valid. You must use a valid protocol at the beginning of the name, such as http:// or https://.')
WILD = ('You have entered an invalid wildcard sequence.\nExamples of valid patterns:\n\t*://*.mysite.com\n\thttp://*.mysite.co.jp\n'
        '\thttp://157.54.23.41/\n\t*://157.54.100-200.*\nExamples of invalid patterns:\n\thttp://*.sub.mysite.edu\n\thttp://*')
TWO = re.compile(r'(co|com|net|org|gov|edu|ac|or|ne|go)\.[a-z]{2}')


def rules(z):
    """What a zone does: {key: 0 or 3}"""
    return dict(FREE, **z['custom']) if z['custom'] else dict(HIGH if z['level'] == 1 else FREE)


def site(s, https):
    """What was typed -> (address as the list shows it, None) or (None, message)"""
    s = s.strip()
    if '://' not in s:
        if re.match(r'[a-z]+:', s, re.I) and not re.match(r'[^:/]+:\d+(/|$)', s):
            return None, BAD
        s = ('https://' if https else '*://' if s.startswith('*') else 'http://') + s
    m = re.fullmatch(r'(https?|\*)://([^\s/?#@]+)([/?#]\S*)?', s, re.I)
    if not m:
        return None, WILD if '*' in s and re.match(r'(https?|\*)://', s, re.I) else BAD
    scheme, host = m.group(1).lower(), re.sub(r'\.(:\d+)?$', r'\1', m.group(2).lower())
    if https and scheme != 'https':
        return None, 'Sites added to this zone must use the  https:// prefix. This prefix assures a secure connection.'
    part = r'(?:\*|\d{1,3}(?:-\d{1,3})?)'
    if re.fullmatch(r'%s(?:\.%s){3}(:\d+)?' % (part, part), host):
        nums = [n for q in host.split(':')[0].split('.') for n in q.split('-') if n != '*']
        if not nums or any(int(n) > 255 for n in nums) or any(int(a) > int(b) for a, b in re.findall(r'(\d+)-(\d+)', host)):
            return None, WILD
    elif '*' in host:
        rest = host[2:].split(':')[0]
        labels = rest.split('.')
        if not host.startswith('*.') or '*' in rest or not (len(labels) == 2 or len(labels) == 3 and TWO.fullmatch('.'.join(labels[1:]))):
            return None, WILD
    elif not re.fullmatch(r'\[[0-9a-f:.]+\](:\d+)?|[^\s\[\]:"<>\\^`{|}%,;]+(:\d+)?', host):
        return None, BAD
    out = '%s://%s' % (scheme, host)
    return (out, None) if len(out) <= 300 else (None, BAD)


def bare(s):
    return re.sub(r':\d+$', '', s.split('://', 1)[1])


class Zones:
    def __init__(self, br, st):
        self.br = br
        try:
            o = json.loads(br.get([PREF])[PREF] or '{}')
        except (TypeError, ValueError):
            o = {}
        self.old = False
        self.z = {}
        for k in ORDER:
            s = o.get(k) or {}
            self.z[k] = {'level': s.get('level', DEFAULT[k]), 'custom': s.get('custom') or None, 'sites': list(s.get('sites') or []),
                         'https': s.get('https', k in ('trusted', 'intranet')), 'local': s.get('local', True), 'bypass': s.get('bypass', True)}
        if not o:                                            # lists made before the zones did anything; they count from the next OK or Apply on
            for k in ORDER[1:]:
                for t in st.get('sites_' + k, []) or []:
                    new, _bad = site(str(t), False)
                    if new and not self.where(new):
                        self.z[k]['sites'].append(new)
                        self.old = True
        self.was = json.dumps(self.z, sort_keys=True)

    def where(self, s):
        """The zone whose list has this site already"""
        return next((k for k in ORDER if any(bare(t) == bare(s) and (t.split(':')[0] == s.split(':')[0] or '*' in (t[0], s[0])) for t in self.z[k]['sites'])), None)

    def changed(self):
        return self.old or json.dumps(self.z, sort_keys=True) != self.was

    def value(self):
        out = {}
        for k in ORDER:
            z, o = self.z[k], {}
            if z['custom']:
                o['custom'] = z['custom']
            if z['level'] != DEFAULT[k]:
                o['level'] = z['level']
            if z['sites']:
                o['sites'] = z['sites']
            if z['https'] != (k in ('trusted', 'intranet')):
                o['https'] = z['https']
            for n in ('local', 'bypass'):
                if not z[n]:
                    o[n] = False
            if o:
                out[k] = o
        return json.dumps(out, sort_keys=True) if out else None

    def done(self):
        self.old, self.was = False, json.dumps(self.z, sort_keys=True)
