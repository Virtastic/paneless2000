"""Build the self-made test packages (no downloads): pinballpro_1.2.0_all.deb (.desktop, icon,
copyright/licence, /usr/bin script) and PixelPad-2.1-x86_64.AppImage (AppImage-like executable that
answers --appimage-extract like a type-2 AppImage).  usage: make_test_pkgs.py OUTDIR ICON.png"""
import io, os, sys, tarfile, time, gzip, shutil
out, icon = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
NOW = int(time.time())

def tar_gz(files):
    bio = io.BytesIO()
    with tarfile.open(fileobj=bio, mode='w:gz', format=tarfile.GNU_FORMAT) as t:
        dirs = set()
        for path, data, mode in files:
            parts = path.strip('./').split('/')[:-1]
            for i in range(1, len(parts) + 1):
                d = './' + '/'.join(parts[:i])
                if d not in dirs:
                    dirs.add(d); ti = tarfile.TarInfo(d); ti.type = tarfile.DIRTYPE; ti.mode = 0o755; ti.mtime = NOW; t.addfile(ti)
            ti = tarfile.TarInfo(path); ti.size = len(data); ti.mode = mode; ti.mtime = NOW
            t.addfile(ti, io.BytesIO(data))
    return bio.getvalue()

def ar(members):
    b = b'!<arch>\n'
    for name, data in members:
        b += ('%-16s%-12d%-6d%-6d%-8s%-10d`\n' % (name, NOW, 0, 0, '100644', len(data))).encode()
        b += data + (b'\n' if len(data) % 2 else b'')
    return b

ico = open(icon, 'rb').read()
lic = b"""Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/
Upstream-Name: Pinball Pro
Source: PANELESS test package

Files: *
Copyright: 2026 PANELESS Test Software
License: MIT
 Permission is hereby granted, free of charge, to any person obtaining a copy
 of this software and associated documentation files (the "Software"), to deal
 in the Software without restriction, including without limitation the rights
 to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
 copies of the Software, and to permit persons to whom the Software is
 furnished to do so, subject to the following conditions:
 .
 The above copyright notice and this permission notice shall be included in all
 copies or substantial portions of the Software.
 .
 THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
 IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
 FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT.
"""
desk = b"""[Desktop Entry]
Type=Application
Name=Pinball Pro
Comment=PANELESS test program
Exec=pinballpro
Icon=pinballpro
Categories=Utility;
"""
script = b"#!/bin/sh\nexec zenity --info --title='Pinball Pro' --text='Pinball Pro 1.2.0 is installed.'\n"
data = tar_gz([('./usr/bin/pinballpro', script, 0o755),
               ('./usr/share/applications/pinballpro.desktop', desk, 0o644),
               ('./usr/share/icons/hicolor/48x48/apps/pinballpro.png', ico, 0o644),
               ('./usr/share/doc/pinballpro/copyright', lic, 0o644)])
control = b"""Package: pinballpro
Version: 1.2.0
Architecture: all
Maintainer: PANELESS Test Software <test@example.invalid>
Installed-Size: 64
Depends: zenity
Section: games
Priority: optional
Description: Pinball Pro (PANELESS test package)
 Tiny package used to test the PANELESS Setup Wizard.
"""
ctl = tar_gz([('./control', control, 0o644)])
open(os.path.join(out, 'pinballpro_1.2.0_all.deb'), 'wb').write(
    ar([('debian-binary', b'2.0\n'), ('control.tar.gz', ctl), ('data.tar.gz', data)]))

# AppImage-like executable: shell script carrying a payload tarball
payload = tar_gz([('./PixelPad.desktop', b"[Desktop Entry]\nType=Application\nName=PixelPad\nComment=PANELESS AppImage test\n"
                   b"Exec=PixelPad %F\nIcon=pixelpad\nCategories=Graphics;\nX-AppImage-Version=2.1\n", 0o644),
                  ('./pixelpad.png', ico, 0o644), ('./.DirIcon', ico, 0o644)])
import base64
sh = ("#!/bin/sh\n# AppImage-like test executable (PANELESS pkginstall QA)\n"
      "if [ \"$1\" = --appimage-extract ]; then mkdir -p squashfs-root; "
      "sed -n '/^__PAYLOAD__$/,$p' \"$0\" | tail -n +2 | base64 -d | tar -xz -C squashfs-root; exit 0; fi\n"
      "exec zenity --info --title=PixelPad --text='PixelPad 2.1 (AppImage) is running.'\nexit 0\n__PAYLOAD__\n").encode()
open(os.path.join(out, 'PixelPad-2.1-x86_64.AppImage'), 'wb').write(sh + base64.encodebytes(payload))
os.chmod(os.path.join(out, 'PixelPad-2.1-x86_64.AppImage'), 0o755)
print('ok')
