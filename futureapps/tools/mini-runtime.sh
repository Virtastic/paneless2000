#!/bin/bash
# inside the harness (PK="flatpak gtk3 gtk4 qt5 qt6"): a small Flatpak runtime (org.paneless.Platform) made of the image's own
# libraries and demos, plus one app per toolkit, installed --user from a local repository. No downloads.
B=/tmp/t/fp; rm -rf $B; mkdir -p $B; cd $B || exit 1
A=x86_64-linux-gnu; L=/usr/lib/$A
BINS="/usr/bin/bash /usr/bin/env /usr/bin/ls /usr/bin/cat /usr/bin/fc-match /usr/bin/fc-cache /usr/bin/gtk3-widget-factory /usr/bin/gtk4-widget-factory /usr/bin/adwaita-1-demo $L/qt5/examples/widgets/widgets/styles/styles $L/qt5/examples/widgets/styles/styles /usr/libexec/flatpak-xdg-utils/flatpak-spawn /usr/bin/prlimit /usr/bin/true"
X=$(ls $L/gdk-pixbuf-2.0/*/loaders/*.so $L/qt5/plugins/{platforms,styles,xcbglintegrations,imageformats}/*.so $L/libnss_files.so.2 $(find /usr/libexec/glycin-loaders -type f) 2>/dev/null)
flatpak build-init --type=runtime --arch=x86_64 rt org.paneless.Platform org.paneless.Sdk org.paneless.Platform 1 >/dev/null 2>&1 || { mkdir -p rt/files; printf '[Runtime]\nname=org.paneless.Platform\nruntime=org.paneless.Platform/x86_64/1\nsdk=org.paneless.Sdk/x86_64/1\n' > rt/metadata; }
R=rt/files; mkdir -p rt/usr $R/bin $R/lib64 $R/lib/$A $R/share $R/etc
ls rt
cpl(){ for f in $(ldd $BINS $X 2>/dev/null | grep -o '/[^ )]*' | sort -u); do case $f in *ld-linux*) cp -L $f $R/lib64/;; /tmp*|*:) ;; *) cp -nL $f $R/lib/$A/;; esac; done; }
cpl; for b in $BINS; do [ -f $b ] && cp -L $b $R/bin/$(basename $b); done; ln -s bash $R/bin/sh; ln -s lib64 $R/lib64/none 2>/dev/null
mkdir -p $R/lib/$A/qt5 $R/lib/$A/gdk-pixbuf-2.0; cp -aL $L/gdk-pixbuf-2.0/. $R/lib/$A/gdk-pixbuf-2.0/; mkdir -p $R/lib/$A/qt5/plugins; cp -aL $L/qt5/plugins/{platforms,styles,xcbglintegrations,imageformats} $R/lib/$A/qt5/plugins/ 2>/dev/null
mkdir -p $R/share/glib-2.0 $R/share/icons $R/share/fonts/truetype; cp -aL /usr/share/glib-2.0/schemas $R/share/glib-2.0/; cp -aL /usr/share/icons/hicolor $R/share/icons/; cp -aL /usr/share/mime $R/share/; cp -aL /usr/share/X11 $R/share/ 2>/dev/null
cp -aL /usr/share/fontconfig $R/share/; mkdir -p $R/etc/fonts/conf.d; cp -L /etc/fonts/fonts.conf $R/etc/fonts/
# a runtime's own fonts.conf: its fonts plus the host's, as in the freedesktop runtime
printf '<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd"><fontconfig><include ignore_missing="yes">/run/host/font-dirs.xml</include></fontconfig>\n' > $R/etc/fonts/conf.d/50-flatpak.conf
printf '%s\n' /usr/lib/$A > $R/etc/ld.so.conf; cp -aL $L/gtk-3.0 $L/gtk-4.0 $R/lib/$A/ 2>/dev/null
mkdir -p $R/libexec; cp -aL /usr/libexec/glycin-loaders $R/libexec/; cp -aL /usr/share/glycin-loaders $R/share/
du -sh $R; rm -rf rt/usr; mv $R rt/usr 2>/dev/null; mkdir -p rt/files
ostree --version >/dev/null 2>&1; flatpak build-finish rt >/dev/null 2>&1; flatpak build-export --runtime repo rt 1 2>&1 | tail -3
for a in "Gtk3:gtk3-widget-factory" "Gtk4:adwaita-1-demo" "Gtk4w:gtk4-widget-factory" "Qt5:styles"; do n=${a%%:*}; c=${a#*:}
  mkdir -p app$n/files/bin app$n/export; printf '#!/bin/sh\nexport LD_LIBRARY_PATH=/usr/lib/x86_64-linux-gnu XDG_DATA_DIRS=/app/share:/usr/share:/run/host/user-share:/run/host/share QT_PLUGIN_PATH=/usr/lib/x86_64-linux-gnu/qt5/plugins XCURSOR_PATH=/run/host/user-share/icons:/run/host/share/icons\nexec %s "$@"\n' $c > app$n/files/bin/run; chmod 755 app$n/files/bin/run
  printf '[Application]\nname=org.paneless.%s\nruntime=org.paneless.Platform/x86_64/1\nsdk=org.paneless.Sdk/x86_64/1\ncommand=run\n\n[Context]\nsockets=x11;\nshared=ipc;\n' $n > app$n/metadata
  flatpak build-export repo app$n 1 2>&1 | tail -1; done
flatpak remote-add --user --no-gpg-verify local repo; for n in Gtk3 Gtk4 Gtk4w Qt5; do flatpak install --user -y --noninteractive local org.paneless.$n//1 2>&1 | tail -2; done
flatpak list --user; echo DONE
