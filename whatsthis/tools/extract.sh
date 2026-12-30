#!/bin/bash
# extract.sh: rebuild whatsthis/src/{cdfiles,exp,hdec} and the data from the archive.org Win2K CD (same item as cpl2).
# Untrusted input: everything lands in src/ (own dirs); nothing from it is executed; Python runs with -I.
# Needs: curl 7z cabextract gcc. helpdeco (GPL, github.com/pmachapman/helpdeco) is built in a scratch dir.
set -e
WT="$(cd "$(dirname "$0")/.." && pwd)"; SRC=$WT/src; HDW=${HDW:-$(mktemp -d)}
ISO=$SRC/iso/win2k-full.iso
mkdir -p $SRC/iso $SRC/cdfiles $SRC/exp $SRC/hdec
[ -s $ISO ] || curl -sSL --retry 5 -o $ISO "https://archive.org/download/windows-2000-professional_202210/Windows%202000%20Professional.ISO"
echo "369cd79f37e17e8c7e2b37fb75d59522  $ISO" | md5sum -c -          # archive.org files.xml md5
FILES="ACCESS.CP_ ACCESS.HL_ BATMETER.DL_ COMCTL32.DL_ CSCUI.DL_ CSCUI.HL_ DESK.CP_ DESKPERF.DL_ DEVMGR.DL_ DEVMGR.HL_
 DISPLAY.HL_ EXPLORER.EX_ FONTS.HL_ INTL.CP_ MAIN.CP_ MOUSE.HL_ NTSHRUI.DL_ NTSHRUI.HL_ PLUSTAB.DL_ POWERCFG.CP_ PWRMN.HL_
 SHELL32.DL_ SHELL.HL_ SYSDM.CP_ SYSDM.HL_ TIMEDATE.CP_ USERS.HL_ WINDOWS.HL_"
(cd $SRC/cdfiles && 7z e -y $ISO $(for f in $FILES; do echo I386/$f; done) >/dev/null && sha256sum -c $SRC/../src/cd-files.SHA256SUMS)
for f in $FILES; do cabextract -q -f -d $SRC/exp $SRC/cdfiles/$f; done
if [ ! -x $HDW/helpdeco ]; then
  curl -sL https://github.com/pmachapman/helpdeco/archive/refs/heads/master.tar.gz -o $HDW/hd.tgz
  tar xzf $HDW/hd.tgz -C $HDW
  (cd $HDW/helpdeco-master/src && gcc -O2 -w -o $HDW/helpdeco helpdeco.c helpdec1.c compat.c)
fi
for f in $SRC/exp/*.hlp; do h=$(basename $f .hlp); mkdir -p $SRC/hdec/$h; (cd $SRC/hdec/$h && $HDW/helpdeco $f /y </dev/null >/dev/null 2>&1 || true); done
python3 -I $WT/tools/build.py $SRC/exp $SRC/hdec $WT/rootfs/usr/share/paneless/whatsthis $WT/data/coverage-raw.json $WT/data/full
