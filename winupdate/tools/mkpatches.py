#!/usr/bin/env python3
"""mkpatches.py: write winupdate/patches/*.patch against the current tree (reads the tree, changes nothing in it).
Run again after other work was merged; every patch applies on its own and in sequence with patch -p1."""
import difflib, os, sys
W = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); P = os.path.dirname(W)

def rep(s, old, new):
    if s.count(old) != 1:
        sys.exit('anchor found %d times: %r' % (s.count(old), old))
    return s.replace(old, new)

def launcher(s):       # beside "users"/"timedate": shell3/'s patch 08 edits the lines at the end of both lists
    s = rep(s, '  paneless-cpl2 intl [TAB] ', '  paneless-cpl2 wuaucpl         Automatic Updates (apt timers, unattended-upgrades; winupdate/)\n  paneless-cpl2 intl [TAB] ')
    return rep(s, "    'intl': ('intl', 'RegionalOptions'),\n", "    'wuaucpl': ('wuaucpl', 'AutomaticUpdates'),\n    'intl': ('intl', 'RegionalOptions'),\n")

def folder(s):
    i = s.index('"file": "timedate.desktop"'); i = s.rindex('    {\n', 0, i)
    return s[:i] + '''    {
      "file": "wuaucpl.desktop",
      "name": "Automatic Updates",
      "description": "Configures Automatic Updates",
      "icon": "paneless-wuaucpl",
      "exec": "paneless-cpl2 wuaucpl"
    },
''' + s[i:]

def build(s):
    a = 'mkdir -p "$STAGE/pkginstall" && cp -a "$HERE/pkginstall/rootfs" "$STAGE/pkginstall/"\n'
    return rep(s, a, a + 'mkdir -p "$STAGE/winupdate" && rsync -a --exclude __pycache__ "$HERE/winupdate/rootfs" "$STAGE/winupdate/"\n')

def setup(s):
    a = 'log "GTK3 theme: drop CSS the GTK parser rejects'
    return rep(s, a, '''log "winupdate: Windows Update web site over PackageKit, snaps, Flatpaks and firmware; Automatic Updates in Control Panel"
for p in python3-apt packagekit fwupd unattended-upgrades; do       # all in the stock layers; only a missing one is added
  dpkg-query -W -f='${Status}' "$p" 2>/dev/null | grep -q 'ok installed' \\
    || apt-get "${APT[@]}" install -y -qq --no-install-recommends "$p" >/dev/null || echo "  !! winupdate package missing: $p"
done
cp -a "$S/winupdate/rootfs/." /          # after everyday/ (replaces its paneless-windowsupdate), cpl2/ and pkginstall/
chmod 755 /usr/local/bin/paneless-windowsupdate /usr/lib/paneless/winupdate/{app.py,aptinfo,sources,helper}
chown -R root:root /usr/lib/paneless/winupdate /usr/share/polkit-1/actions/org.paneless.winupdate.policy
python3 -m compileall -q /usr/lib/paneless/winupdate /usr/lib/paneless/cpl2
fc-cache -f >/dev/null 2>&1 || true
gtk-update-icon-cache -qf /usr/share/icons/Win2K || true

''' + a)

JOBS = [('01-cpl2-launcher.patch', 'cpl2/rootfs/usr/local/bin/paneless-cpl2', launcher),
        ('02-control-panel-entry.patch', 'cpl2/rootfs/usr/share/paneless/Control Panel/.paneless-folder.json', folder),
        ('03-build-stage.patch', 'build.sh', build), ('04-chroot-setup.patch', 'chroot-setup.sh', setup)]
os.makedirs(W + '/patches', exist_ok=True)
for name, f, fn in JOBS:
    old = open(os.path.join(P, f), encoding='utf-8').read(); new = fn(old)
    d = ''.join(difflib.unified_diff(old.splitlines(True), new.splitlines(True), 'a/' + f + '\t', 'b/' + f + '\t'))
    open(os.path.join(W, 'patches', name), 'w', encoding='utf-8').write(d); print(name, d.count('\n+') - 1, 'lines added')
