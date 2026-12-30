#!/usr/bin/python3 -I
"""wine-startup - what Windows programs want to have started at log on, as Windows 2000 does it after the desktop is there.

  wine-startup.py               at log on (autostart paneless-wine-startup.desktop): RunOnce and Run of the machine, Run and RunOnce of the user
  wine-startup.py item FILE     a shortcut in Start > Programs > Startup: at log on after the desktop, from the menu at once

Wine itself only does HKLM\\RunOnce, whenever its server starts, and forgets %VARIABLE% entries there.  Nothing here costs time when
there is nothing to start: the keys are read from the registry files, Wine is not started for that.
RunOnce entries (an installer that goes on after "You must restart your computer") run one after the other, the others side by side.
"""
import os
import re
import subprocess
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import winreg_file as R  # noqa: E402

PFX = os.environ.get('PANELESS_WINEPREFIX') or os.environ.get('WINEPREFIX') or os.path.join(os.path.expanduser('~'), '.wine')
RUNNER = '/usr/lib/paneless/wine/paneless-wine'
CV = 'software\\microsoft\\windows\\currentversion\\'
CV32 = 'software\\wow6432node\\microsoft\\windows\\currentversion\\'
QUIET = 3                 # s the desktop gets after its parts are there
LONGEST = 45              # s to wait for them
ONCE = 1800               # s a RunOnce entry may keep the next one waiting


def log(text):
    d = os.path.join(os.environ.get('XDG_STATE_HOME') or os.path.join(os.path.expanduser('~'), '.local/state'), 'paneless')
    try:
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, 'wine.log'), 'a') as f:
            f.write('%s startup: %s\n' % (time.strftime('%F %T'), text))
    except OSError:
        pass


def age(name):
    """seconds since the oldest process of this user with that name started, None if there is none"""
    up, tick, best = float(open('/proc/uptime').read().split()[0]), os.sysconf('SC_CLK_TCK'), None
    for p in os.listdir('/proc'):
        if p.isdigit():
            try:
                if os.stat('/proc/' + p).st_uid != os.getuid():
                    continue
                with open('/proc/%s/stat' % p) as f:
                    s = f.read()
            except OSError:
                continue
            if s[s.index('(') + 1:s.rindex(')')] == name[:15]:
                a = up - int(s.rsplit(')', 1)[1].split()[19]) / tick
                best = a if best is None or a > best else best
    return best


def settle():
    """log on is over when taskbar and desktop have been there for a moment; long after it this returns at once"""
    end = time.monotonic() + LONGEST
    while time.monotonic() < end:
        ages = [age('xfce4-panel'), age('xfdesktop')]
        if None not in ages and min(ages) >= QUIET:
            return
        time.sleep(0.5)


def entries(which):
    """[(hive, key, value name, command)] of Run or RunOnce, in the order Windows takes them"""
    out, seen = [], set()
    for fn, hive, keys in (('system.reg', 'HKLM', (CV, CV32)), ('user.reg', 'HKCU', (CV,))):
        got = R.read(os.path.join(PFX, fn), [k + which for k in keys])
        for k in keys:
            key = got.get(k + which)
            for name, kind, data in (key.values.values() if key else ()):
                if kind not in ('sz', 'expand') or not data.strip() or (hive, name.lower(), data) in seen:
                    continue
                seen.add((hive, name.lower(), data))
                out.append((hive, key.name, name, data))
    return out


def argv(paths, line):
    """the command as words; a program that is not there any more is left out silently, as in Windows"""
    got = R.command(paths, line)
    if got:
        return [got[1] if re.search(r'\.\w{2,3}$', got[1]) else got[1] + '.exe'] + got[2], got[0]
    return None, None


def environment():
    out = subprocess.run([RUNNER, 'env'], capture_output=True, text=True).stdout
    env = dict(os.environ)
    import shlex
    for w in shlex.split(out):
        n, eq, v = w.partition('=')
        if eq:
            env[n] = v
    return env


def start(paths, env, what):
    hive, key, name, line = what
    words, prog = argv(paths, line)
    if not words:
        log('%s: not found: %s' % (name, line))
        return None
    cwd = os.path.dirname(prog)
    if prog.lower().endswith(('.exe', '.com', '.scr')):
        cmd = ['wine'] + words
    else:
        cmd = ['wine', 'start', '/unix', prog] + words[1:]        # a document or batch file
    log('%s: %s' % (name, line))
    return subprocess.Popen(cmd, env=env, cwd=cwd if os.path.isdir(cwd) else None, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, start_new_session=True)


def names_now(env, hive, key):
    """the values a RunOnce key has at this moment (asks Wine itself)"""
    out = subprocess.run(['wine', 'reg', 'query', '%s\\%s' % (hive, key)], env=env, capture_output=True, text=True, errors='replace').stdout
    return {m.group(1).lower() for m in re.finditer(r'^\s{4}(.*?)\s{4}REG_\w+', out, re.M)}


def run_once(paths, env, items):
    """Wine's own start (wineboot) has already done the plain entries of the machine; every entry goes before it runs, as in Windows
    ("!" before its name: after it ran)"""
    if not items:
        return
    left = {(h, k): names_now(env, h, k) for h, k in {(h, k) for h, k, _n, _c in items}}
    for it in items:
        hive, key, name, line = it
        there = name.lower() in left[hive, key]
        if not there and not (hive == 'HKLM' and it in EXPAND):
            continue                                            # done by Wine
        late = name.startswith('!')
        rm = ['wine', 'reg', 'delete', '%s\\%s' % (hive, key), '/v', name, '/f']
        if there and not late:
            subprocess.run(rm, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        p = start(paths, env, it)
        if p:
            try:
                p.wait(ONCE)
            except subprocess.TimeoutExpired:
                pass
        if there and late:
            subprocess.run(rm, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


EXPAND = set()


def main():
    if not os.path.isfile(os.path.join(PFX, 'system.reg')) or os.path.exists(os.path.join(PFX, '.paneless-creating')):
        return 0
    if sys.argv[1:2] == ['item'] and len(sys.argv) == 3:
        settle()
        os.execv(RUNNER, [RUNNER, 'open', sys.argv[2]])
    once, run = entries('runonce'), entries('run')
    for fn in ('system.reg',):                                  # %VARIABLES%: Wine deletes such an entry without running it
        for k in R.read(os.path.join(PFX, fn), [CV + 'runonce', CV32 + 'runonce']).values():
            for name, kind, data in k.values.values():
                if kind == 'expand':
                    EXPAND.add(('HKLM', k.name, name, data))
    if not once and not run:
        return 0
    settle()
    if subprocess.run([RUNNER, 'prefix']).returncode:
        return 1
    env, paths = environment(), R.Paths(PFX)
    run_once(paths, env, [e for e in once if e[0] == 'HKLM'])
    started = [p for p in (start(paths, env, e) for e in run) if p]
    run_once(paths, env, [e for e in once if e[0] == 'HKCU'])
    if once or started:
        subprocess.Popen([RUNNER, 'sync'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
