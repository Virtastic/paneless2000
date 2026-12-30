#!/bin/bash
# crosscheck.sh orig|new : wincmd winpath/unixpath vs Explorer's shellns.to_win/from_win, both
# directions, plus the games' `wincmd winpath` call (no cmd session env, so wincmd imports shellns).
T=$(cd "$(dirname "$0")/.." && pwd); P=$(dirname "$T")
export PANELESS_EXPLORER_DIR=$P/explorer/rootfs/usr/lib/paneless-explorer
export PANELESS_DRIVE_C=$P/branding/rootfs/usr/share/paneless/drive-c
H=${TESTHOME:-$T/work/home}; rm -rf "$H"; mkdir -p "$H/.config/xfce4" "$H/My Documents"
printf 'XDG_DOCUMENTS_DIR="$HOME/My Documents"\n' > "$H/.config/user-dirs.dirs"   # as branding sets it
export HOME=$H USER=user; unset XDG_CONFIG_HOME PANELESS_CMD_ALIASES
W=$T/work/$1/wincmd
python3 - "$W" <<'PY'
import ntpath, os, subprocess, sys
sys.path.insert(0, os.environ["PANELESS_EXPLORER_DIR"]); import shellns
W = sys.argv[1]; H = os.environ["HOME"]; bad = 0
PRJ = os.path.dirname(os.path.dirname(os.environ["PANELESS_DRIVE_C"].rstrip("/")))  # .../branding/rootfs/usr/share/paneless
def wc(*a): return subprocess.run([W, *a], capture_output=True, text=True).stdout.strip()
print("%-28s %-52s %s" % ("real path", "wincmd winpath", "Explorer to_win"))
for p in ["/usr/bin", "/usr/bin/bash", "/opt", "/opt/ghidra", "/var/tmp", "/usr/share/fonts",
          "/usr/share/backgrounds", H, H + "/My Documents", H + "/.config/xfce4", "/home", "/etc", "/"]:
    a, b = wc("winpath", p), shellns.to_win(p)
    bad += a != b
    print("%-28s %-52s %s%s" % (p.replace(H, "~"), a, b, "" if a == b else "   <-- DIFFERS"))
print()
print("%-48s %-28s %s" % ("typed", "wincmd unixpath", "Explorer from_win"))
for t in ["C:\\WINNT\\system32", "c:\\winnt\\SYSTEM32\\bash", "C:\\Program Files\\ghidra", "C:\\WINNT\\Temp",
          "C:\\WINNT\\Fonts", "C:\\WINNT\\Web\\Wallpaper", "C:\\Documents and Settings\\user\\Application Data\\xfce4",
          "C:\\Documents and Settings\\user\\My Documents", "C:\\etc", "C:\\WINNT\\system32\\.."]:
    a, b = wc("unixpath", t), shellns.from_win(ntpath.normpath(t))   # cmd folds "..", like cmd.exe
    ok = a == b or (a and b and os.path.realpath(a) == os.path.realpath(b))
    bad += not ok
    print("%-48s %-28s %s%s" % (t, a.replace(H, "~").replace(PRJ, "<branding>/usr/share"), (b or "").replace(H, "~").replace(PRJ, "<branding>/usr/share"), "" if ok else "   <-- DIFFERS"))
print("\nmismatches:", bad)
PY
echo; echo "games/paneless-game wp() (calls wincmd winpath, no session env):"
eval "$(sed -n '/^wp() {/,/^}/p' "$P/games/paneless-game")"
for p in /opt/ghidra "$H/Games/RPG" /var/tmp/x; do printf '  %s -> %s\n' "${p/#$H/\~}" "$(PANELESS_WINCMD=$W wp "$p")"; done
