#!/bin/bash
# mkpatch.sh: 1006 = the working copy in /var/tmp/paneless-anim/marco/src against the tree with 1001-1005
H="$(cd "$(dirname "$0")" && pwd)"; cd /var/tmp/paneless-anim/marco
{ printf 'Description: Windows 2000 caption animation for minimize, maximize and restore\n The caption bar flies in 250 ms between the window and its taskbar button (or between the two window places), then the\n window changes; replaces the black wireframe box. Switch: org.mate.interface enable-animations.\n While a program starts: the arrow with the hourglass (left_ptr_watch), for at most 5 s; the pointers of the\n session theme instead of the X core font when marco has no theme of its own set.\n The arrow stays while a title bar is dragged.\nAuthor: PANELESS\n\n'
  diff -ru -x debian src.orig5/src src/src | sed -E 's#^(diff -ru) .*#\1#; s#^--- src.orig5/([^\t]*).*#--- a/\1#; s#^\+\+\+ src/([^\t]*).*#+++ b/\1#' | grep -v '^diff -ru'; } > "$H/1006_paneless-caption-animation.patch"
