import sys
b=sys.argv[1]+'/'
def sub(f,o,n):
    s=open(b+f).read(); assert s.count(o)==1,(f,o[:60],s.count(o)); open(b+f,'w').write(s.replace(o,n))
sub('chroot-setup.sh','''log "office: LibreOffice as Word / Excel / PowerPoint 2000"
''','''log "keys: Windows 2000 keyboard shortcuts, menu/dialog keys, edit menus"
cp -a "$S/keys/rootfs/." /              # after deskmenu/, everyday/, startmenu/ and security/
chmod 755 /usr/local/bin/paneless-winkey /usr/local/bin/paneless-utilman /usr/local/lib/paneless/keys/keys-setup
if command -v gcc >/dev/null && pkg-config --exists gtk+-3.0 2>/dev/null; then
  gcc -shared -fPIC -O2 -Wall $(pkg-config --cflags gtk+-3.0) -o /usr/local/lib/paneless/keys/libpaneless-keys.so \\
      /usr/local/lib/paneless/keys/paneless-keys-module.c $(pkg-config --libs gtk+-3.0) || true   # prebuilt .so shipped
fi
glib-compile-schemas /usr/share/glib-2.0/schemas

log "office: LibreOffice as Word / Excel / PowerPoint 2000"
''')
sub('build.sh','''rsync -a --exclude screenshots --exclude tools --exclude refs --exclude patches "$HERE/deskmenu/" "$STAGE/deskmenu/"
''','''rsync -a --exclude screenshots --exclude tools --exclude refs --exclude patches "$HERE/deskmenu/" "$STAGE/deskmenu/"
rsync -a --exclude screenshots --exclude tools --exclude refs --exclude patches --exclude prebuilt "$HERE/keys/" "$STAGE/keys/"
''')
