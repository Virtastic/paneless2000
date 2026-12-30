#!/bin/bash
# polish/tools/compare.sh: build compare/compare-*.png (ours before | ours after | real Win2K) from shots/ + refs/
cd "$(dirname "$0")/.."
lab() { magick "$1" -background '#ff00ff' -fill black -font DejaVu-Sans -pointsize 11 label:"$2" +swap -gravity west -append -bordercolor '#ff00ff' -border 4 "$3"; }
T=$(mktemp -d)
# 1 Getting Started
magick refs/gg_desktop_firstrun_win2000pro.png -crop 484x350+157+111 +repage $T/r1.png
lab shots/welcome-before.png "PANELESS before" $T/a.png; lab shots/welcome-after.png "PANELESS after (polish/01)" $T/b.png
lab $T/r1.png "Windows 2000 (guidebookgallery firstrun)" $T/c.png
magick $T/a.png $T/b.png $T/c.png +append $T/top.png
# zoom strip: caption icon + Exit button, 4x
for s in before after; do magick shots/welcome-$s.png \( -clone 0 -crop 120x22+0+0 +repage \) \( -clone 0 -crop 64x34+418+310 +repage \) -delete 0 +append -scale 400% $T/z-$s.png; done
magick $T/r1.png \( -clone 0 -crop 120x22+0+0 +repage \) \( -clone 0 -crop 64x34+418+310 +repage \) -delete 0 +append -scale 400% $T/z-r.png
lab $T/z-before.png "before 4x" $T/za.png; lab $T/z-after.png "after 4x" $T/zb.png; lab $T/z-r.png "real 4x" $T/zc.png
magick $T/za.png $T/zb.png $T/zc.png -background '#ff00ff' -gravity northwest -splice 0x0 -append $T/zoom.png
magick $T/top.png $T/zoom.png -background '#ff00ff' -gravity northwest -append compare/compare-01-welcome.png
# 2 Explorer C:\ (live mounts) + real pie/tree
for s in before after; do magick shots/explorer-c-$s-raw.png -crop 607x467+197+127 +repage $T/e-$s.png; done
lab $T/e-before.png "PANELESS before (/rofs, /cow present)" $T/a.png; lab $T/e-after.png "PANELESS after (polish/02)" $T/b.png
lab refs/wh-win2000_03.png "Windows 2000 (winhistory.de, high colour): grey/white pie, tree h-scrollbar when wider" $T/c.png
magick $T/a.png $T/b.png $T/c.png -gravity north +append compare/compare-02-explorer-c.png
lab refs/cleanmgr_driveprops_ja_atmarkit.gif "Win2K drive Properties (blue/magenta lives HERE, not in the web view)" compare/compare-02b-drive-properties-ref.png
# 3 LAN status
lab shots/lanstatus-before.png "PANELESS before" $T/a.png; lab shots/lanstatus-after.png "PANELESS after (polish/03)" $T/b.png
lab refs/wh-win2000_05.png "Windows 2000 (winhistory.de): General tab only" $T/c.png
magick $T/a.png $T/b.png $T/c.png -gravity north +append compare/compare-03-lanstatus.png
# 4 Run
lab shots/run-before.png "PANELESS before (empty history)" $T/a.png; lab shots/run-after.png "PANELESS after (polish/04)" $T/b.png
lab refs/gbg-run.png "Windows 2000 (guidebookgallery)" $T/c.png
magick $T/a.png $T/b.png $T/c.png -gravity north +append -scale 200% compare/compare-04-run.png
rm -rf $T; ls -la compare
