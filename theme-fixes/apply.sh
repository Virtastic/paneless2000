#!/bin/bash
# PANELESS theme-fixes: patch the installed PANELESS GTK theme and the Redmond97 Millennium marco
# theme to Windows 2000 exactness. Run inside the build chroot AFTER
#   - the PANELESS theme (/usr/share/themes/PANELESS, incl. gtk4's gtk-4.0) and Redmond97 are installed
#   - theme-fixes/rootfs/ has been copied over /
# and BEFORE fonts' marco-vectorize-buttons.py (if that already ran, this re-runs it).
# usage: apply.sh [ROOT]   (ROOT defaults to /, used for testing against a copy)
set -euo pipefail
R=${1:-}
LIB=${LIBDIR:-$R/usr/local/lib/paneless/theme-fixes}
TH=$R/usr/share/themes/PANELESS
RM="$R/usr/share/themes/Redmond97 Millennium"
PY=${PYTHON:-python3}
say() { echo "  -- theme-fixes: $*"; }

# 1. GTK3 palette: Win95/98 -> Win2K "Windows Standard"
G3=$TH/gtk-3.0/gtk.css
sed -i -E \
  -e 's/^(@define-color selected_bg_color )#000080;/\1#0a246a;/' \
  -e 's/^(@define-color border_light )#dfdfdf;/\1#d4d0c8;/' \
  -e 's/^(@define-color border_dark )#000000;/\1#404040;/' \
  -e 's/^(@define-color inactive_title_text_color )#c0c0c0;/\1#d4d0c8;/' \
  -e 's/^(@define-color bg_shade )shade\(@bg_color, 0\.66\);/\1#808080;/' \
  -e 's/^(@define-color bg_bright )shade\(white, 0\.99\);/\1#ffffff;/' \
  "$G3"
grep -q 'paneless-fixes.css' "$G3" || printf '\n/* PANELESS theme-fixes (Win2K exact), must stay last */\n@import url("paneless-fixes.css");\n' >> "$G3"
say "GTK3 palette + paneless-fixes.css"

# 2. GTK2 palette
G2=$TH/gtk-2.0/gtkrc
sed -i -E 's/^gtk_color_scheme = "fg_color:#000000\\nbg_color:#c0c0c0\\nbase_color:#ffffff\\ntext_color:#000000\\nselected_bg_color:#000080\\nselected_fg_color:#ffffff"/gtk_color_scheme = "fg_color:#000000\\nbg_color:#d4d0c8\\nbase_color:#ffffff\\ntext_color:#000000\\nselected_bg_color:#0a246a\\nselected_fg_color:#ffffff"/' "$G2"
say "GTK2 palette"

# 3. bevel PNGs (GTK3 assets/scrollbar/buttons + GTK2), group box, spin arrows
$PY "$LIB/recolor-assets.py" "$TH"

# 4. marco frames (then fonts' vectorizer, if installed and already run)
$PY "$LIB/patch-marco-theme.py" "$RM"

# 5. marco window-menu labels (Unmaximize -> Restore, Resize -> Size): en_US/en .mo override.
#    Only locale dirs no package ships a marco.mo in, so nothing dpkg owns is overwritten.
MO=$LIB/marco-win2k.mo
if [ -f "$LIB/marco-win2k.po" ] && command -v msgfmt >/dev/null; then msgfmt -o "$MO" "$LIB/marco-win2k.po"; fi
if [ -f "$MO" ]; then
  for l in en_US en; do
    d=$R/usr/share/locale/$l/LC_MESSAGES
    if [ -e "$d/marco.mo" ] && ! cmp -s "$MO" "$d/marco.mo" && dpkg -S "${d#$R}/marco.mo" >/dev/null 2>&1; then
      say "skip $d/marco.mo (owned by a package)"; continue
    fi
    install -D -m644 "$MO" "$d/marco.mo"
  done
  say "marco en_US/en .mo (window menu labels)"
fi

# 6. GtkMessageDialog -> Win2K MessageBox module (rebuild against the image's glibc)
if command -v gcc >/dev/null && [ -f "$LIB/paneless-msgbox-module.c" ]; then
  gcc -shared -fPIC -O2 -fno-stack-protector -o "$LIB/libpaneless-msgbox.so" "$LIB/paneless-msgbox-module.c"
  say "built libpaneless-msgbox.so"
fi
say "done"
