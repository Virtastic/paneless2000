#!/usr/bin/python3 -I
"""merge-part.py FOLDER [--write] [--base COMMIT]: takes the files of FOLDER/rootfs/ (and FOLDER/update/) into the project, three ways: several parts change the same files.
The base of a file is what its author started from: the version, among the project's own history (repository copy in /var/tmp/paneless-repo) and today's file, that is nearest to the author's
file. Without --write it only says what would happen. A conflict writes nothing at all."""
import difflib, glob, os, shutil, subprocess, sys, tempfile, time
top = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'); os.chdir(top)
REPO, SINCE, STATES = '/var/tmp/paneless-repo', '2026-12-26', '/var/tmp/paneless-update/merge-states'
part, write = sys.argv[1].rstrip('/'), '--write' in sys.argv
git = lambda *a: subprocess.run(['git', '-C', REPO, *a], capture_output=True)


def versions(f):
    """the file as it was in every commit of the last days, the oldest first, and as it is now"""
    out = []
    first = git('rev-list', '-1', '--before=' + SINCE, 'HEAD').stdout.decode().split()
    for c in first + git('log', '--reverse', '--format=%H', '--since=' + SINCE, '--', f).stdout.decode().split():
        r = git('show', c + ':' + f)
        if r.returncode == 0 and r.stdout not in out: out.append(r.stdout)
    # The project between two commits is not in that history: every part of this round carries the file as it was at its own merge, and --write keeps today's file in STATES.
    # Without them the nearest version is today's file itself, and a part's older copy silently replaces what was merged since (Print Preview was lost that way on 2026-12-28).
    for g in sorted(glob.glob('qa/round*/*/rootfs/' + f) + glob.glob(os.path.join(STATES, '*', f)), key=os.path.getmtime):
        if not g.startswith(part + '/') and not os.path.islink(g):
            v = open(g, 'rb').read()
            if v not in out: out.append(v)
    now = open(f, 'rb').read()
    return [v for v in out if v != now] + [now]


def nearest(vs, theirs):
    t = theirs.decode('utf-8', 'surrogateescape').splitlines()
    def d(v):
        return sum(1 for l in difflib.unified_diff(v.decode('utf-8', 'surrogateescape').splitlines(), t, n=0, lineterm='') if l[:1] in '+-')
    return min(reversed(vs), key=d)


jobs, bad = [], 0
for root in ('rootfs', 'update'):
    base = os.path.join(part, root)
    for d, dirs, files in os.walk(base):
        dirs[:] = [x for x in dirs if x != '__pycache__']
        for n in sorted(files) + [x for x in dirs if os.path.islink(os.path.join(d, x))]:
            src = os.path.join(d, n); dst = os.path.relpath(src, base if root == 'rootfs' else part)
            if os.path.islink(src): jobs.append(('link', src, dst, None)); continue
            theirs = open(src, 'rb').read()
            if not os.path.lexists(dst): jobs.append(('new', src, dst, theirs)); continue
            ours = open(dst, 'rb').read()
            if ours == theirs or '--skip=' + n in sys.argv: continue      # --skip=NAME: settled by hand
            if b'\0' in theirs or b'\0' in ours:
                jobs.append(('BINARY', src, dst, theirs)); continue
            b = nearest(versions(dst), theirs)
            if b == ours: jobs.append(('changed', src, dst, theirs)); continue
            with tempfile.TemporaryDirectory() as t:
                p = []
                for name, data in (('project', ours), ('base', b), (os.path.basename(part), theirs)):
                    p.append(os.path.join(t, name)); open(p[-1], 'wb').write(data)
                r = subprocess.run(['git', 'merge-file', '-p', *p], capture_output=True)
            if r.returncode: bad += 1; os.makedirs('/var/tmp/paneless-update/conflicts', exist_ok=True); open('/var/tmp/paneless-update/conflicts/' + dst.replace('/', '%'), 'wb').write(r.stdout)
            jobs.append(('CONFLICT' if r.returncode else 'merged', src, dst, r.stdout))
for what, src, dst, _d in jobs: print('%-8s %s' % (what, dst))
if not write: sys.exit(bool(bad))
if bad: sys.exit('%d conflicts: nothing written; see /var/tmp/paneless-update/conflicts' % bad)
state = os.path.join(STATES, time.strftime('%Y%m%d-%H%M%S'))
for what, src, dst, data in jobs:
    if os.path.isfile(dst) and not os.path.islink(dst): os.makedirs(os.path.dirname(os.path.join(state, dst)), exist_ok=True); shutil.copy2(dst, os.path.join(state, dst))
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if what == 'link':
        if os.path.lexists(dst): os.unlink(dst)
        os.symlink(os.readlink(src), dst); continue
    if os.path.islink(dst): os.unlink(dst)                    # a link that becomes a file: never write through it into its target
    open(dst, 'wb').write(data); shutil.copymode(src, dst)
print('written:', len(jobs))
for what, src, dst, data in jobs:                               # and as it is after the merge: what the next author starts from
    if what in ('merged', 'changed', 'new'): f = os.path.join(state + 'b', dst); os.makedirs(os.path.dirname(f), exist_ok=True); shutil.copy2(dst, f)
