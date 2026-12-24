#!/usr/bin/env python3
"""mk-icons.py <icon dir with Idk2k and Win2K>: toolbar icons of these programs for rootfs/usr/share/icons/Win2K.
At 1x they are the Idk2k pixel art unchanged (GTK picks those files today). At 2x GTK would pick Idk2k's larger, redrawn,
modern-looking art; the @2 files made here are the 1x art with every pixel doubled, the rule for the rest of the desktop."""
import os, subprocess, sys          # needs ImageMagick
SRC, OUT = sys.argv[1], os.path.join(os.path.dirname(os.path.abspath(__file__)), "../rootfs/usr/share/icons/Win2K")
N = """add-files-to-archive add-folder-to-archive extract-archive document-new document-open document-open-recent document-print
document-properties document-revert document-save document-save-as document-send document-page edit-clear edit-copy edit-cut edit-delete
edit-paste edit-select-all edit-find-replace gtk-edit document-edit go-first go-last go-next go-previous go-up go-down go-top go-bottom go-home
help-about help-browser help-contents list-add list-remove list-remove-all media-playback-pause media-playback-start media-playback-stop
media-playlist-repeat media-playlist-shuffle media-seek-backward media-seek-forward media-skip-backward media-skip-forward media-eject
object-flip-horizontal object-flip-vertical object-rotate-left object-rotate-right process-stop gtk-properties gtk-media-play
view-fullscreen view-restore view-refresh view-sort-ascending view-sort-descending view-page-continuous view-page-facing window-close
zoom-fit-best zoom-fit-height zoom-fit-width zoom-in zoom-out zoom-original""".split()
def size(f): return tuple(map(int, subprocess.run(["magick", "identify", "-format", "%w %h", f], capture_output=True, text=True).stdout.split()))
made, miss = 0, []
for n in N:
    have = {}
    for px, d in ((16, "16"), (24, "24"), (32, "32"), (48, "48")):
        f = f"{SRC}/Idk2k/actions/{d}/{n}.png"
        if os.path.exists(f) and max(size(f)) <= px: have[px] = f
    if 16 not in have: miss.append(n); continue
    for px, f in have.items():
        for dd, extra in ((f"{px}x{px}", []), (f"{px}x{px}@2", ["-filter", "point", "-resize", "200%"])):
            t = f"{OUT}/{dd}/actions/{n}.png"
            if os.path.exists(f"{SRC}/Win2K/{dd}/actions/{n}.png"): continue      # the icon theme already has its own
            os.makedirs(os.path.dirname(t), exist_ok=True)
            subprocess.run(["magick", f, "-background", "none", "-gravity", "center", "-extent", f"{px}x{px}", *extra, "-strip", "PNG32:" + t], check=True); made += 1
print(made, "files; not in Idk2k at 16 px:", " ".join(miss))
