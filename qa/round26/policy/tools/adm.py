"""adm.py: reads Windows 2000's administrative templates (.adm) completely: every policy with its key, values, parts and explanation."""
import re


def load(path):
    raw = open(path, 'rb').read()
    text = (raw.decode('utf-16') if raw[:2] in (b'\xff\xfe', b'\xfe\xff') else raw.decode('cp1252')).replace('\r', '')
    cut = text.lower().index('[strings]')
    words = {}
    for line in text[cut:].split('\n')[1:]:
        m = re.match(r'\s*([^=;\s]+)\s*=\s*"?(.*?)"?\s*$', line)
        if m:
            words.setdefault(m[1].lower(), re.sub(' +', ' ', m[2].replace('\\n', '\n')))
    toks, skip = [], []
    for line in text[:cut].split('\n'):
        m = re.match(r'\s*#(if|endif)\s*(?:version\s*(\S+)\s*(\d+))?', line)
        if m:
            if m[1] == 'if':                                 # Group Policy of Windows 2000 is version 3
                skip.append(not {'<=': 3 <= int(m[3]), '>=': 3 >= int(m[3])}[m[2]])
            else:
                skip.pop()
            continue
        if not any(skip):
            for t in re.findall(r'"[^"]*"|\S+', line):
                if t[0] == ';':
                    break
                toks.append(t)
    return toks, words


def policies(path):
    toks, words = load(path)
    say = lambda x: words.get(x[2:].lower(), x[2:]) if x.startswith('!!') else x.strip('"')
    out, cats, cls, i = [], [], '', 0
    pol = part = None

    def value(at):
        """VALUE [NUMERIC] x, DELETE -> (value, next)"""
        if toks[at].upper() == 'NUMERIC':
            return int(toks[at + 1]), at + 2
        if toks[at].upper() == 'DELETE':
            return None, at + 1
        v = say(toks[at])
        return v, at + 1

    while i < len(toks):
        u, here = toks[i].upper(), part if part is not None else pol
        if u == 'CLASS':
            cls, i = toks[i + 1].upper(), i + 2
        elif u == 'CATEGORY':
            cats.append([say(toks[i + 1]), None])
            i += 2
        elif u == 'POLICY':
            pol = {'cls': cls, 'path': [c[0] for c in cats], 'title': say(toks[i + 1]), 'explain': '', 'name': None, 'on': 1, 'off': None, 'parts': [],
                   'key': next((c[1] for c in reversed(cats) if c[1]), None)}
            out.append(pol)
            i += 2
        elif u == 'END':
            w = toks[i + 1].upper()
            if w == 'CATEGORY':
                cats.pop()
            elif w == 'POLICY':
                pol = None
            elif w == 'PART':
                part = None
            i += 2
        elif u == 'KEYNAME':
            k = toks[i + 1].strip('"')
            if here is None:
                cats[-1][1] = k
            else:
                here['key'] = k
            i += 2
        elif u == 'EXPLAIN' and pol is not None:
            pol['explain'], i = say(toks[i + 1]), i + 2
        elif u == 'PART' and pol is not None:
            part = {'label': say(toks[i + 1]), 'kind': toks[i + 2].upper(), 'name': None, 'key': pol['key']}
            pol['parts'].append(part)
            i += 3
        elif u == 'VALUENAME':
            here['name'], i = toks[i + 1].strip('"'), i + 2
        elif u in ('VALUEON', 'VALUEOFF'):
            here[u[5:].lower()], i = value(i + 1)
        elif u in ('ACTIONLISTON', 'ACTIONLISTOFF', 'ACTIONLIST'):
            acts, i, key = [], i + 1, here['key']
            while not (toks[i].upper() == 'END' and toks[i + 1].upper() == u):
                w = toks[i].upper()
                if w == 'KEYNAME':
                    key, i = toks[i + 1].strip('"'), i + 2
                elif w == 'VALUENAME':
                    n, i = toks[i + 1].strip('"'), i + 2
                elif w == 'VALUE':
                    v, i = value(i + 1)
                    acts.append([key, n, v])
                else:
                    raise ValueError(toks[i:i + 5])
            i += 2
            if u == 'ACTIONLIST':
                part['items'][-1].append(acts)
            else:
                here['acts_' + u[10:].lower()] = acts
        elif u == 'ITEMLIST':
            part['items'], i = [], i + 1
            while not (toks[i].upper() == 'END' and toks[i + 1].upper() == 'ITEMLIST'):
                w = toks[i].upper()
                if w == 'NAME':
                    label = say(toks[i + 1])
                    v, i = value(i + 3)
                    part['items'].append([label, v])
                elif w == 'DEFAULT':
                    part['default'], i = part['items'][-1][1], i + 1
                elif w == 'ACTIONLIST':                      # an item that sets more values: none of ours
                    while toks[i].upper() != 'END':
                        i += 1
                    i += 2
                else:
                    raise ValueError(toks[i:i + 5])
            i += 2
        elif part is not None and u in ('DEFAULT', 'MIN', 'MAX', 'SPIN', 'MAXLEN', 'VALUEPREFIX'):
            v = toks[i + 1]
            part[u.lower()], i = (say(v) if u in ('DEFAULT', 'VALUEPREFIX') and not v.isdigit() else int(v)), i + 2
        elif part is not None and u in ('DEFCHECKED', 'REQUIRED', 'EXPLICITVALUE', 'ADDITIVE', 'TXTCONVERT', 'NOSORT', 'EXPANDABLETEXT'):
            part[u.lower()], i = True, i + 1
        elif u in ('CLIENTEXT', 'HELP'):
            i += 2
        else:
            raise ValueError('%s: %s' % (path, toks[max(0, i - 6):i + 4]))
    return out
