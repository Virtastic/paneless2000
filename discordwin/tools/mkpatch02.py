#!/usr/bin/python3
"""Rebuilds patches/02 (build.sh, chroot-setup.sh) against the current tree. Called by mkpatch.sh, from the top of the tree."""
import difflib

out = []


def patch(f, mark, new, after):
    a = open(f).read()
    assert a.count(mark) == 1, (f, mark)
    b = a.replace(mark, mark + new if after else new + mark)
    out.extend(difflib.unified_diff(a.splitlines(True), b.splitlines(True), 'a/' + f, 'b/' + f))


patch('build.sh', 'mkdir -p "$STAGE/shellfolders" && cp -a "$HERE/shellfolders/rootfs" "$STAGE/shellfolders/"\n',
      'mkdir -p "$STAGE/discordwin" && rsync -a --exclude __pycache__ "$HERE/discordwin/rootfs" "$STAGE/discordwin/"\n', True)
patch('chroot-setup.sh', 'log "futureapps: programs installed later', '''\
log "discordwin: Discord's own web app, unchanged, in a program window of its own (nothing is downloaded)"
cp -a "$S/discordwin/rootfs/." /         # after logon-browser/ and inetcpl/ (paneless.cfg), pkginstall/ (arp.d) and tray/ (trayconf.py)
chmod 755 /usr/local/bin/paneless-discord /usr/lib/paneless/discord/discord_dialogs.py /usr/lib/paneless/arp.d/discord
gtk-update-icon-cache -f -t -q /usr/share/icons/hicolor || true
update-desktop-database -q /usr/share/applications || true

''', False)
open('discordwin/patches/02-build-stage-discordwin.patch', 'w').write(''.join(out))
