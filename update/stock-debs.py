#!/usr/bin/env python3
"""stock-debs.py XUBUNTU.iso OUTDIR PACKAGE...: packages that stock Xubuntu brings and releases 8 to 22 had taken out (gdb, for Dr. Watson, since release 23).
make-update packs new packages from our own layer only, and these lie in the disc's own layers: made here, given to it with --debs OUTDIR. No root needed.

Release 23: gdb libbabeltrace1 libdebuginfod-common libdebuginfod1t64 libipt2 libsource-highlight-common libsource-highlight4t64"""
import glob, os, subprocess, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'target'))
import debfile  # noqa: E402

iso, out, names = sys.argv[1], sys.argv[2], sys.argv[3:]
if not names:
    sys.exit(__doc__)
os.makedirs(out, exist_ok=True)
with tempfile.TemporaryDirectory(dir='/var/tmp') as t:
    roots = []
    for layer in ('minimal.standard', 'minimal'):
        sq, root = '%s/%s.squashfs' % (t, layer), '%s/%s' % (t, layer)
        subprocess.run(['xorriso', '-osirrox', 'on', '-indev', iso, '-extract', '/casper/%s.squashfs' % layer, sq], check=True, stderr=subprocess.DEVNULL)
        subprocess.run(['unsquashfs', '-q', '-n', '-no-xattrs', '-d', root, sq, 'var/lib/dpkg'], check=True, stdout=subprocess.DEVNULL)
        want = []
        for n in names:
            for f in glob.glob('%s/var/lib/dpkg/info/%s*.list' % (root, n)):
                if os.path.basename(f)[:-5].split(':')[0] == n:
                    rows = open(f).read().splitlines()
                    folders = {os.path.dirname(x) for x in rows}               # a folder in the list would bring everything in it
                    want += [x[1:] for x in rows if len(x) > 2 and x not in folders]
        if want:
            with open(t + '/want', 'w') as f:
                f.write('\n'.join(want) + '\n')
            r = subprocess.run(['unsquashfs', '-q', '-n', '-f', '-no-xattrs', '-no-wildcards', '-d', root, '-extract-file', t + '/want', sq], capture_output=True, text=True)
            if r.returncode not in (0, 2):
                sys.exit('unsquashfs %d: %s%s' % (r.returncode, r.stdout[-600:], r.stderr[-600:]))
        os.unlink(sq)
        roots.append(root)
    bad = 0
    for n in names:
        f = debfile.repack(n, roots, out, {})
        print(n, f and os.path.getsize(f) or '!! not packed')
        bad += not f
sys.exit(bad)
