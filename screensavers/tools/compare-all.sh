#!/bin/bash
# Build screenshots/compare-*.png (ours at 2400x1600 | real Win2K captures from refs/).
D=$(dirname "$0"); U="$D/ub.sh -r 2400x1600 python3 -I /mnt/work/tools/compare.py"
O=/mnt/work/screenshots; R=/mnt/work/refs
c() { id=$1; shift; $U $O/compare-$id.png "PANELESS (ours) 2400x1600" "$O/ours-$id.png" "Windows 2000 (real)" "$@"; }
c logon $R/real-logon.jpg
c starfield $R/real-starfield.png
c mystify $R/real-mystify.png
c marquee $R/real-marquee.png
c beziers $R/real-beziers.jpg
c pipes $R/real-pipes.jpg
c text3d $R/real-text3d-2.png $R/real-text3d.png
c flyingobjects $R/real-flyingobjects.png $R/real-flyingobjects-3.png
c maze $R/real-maze-3.png $R/real-maze.png
c flowerbox $R/real-flowerbox.jpg
$U $O/compare-maze-start.png "PANELESS (ours) start" $O/ours-maze-start.png "Windows (real)" $R/real-maze.png
$U $O/compare-blank.png "PANELESS (ours) Blank Screen" $O/ours-blank.png "Windows 2000 (no capture: solid black)" $O/ours-blank.png
$U $O/compare-marquee-settings.png "PANELESS Marquee Setup (1x)" $O/ours-marquee-settings.png "Win2K (real, 240x180 video frame)" $R/real-marquee-settings-lowres.png
$U $O/compare-pipes-settings.png "PANELESS 3D Pipes Setup (1x)" $O/ours-pipes-settings.png "Win2K (real, 240x180 video frame)" $R/real-pipes-settings-lowres.png
$U $O/compare-text3d-settings.png "PANELESS 3D Text Setup (1x)" $O/ours-text3d-settings.png "Win2K (real, 240x180 video frame)" $R/real-text3d-settings-lowres.png
$U $O/compare-preview.png "PANELESS Display-tab previews (152x112): logon" $O/ours-preview-logon.png "Win2K Display tab (real)" $R/real-display-tab-logon.jpg
$U $O/compare-xfce4-screensaver.png "PANELESS via real xfce4-screensaver 4.20.1" $O/ours-xss-logon.png "Windows 2000 (real)" $R/real-logon.jpg
