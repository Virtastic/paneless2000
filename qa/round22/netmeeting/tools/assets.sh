#!/bin/bash
# assets.sh FOLDER-WITH-THE-CD'S-FILES: dialog templates, texts, bitmaps and icons of NetMeeting (as the tree has them for the other programs)
set -e; X=$1; H=$(cd "$(dirname "$0")/.." && pwd); T=$(cd "$H/../../.." && pwd)/qa/round12/sheets/tools; R=$H/rootfs/appsnew/rootfs; PY=${PY:-python3}
D=$R/usr/share/paneless/cpl2/dlg; I=$R/usr/share/paneless/cpl2/ico; B=$R/usr/share/paneless/netmeeting; mkdir -p "$I" "$B"
one() { mkdir -p "$D/$1"; f=$2; shift; shift; "$PY" "$T/mkdlg.py" --out "$D/$M" "$X/$f" "$@" >/dev/null; "$PY" "$T/mkstr.py" "$X/$f" > "$D/$M/strings.txt"; }
M=conf; one conf conf.exe 101 102 107 109 110 113 121 143 144 151 152 153 154 158 163 183 185 186 193 194 246 250 1400 20107 20110 20111 20112 20113 20114 20115 20117 20119 20122 20123 20124 20126 20129 20131 20132
M=nmas; one nmas nmas.dll 100 101 102
M=nmchat; one nmchat nmchat.dll 108
M=nmft; one nmft nmft.dll 310 330
M=nmwb; one nmwb nmwb.dll 103 104 133 135 136 161
M=dcap32; one dcap32 dcap32.dll 100 101
M=mnmsrvc; mkdir -p "$D/mnmsrvc"; "$PY" "$T/mkstr.py" "$X/mnmsrvc.exe" > "$D/mnmsrvc/strings.txt"
for m in conf.exe nmas.dll nmchat.dll nmft.dll nmwb.dll mnmsrvc.exe dcap32.dll sticpl.cpl; do "$PY" "$T/icons.py" "$X/$m" "${m%.*}" "$I" >/dev/null 2>&1 || true; done
# 16 px icons: status bar, volume controls, lists; the program's own icons for the icon theme
"$PY" "$H/tools/icons16.py" "$X" "$R"
for i in 235 236 237; do cp "$I/nmchat-$i-32.png" "$B/"; done
