#!/usr/bin/python3
"""redo the two build-script edits on fresh private copies (the tree's build scripts change during the day)"""
import shutil
P = __file__.rsplit('/perf/tools/', 1)[0]
W = '/tmp/paneless-scratch/perf/src'
for f, old, new in (
    ('build.sh', 'rsync -a "$HERE/installer/rootfs" "$STAGE/installer/"\n',
     'rsync -a "$HERE/installer/rootfs" "$STAGE/installer/"\nmkdir -p "$STAGE/perf" && cp -a "$HERE/perf/rootfs" "$STAGE/perf/"\n'),
    ('chroot-setup.sh', '\nlog "cleanup"\n', '''
log "perf: PNG colour profiles, cached bytecode, quick Python start (keep last: works on every file of ours)"
cp -a "$S/perf/rootfs/." /
chmod 755 /usr/lib/paneless/pyrun /usr/local/lib/paneless/perf/finalize.py
python3 -B /usr/local/lib/paneless/perf/finalize.py

log "cleanup"
''')):
    s = open(P + '/' + f).read()
    assert s.count(old) == 1, (f, s.count(old))
    for d in 'ab':
        shutil.copy2(P + '/' + f, '%s/%s/%s' % (W, d, f))
    open('%s/b/%s' % (W, f), 'w').write(s.replace(old, new))
