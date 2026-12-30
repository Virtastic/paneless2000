#!/usr/bin/env python3
"""compare.py UPDATED.jsonl FRESH.jsonl: two snapshots of tests/vm/snap.py. Prints every path that differs, grouped, with what is known about it."""
import json, re, sys, collections
A, B = ({(r := json.loads(l))[0]: r[1:] for l in open(f)} for f in sys.argv[1:3])
WHY = [('accounts and their files', r'^/home/|^/etc/(passwd|group|shadow|gshadow|subuid|subgid)-?$|^/var/(mail|lib/(AccountsService|lightdm|sddm))'), ('the update\'s own program', r'/paneless/update(/|$)|paneless-update|paneless-user-update|svcpack\.log|arp\.d/update|org\.paneless\.update|/paneless/release$|windows-2000-update'),
       ('left out: Setup only', r'/paneless/installer/|paneless-setup$'), ('changed by its own service at a start', r'^/etc/fwupd/fwupd\.conf$|^/var/lib/chrony/|^/var/lib/paneless/reapply\.state$'), ('made on each machine', r'^/etc/(machine-id|hostname|hosts|fstab|adjtime|ld\.so\.cache|mtab|\.pwd\.lock|cups|\.updated)|^/var/lib/(systemd|dbus|NetworkManager|colord|update-notifier|PackageKit|upower|bluetooth|fwupd|private|logrotate|plymouth|ubuntu-|apt/|dpkg/(lock|triggers|updates)|cloud|command-not-found|man-db|snapd|power|tlp|gdm|flatpak|geoclue|udisks2|alsa|cups|swcatalog|app-info|boltd|usbmuxd|grub|shim|sudo|unattended|os-prober)|^/boot/efi|^/boot/grub/(grubenv|x86_64-efi|fonts|locale)|^/etc/ssh|^/etc/ssl/private|^/var/(spool|backups|crash|lib/polkit)|/__pycache__(/|$)|^/root|^/lost\+found|\.dir-locals'),
       ('test hook', r'serial-getty|^/opt/(ownprog|probe)|^/etc/paneless-own'), ('package database', r'^/var/lib/dpkg|^/var/lib/apt'), ('boot files', r'^/boot')]
out = collections.defaultdict(list)
for p in sorted(set(A) | set(B)):
    a, b = A.get(p), B.get(p)
    if a == b: continue
    kind = 'only in the updated one' if b is None else 'only in the fresh one' if a is None else 'contents' if a[4] != b[4] or a[0] != b[0] else 'mode or owner %s -> %s' % (a[1:4], b[1:4])
    out[next((w for w, r in WHY if re.search(r, p)), '!! NOT EXPLAINED')].append('%s: %s' % (p, kind))
for w, l in sorted(out.items(), key=lambda x: x[0]):
    print('%s: %d' % (w, len(l)))
    for x in (l if w.startswith('!!') or '-v' in sys.argv else []): print('   ', x)
