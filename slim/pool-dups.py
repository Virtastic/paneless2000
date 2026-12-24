#!/usr/bin/env python3
"""pool-dups.py ISO-ROOT DPKG-STATUS: the .deb files on the disc that Setup never needs, one path per line.

Ubuntu's disc carries about 1 GB of install packages (/pool), nearly all of them already installed in the system it copies, in the same
version: apt never fetches those. The log of a real installation shows only the start-up loader coming from the disc. Whatever is not
installed (boot loader, dm-crypt, LVM, ...) stays. The signed lists in /dists are left as they are."""
import glob, re, sys

iso, status = sys.argv[1].rstrip('/'), sys.argv[2]


def stanzas(p): return [dict(re.findall(r'^([A-Za-z-]+): (.*)$', b, re.M)) for b in open(p, errors='surrogateescape').read().split('\n\n') if b.strip()]


have = {(d['Package'], d['Architecture'], d['Version']) for d in stanzas(status) if d.get('Status') == 'install ok installed'}
n = size = 0
seen = set()
for f in sorted(glob.glob(iso + '/dists/*/*/binary-amd64/Packages')):
    for d in stanzas(f):
        if d['Filename'] in seen: continue
        seen.add(d['Filename'])
        if (d['Package'], d['Architecture'], d['Version']) in have:
            print('/' + d['Filename'].lstrip('./')); n += 1; size += int(d['Size'])
assert n > 50, 'package lists on the disc not found'
print('pool-dups: %d of %d packages on the disc are installed already, %d MB' % (n, len(seen), size // 10**6), file=sys.stderr)
