"""make_policies.py SYSTEM.ADM OUT.json: the policies of Windows 2000 that something in this system obeys, with the CD's own names,
places and explanations. A new one needs a program that asks policy.py for it; never list one that nothing reads."""
import json, re, sys
ACT = ('NoRecentDocsMenu NoFavoritesMenu NoSMHelp NoRun ForceStartMenuLogOff StartMenuLogOff NoClose NoSetTaskbar Intellimenus NoDispCPL DisableCMD '
       'DisableRegistryTools DisableTaskMgr RestrictAuthorMode').split()
TASKS = {'Property Pages': 'TaskPropertyPages', 'Execution': 'TaskExecution', 'Task Creation': 'TaskCreation', 'Task Deletion': 'TaskDeletion'}
raw = open(sys.argv[1], 'rb').read()
s = raw.decode('utf-16' if raw[:2] in (b'\xff\xfe', b'\xfe\xff') else 'latin1')
cut, st = s.lower().index('[strings]'), {}
for l in s[cut:].splitlines():
    m = re.match(r'\s*([\w\-]+)\s*=\s*"(.*)"\s*$', l)
    if m: st[m[1].lower()] = m[2]
path, cls, out, cur = [], '', [], None
for l in s[:cut].splitlines():
    t = l.strip()
    if t.upper().startswith('CLASS '): cls = t[6:].strip().upper()
    m = re.match(r'CATEGORY\s+!!([\w\-]+)', t, re.I)
    if m: path.append(st.get(m[1].lower(), m[1]))
    if re.match(r'END CATEGORY', t, re.I): path.pop()
    m = re.match(r'POLICY\s+!!([\w\-]+)', t, re.I)
    if m: cur = {'path': list(path), 'title': st.get(m[1].lower(), m[1]), 'explain': '', 'name': ''}
    if cur and cls == 'USER':
        m = re.match(r'EXPLAIN\s+!!([\w\-]+)', t, re.I)
        if m: cur['explain'] = re.sub(' +', ' ', st.get(m[1].lower(), '').replace('\\n', '\n'))
        m = re.match(r'VALUENAME\s+"?([^"]+)"?', t, re.I)
        if m and not cur['name']: cur['name'] = m[1].strip()
        if re.match(r'END POLICY', t, re.I):
            n = cur['name']
            if n in ACT or n in TASKS and 'Task Scheduler' in path:
                cur['name'] = TASKS.get(n, n)
                if n == 'DisableCMD': cur['choice'] = [st['disablecmdscripts'], [[2, st['disablecmd_no']], [1, st['disablecmd_yes']]]]
                out.append(cur)
            cur = None
json.dump(out, open(sys.argv[2], 'w'), indent=1)
print(len(out), 'policies;', sorted(set(ACT) | set(TASKS.values()) ^ {o['name'] for o in out}) and [x for x in ACT + list(TASKS.values()) if x not in {o['name'] for o in out}])
