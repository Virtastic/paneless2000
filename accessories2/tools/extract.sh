#!/bin/bash
# extract.sh: read the accessories/screensaver binaries from the Windows 2000 CD image that is already in this tree
# (whatsthis/src/iso/win2k-full.iso) into a scratch folder. Nothing is downloaded, nothing from the CD is executed, and
# the binaries stay in scratch: only images/text rendered from their resources go into rootfs/.
# usage: extract.sh SCRATCHDIR
set -e
A="$(cd "$(dirname "$0")/.." && pwd)"; ISO=$A/../whatsthis/src/iso/win2k-full.iso
W=${1:?scratch dir}; mkdir -p "$W/cd" "$W/exp"
echo "369cd79f37e17e8c7e2b37fb75d59522  $ISO" | md5sum -c - >/dev/null
FILES="CARDS.DL_ CALC.EX_ CHARMAP.EX_ GETUNAME.DL_ FREECELL.EX_ SOL.EX_ WINMINE.EX_ MSPAINT.EX_ SNDREC32.EX_ MPLAYER2.EX_
 MSDXM.OC_ MSDXMLC.DL_ LOGON.SC_ SCRNSAVE.SC_ SS3DFO.SC_ SSBEZIER.SC_ SSFLWBOX.SC_ SSMARQUE.SC_ SSMAZE.SC_ SSMYST.SC_
 SSPIPES.SC_ SSSTARS.SC_ SSTEXT3D.SC_ VGASYS.FO_ COMDLG32.DL_ MSACM32.DL_"
(cd "$W/cd" && 7z e -y "$ISO" $(for f in $FILES; do echo I386/$f; done) >/dev/null)
for f in $FILES; do cabextract -q -f -d "$W/exp" "$W/cd/$f"; done
ls -la "$W/exp"
