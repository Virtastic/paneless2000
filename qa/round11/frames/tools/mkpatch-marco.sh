#!/bin/bash
# mkpatch.sh: 1012 and 1013 from the working copy (src) against the tree with 1001-1011 (src.orig11), split by what they touch
H="$(cd "$(dirname "$0")/../rootfs/animations/marco" && pwd)"; cd "${1:?folder with src and src.orig11}"
clean() { sed -E 's#^--- [^/]*/([^\t]*).*#--- a/\1#; s#^\+\+\+ [^/]*/([^\t]*).*#+++ b/\1#' | grep -v '^diff '; }
{ printf 'Description: Maximize is greyed when a window has only Minimize\n Windows draws the two always as a pair (Calculator, Sound Recorder, Volume Control). The slot is laid out for windows that may be\n minimized but not maximized; the theme draws it as its "unstick" button (fidelity4/fix-caption-gradient.py). It answers nothing.\nAuthor: PANELESS\n\n'
  for f in include/common.h core/frame.c ui/theme.c ui/frames.c; do diff -u src.orig11/src/$f src/src/$f | clean; done; } > "$H/1012_paneless-greyed-maximize.patch"
{ printf 'Description: a program may open its own system menu\n The Command Prompt adds Edit, Defaults and Properties: a window with _PANELESS_OWN_SYSTEM_MENU is told by the property\n _PANELESS_SYSTEM_MENU when Alt+Space or the taskbar asks for the menu.\nAuthor: PANELESS\n\n'
  for f in core/atomnames.h core/window.c; do diff -u src.orig11/src/$f src/src/$f | clean; done; } > "$H/1013_paneless-own-system-menu.patch"
diff -rq src.orig11/src src/src; wc -l "$H"/101[23]*.patch
