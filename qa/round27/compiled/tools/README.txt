Compiled files under the new name (round 27, helper "compiled")

Order after repo/rename/rename.py has renamed a tree:
 1. rename-binaries.py TREE          fonts (.ttf name table) and GRUB .pf2; everything else in the font is checked to stay identical.
 2. char array in winelook/patches/wine-*-paneless.patch: cascade_prop[] is spelled 'm','e','n','t','2','k' in single letters;
    rename.py cannot see it. It must read 'p','a','n','e','l','e','s','s' (win32u, UTF-16 window property).
 3. animations/tools/broot bash /p/qa/round27/compiled/tools/build-modules.sh paneless mod-new   20 GTK modules/plugins and paneless-winkey
    animations/tools/broot bash /p/qa/round27/compiled/tools/build-mo.sh mo-new                   19 .mo
    then copy /var/tmp/paneless-anim/mod-new/* and mo-new/* over the tree. broot = copy of the image's build root (W=...).
 4. marco, xfce4-panel, xfdesktop4 and wine-paneless-look: the parts' own build scripts, in broot and in the wine build folder
    (bw.sh); w2kapp32/64.exe with the command in w2kapp.c plus -lshlwapi.
 5. Do not run rename.py again over winelook/tools/build-wine-look-deb.sh, winelook/rootfs/usr/lib/paneless/wine/apply-look and this
    folder: they name the old package and the old folder on purpose.

Checks: scan-old-name.py ROOT; versions.sh (in broot); test-wine-look-deb.sh WBUILD NEW.deb OLD.deb... (install over the old package,
power cuts, removal, going back; needs only an unprivileged user); font-match.sh ROOT (fc-match list of an extracted image);
session-host.sh ROOT NAME OUT with session-desktop.sh or session-programs.sh as ROOT's /srv/sess.sh: pictures of a session in Xvfb,
once with the old image root and once with the renamed one, then compare.
