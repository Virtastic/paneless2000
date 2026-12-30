#!/usr/bin/env python3
"""Remove the CSS that GTK 3's parser rejects from the PANELESS gtk-3.0 theme.

Every GTK 3 process printed ~24 "Theme parsing error" warnings (plus a blank line each,
GLib's log writer puts one before every WARNING) into ~/.xsession-errors. GTK drops a
declaration whose property/value it cannot parse, and a whole rule whose selector it
cannot parse, so deleting exactly those changes nothing on screen (verified pixel-exact,
see sessionfix/INTEGRATION.md). Run after every other step that edits the theme CSS.

usage: gtk3-css-clean.py /usr/share/themes/PANELESS/gtk-3.0
"""
import re
import sys
from pathlib import Path


def decl(prop, value=r"[^;{}\n]*"):
    """One `prop: value;` declaration starting a line (the line goes too if nothing else is on it)."""
    return r"(?m)^[ \t]*" + prop + r"[ \t]*:[ \t]*" + value + r"[ \t]*;[ \t]*\n?"


# Properties GTK 3 does not have at all (CSS box/layout model leftovers).
NO_SUCH_PROP = r"(?:max-height|width|height|display|position|top|-gtk-enable-tree-lines)"

EDITS = {
    "gtk.css": [
        # @define-color cannot hold a gradient; the second one only referenced it. Unused.
        (r"(?m)^@define-color selected_tiltebar_color linear-gradient\(.*\n", ""),
        (r"(?m)^@define-color wm_title_focused mix\(@selected_tiltebar_color\);.*\n", ""),
    ],
    "apps/xfce.css": [
        (decl(NO_SUCH_PROP), ""),
        # attribute selectors do not exist in GTK 3: the whole rule was ignored
        (r'(?m)^[ \t]*widget\[id\^="launcher-"\][ \t]*\{[^{}]*\}[ \t]*\n?', ""),
        (decl("border-left", r"solid[ \t]+(?:inset[ \t]+4px|-1px)[^;{}\n]*"), ""),   # bad value
        (decl("-gtk-icon-transform", r"scale\(\)"), ""),                              # empty scale()
    ],
    "apps/whiskermenu.css": [
        (decl(NO_SUCH_PROP), ""),
    ],
    "apps/thunar.css": [
        (decl(NO_SUCH_PROP), ""),
        (decl(r"[-a-z]+", r"[^;{}\n!]*![ \t]*important"), ""),                 # no !important in GTK 3
        (decl("font-weight", r"1px"), ""),
    ],
    "gtk-buttons.css": [
        (decl("width"), ""),
    ],
    "apps/lightdm-gtk-greeter.css": [
        (r'(?m)^[ \t]*#content_frame input\[type="password"\],[ \t]*\n[ \t]*#content_frame input\[type="text"\][ \t]*\{[^{}]*\}[ \t]*\n?', ""),
    ],
}


def main(theme_dir):
    root = Path(theme_dir)
    total = 0
    for rel, edits in EDITS.items():
        f = root / rel
        if not f.is_file():
            print(f"  !! gtk3-css-clean: {f} missing")
            continue
        text = f.read_text()
        for pat, rep in edits:
            text, n = re.subn(pat, rep, text)
            total += n
            if n == 0:
                print(f"  !! gtk3-css-clean: no match in {rel}: {pat[:60]}")
        f.write_text(text)
    print(f"  gtk3-css-clean: {total} rejected declarations/rules removed")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "/usr/share/themes/PANELESS/gtk-3.0")
