#!/bin/bash
# before | after | real Windows 2000, one image per folder, into shellfolders/compare/
cd "$(dirname "${BASH_SOURCE[0]}")/.." || exit 1; mkdir -p compare; F=$(fc-match -f '%{file}' 'DejaVu Sans')
c() { local out=compare/compare-$1.png; shift; local a=(); while [ $# -gt 0 ]; do a+=(-label "$1" "$2"); shift 2; done
  magick montage -font "$F" -pointsize 13 "${a[@]}" -tile x1 -geometry '+8+8' -gravity north -background '#f4f4f4' "$out"; echo "$out $(identify -format '%wx%h' "$out")"; }
b=shots/before/window; n=shots/after; r=refs
c printers 'before' $b/printers.png 'after' $n/printers.png 'real Windows 2000 (winhistory/fax page)' $r/wh_win2000_fax.png
c network 'before' $b/ncpa.png 'after' $n/ncpa.png 'real Windows 2000 (Resource Kit)' $r/reskit-ncpa-folder.gif
c fonts 'before' $b/fonts.png 'after (no real Win2K shot of this folder found)' $n/fonts.png
c hardware-wizard 'before: Device Manager at once' $b/hdwwiz.png 'after: welcome' $n/hdwwiz-welcome.png 'after: task' $n/hdwwiz-task.png 'real Windows 2000 (TechNet)' $r/technet-hdwwiz-task.gif
c recycle-bin 'after: empty' $n/recycle-empty.png 'after: full (file deleted outside Explorer)' $n/recycle-full.png 'real Windows 2000 (guidebookgallery)' $r/gbg-trashcan.png
c my-computer 'before' $b/mycomputer.png 'after (made-up drives)' $n/mycomputer.png 'real Windows 2000 (guidebookgallery)' $r/gbg-filemanager.png
c scheduled-tasks 'before' $b/schedtasks.png 'after' $n/tasks.png 'real Windows 2000 (TechNet)' $r/technet-scheduled-tasks-explorer.gif
c task-wizard 'after' $n/taskwiz-name.png 'real Windows 2000 (TechNet)' $r/bb742547.tsksch01.gif 'after' $n/taskwiz-daily.png 'real (TechNet, small)' $r/technet-taskwiz-13.gif
c task-properties 'after' $n/taskprops-task.png 'real Windows 2000 (TechNet)' $r/bb742547.tsksch02.gif 'after' $n/taskprops-settings.png 'real Windows 2000 (TechNet)' $r/bb742547.tsksch03.gif
