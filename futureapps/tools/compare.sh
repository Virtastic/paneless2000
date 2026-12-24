#!/bin/bash
# compare-*.png: real Windows 2000 screenshots (refs/) next to harness screenshots. O = folder of raw screenshots, C = scratch
set -e; cd "$(dirname "$0")/.."; F=refs
win(){ magick "$1" -bordercolor '#3a6ea5' -border 1 -fuzz 1% -trim +repage "$2"; }        # crop the window out of the desktop
lab(){ magick "$1" -bordercolor white -border 6 -background white -gravity NorthWest -splice 0x20 -font "${FONT:-DejaVu-Sans}" -pointsize 12 -fill black -annotate +8+4 "$2" "$3"; }
row(){ out=$1; shift; i=0; l=(); while [ $# -gt 0 ]; do lab "$1" "$2" "$C/p$i.png"; l+=("$C/p$i.png"); i=$((i+1)); shift 2; done; magick "${l[@]}" -background white -gravity North +append "screenshots/$out"; }
G=$F/gbg_
for i in 1 2 3 4 5 6 7; do win $O/fin-1-$i.png $C/n$i.png; win $O/fin-2-$i.png $C/d$i.png; done
for i in 4 5 6; do win $O/bef-1-$i.png $C/b$i.png; done
row compare-qt.png ${G}settings_international_win2000pro-1-1.png "Real Windows 2000: Regional Options" $C/n1.png "Qt 5 widgets, 100 %" $C/n3.png "VLC (Qt 5), 100 %"
row compare-qt6.png ${G}applications_office_texteditor_win2000pro.png "Real Windows 2000: WordPad" $C/n2.png "FeatherPad (Qt 6), 100 %" $C/n7.png "KCalc (KDE, Qt 6), 100 %"
row compare-gtk3.png ${G}applications_office_texteditor_win2000pro.png "Real Windows 2000: WordPad" $C/b4.png "gedit (GTK 3), before" $C/n4.png "gedit, after"
row compare-gtk4.png ${G}applications_office_texteditor_win2000pro.png "Real Windows 2000: WordPad" $C/b5.png "Text Editor (GTK 4), before" $C/n5.png "Text Editor, after"
win $O/keep/chromium-1x-menu.png $C/ch.png
row compare-chromium.png ${G}applications_internet_browser_win2000pro.png "Real Windows 2000: Internet Explorer 5" $C/ch.png "Chromium 159 (stand-in for Chrome), no setup, 100 %"
magick $O/keep/live-after.png -crop 420x320+0+448 +repage $C/la.png; magick $O/keep/sm1.png -crop 620x560+0+208 +repage $C/sm.png
row compare-startmenu.png $F/toasty-startmenu-cascade.png "Real Windows 2000: Start menu" $C/sm.png "Programs added later (test entries), 100 %" $C/la.png "Krita added while the menu was running"
row compare-tk-java.png ${G}settings_mouse_win2000pro-1-1.png "Real Windows 2000: Mouse Properties" $O/keep/tk-before.png "Tk, before" $O/keep/tk-after.png "Tk, after" $O/keep/java-metal.png "Java, as shipped" $O/keep/java-gtk.png "Java, GTK option"
row compare-filedialog.png ${G}interface_dialogs_openfile_win2000pro.png "Real Windows 2000: Open" $O/d1.png "Open dialog asked for by Chromium (stock label fixed)"
magick $O/keep/flatpak-2x-g3.png -resize 50% $C/f3.png; magick $O/keep/flatpak-2x-g4.png -resize 50% $C/f4.png; magick $O/keep/flatpak-2x-q5.png -resize 50% $C/f5.png
row flatpak-200.png $C/f3.png "Flatpak, GTK 3, 200 % (shown at half size)" $C/f4.png "Flatpak, libadwaita, 200 %" $C/f5.png "Flatpak, Qt 5 without the KDE runtime, 200 %"
win $O/keep/ob1.png $C/o1.png; win $O/keep/ob2.png $C/o2.png
row obs.png $C/o1.png "OBS Studio, its own default" $C/o2.png "OBS Studio with the seeded System theme"
row qt-gtk-200.png $C/d1.png "Qt 5, 200 %" $C/d5.png "GTK 4, 200 %"
ls -la screenshots | awk '{print $5,$9}'
