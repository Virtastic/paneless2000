#!/bin/bash
# Emulated tests for evepower: no sudo, no hardware, nothing on this PC is changed.
#   evepower/tests/run-tests.sh            the project tree as it is (for after the merge)
#   evepower/tests/run-tests.sh --patched  a copy of the tree with evepower/patches/0*.patch applied
# Optional: XFCONF_ROOT=DIR  a directory with the image's usr/bin/xfconf-query, xfconfd and libraries
# Needs bash, bwrap >= 0.11, python3 with gi, patch; Xvfb and xdotool for the keyboard light.
set -u
HERE=$(cd "$(dirname "$0")" && pwd); PROJ=$(cd "$HERE/../.." && pwd)
TMP=$(mktemp -d "${TMPDIR:-/tmp}/evepower-test.XXXXXX")
trap 'find "$TMP" -type d ! -perm -u+rwx -exec chmod u+rwx {} + 2>/dev/null; rm -rf "$TMP"' EXIT
PASS=0; FAIL=0
check() { local d=$1; shift; if "$@"; then echo "  PASS $d"; PASS=$((PASS+1)); else echo "  FAIL $d"; FAIL=$((FAIL+1)); fi; }
has() { grep -qF -- "$1" <<<"$OUT"; }
hasnt() { ! has "$1"; }

TREE=$TMP/tree; mkdir -p "$TREE"
for f in build.sh chroot-setup.sh rootfs/usr/local/sbin rootfs/etc/tlp.d pixelbook theme-fixes/rootfs/etc/xdg; do
  mkdir -p "$TREE/$(dirname "$f")"; cp -a "$PROJ/$f" "$TREE/$(dirname "$f")/"; done
cp -a "$PROJ/evepower" "$TREE/"
if [ "${1:-}" = --patched ]; then
  for p in "$PROJ"/evepower/patches/0*.patch; do (cd "$TREE" && patch -p1 -s < "$p") || { echo "patch failed: $p"; exit 2; }; done
fi
R=$TREE/evepower/rootfs; REPORT=$R/usr/local/bin/pixelbook-power-report; DEF=$R/usr/local/sbin/pixelbook-power-defaults
SETUP=$TREE/rootfs/usr/local/sbin/pixelbook-setup; PB=$TREE/pixelbook/rootfs
XMLP=etc/xdg/xdg-xubuntu/xfce4/xfconf/xfce-perchannel-xml/xfce4-power-manager.xml
PMXML=$TREE/theme-fixes/rootfs/$XMLP

echo "== 1. Syntax"
for f in "$DEF" "$SETUP" "$TREE/build.sh" "$TREE/chroot-setup.sh" "$PB/usr/local/bin/pixelbook-check"; do check "bash -n ${f##*/}" bash -n "$f"; done
for f in "$REPORT" "$PB/usr/local/bin/pixelbook-tablet"; do check "python parses ${f##*/}" python3 -I -c 'import ast,sys; ast.parse(open(sys.argv[1]).read())' "$f"; done

echo "== 2. pixelbook-power-report on fake machines"
FX=$TMP/fx; mkdir "$FX"; python3 -I "$HERE/make-fixtures.py" "$FX"
printf '/xfce4-power-manager/%s\n' "lid-action-on-battery 1" "lid-action-on-ac 1" "inactivity-on-battery 5" > "$FX/xf"; : > "$FX/xf-none"
rep() { local t=$1 secs=$2; shift 2; local e=(); [ -d "$FX/$t-end" ] && e=(PPR_ROOT_END="$FX/$t-end")
  OUT=$(env HOME="$TMP/home" XDG_STATE_HOME="$TMP/state" PATH="$HERE/stubs:$PATH" PPR_ROOT="$FX/$t" "${e[@]}" PPR_SECONDS="$secs" "$REPORT" "$@" 2>&1); RC=$?; }
tree_sum() { (cd "$FX" && find . -type f -exec sha256sum {} + | sort | sha256sum); }
before=$(tree_sum)
export PPR_UID=0 FAKE_XFCONF=$FX/xf
rep good 240; check "healthy Pixelbook: exit 0" test $RC = 0
check "nothing out of place" has "Nothing out of place."
check "no [LOOK] line" hasnt "[LOOK]"
check "power = current x voltage, averaged (2.70 W)" has "Battery: 2.70 W on average (2.31 to 3.08)"
check "split by screen brightness" has "screen 20 %: 2.31 W"
check "hours from the full charge" has "(38.0 Wh) would last 14.1 hours"
check "package C-states" has "C2 5% C3 3% C6 0% C7 2% C8 80%"
check "chip power from RAPL (60 J in 240 s)" has "package-0 0.25 W"
check "wakeups per program" has "10.0/s    0.1 %  Xorg (900)"
check "video engine use" has "video engine: firefox 20 % (hardware video decoding works)"
check "PSR and FBC state" has "mode: PSR1 enabled"
check "Wi-Fi link: L1 only, NVMe link: L1.2" has "NVMe 0000:02:00.0 link: L1 L1.1 L1.2"
check "all 23 devices listed as OK" test "$(grep -c '\[ OK \]' <<<"$OUT")" = 23
FAKE_XFCONF=$FX/xf-none rep bad 240; check "troubled Pixelbook: exit 0" test $RC = 0
check "missing Wi-Fi card + old firmware" has "the card is not on the PCI bus (firmware MrChromebox-2512.1 is older than MrChromebox-2603)"
check "speaker amp without driver" has "i2c-MX98927:01: no driver (want max98927)"
check "s2idle although deep is offered" has "Sleep uses s2idle, although this laptop was built for S3"
check "lid does not suspend (nothing set = lock only)" has "on battery lock screen only"
check "PSR off with the reason" has "mode: disabled (PSR disabled by flag)"
check "pcie_aspm=off noticed" has "pcie_aspm=off is on the kernel command line"
check "wrong EPP" has "preference is 'performance'"
check "failed suspends with the device" has "2 failed (last: 0000:00:1f.3)"
check "shallow package idle" has "deep idle state (C6 or deeper) only 5 % of the time"
check "busy program named" has "spin used 50 % of a processor core"
check "eMMC mode" has "mmc HS400"
check "problems repeated in the summary with advice" has "Out of place (10):"
rep sleep 28800 --sleep-test
check "sleep test: 0.76 Wh in 8 h = 95 mW" has "Used 0.76 Wh (80 % -> 78 %): 95 mW, 6.0 % of a full battery per day"
cp -a "$FX/good" "$FX/ac"; cp -a "$FX/good-end" "$FX/ac-end"; for t in ac ac-end; do
  echo 1 > "$FX/$t/sys/class/power_supply/CROS_USBPD_CHARGER0/online"; echo Charging > "$FX/$t/sys/class/power_supply/BAT0/status"; done
before=$(tree_sum)
rep ac 240; check "plugged in: no battery watts; the only remark is to unplug" bash -c '! grep -qE "Battery: [0-9.]+ W" <<<"$1" && [ "$(grep -c "\[LOOK\]" <<<"$1")" = 1 ] && grep -q "LOOK.*The charger is connected" <<<"$1"' _ "$OUT"
rep ac 28800 --sleep-test; check "plugged in: sleep test refuses" has "The charger is connected"
mkdir -p "$TMP/state/pixelbook-power-report"; echo '{"boot": "other-boot", "time": "21 Dec 22:10"}' > "$TMP/state/pixelbook-power-report/sleep-test.json"
rep good 240 --quick; check "a sleep test that ended in a crash is reported" bash -c 'grep "\[LOOK\]" <<<"$1" | grep -q "21 Dec 22:10"' _ "$OUT"
rm -f "$TMP/state/pixelbook-power-report/sleep-test.json"
rep desktop 240; check "other PC without battery: exit 0" test $RC = 0
check "says it is no Pixelbook" has "This is not a Pixelbook (EVE)"
check "no Pixelbook expectations there" hasnt "[LOOK]"
check "no lid, battery or EC lines there" bash -c '! grep -qE "Closing the lid|ChromeOS EC|Battery:" <<<"$1"' _ "$OUT"
PPR_UID=1000 rep good 240 --quick; check "--quick does not measure" hasnt "Measuring"
rep good 240 --drivers; check "--drivers prints only the table" bash -c '! grep -q "== Settings" <<<"$1" && grep -q "Touchpad" <<<"$1"' _ "$OUT"
rep good 240 --label before; rep good 240 --label after; rep good 240 --history
check "--label and --history" bash -c 'grep -q "before .* 2.7 *80 *200 " <<<"$1" && grep -q " after " <<<"$1"' _ "$OUT"
rep good 240 --quick --save "$TMP/r.txt"; check "--save writes the same text" bash -c 'diff <(printf "%s\n" "$1") "$2" >/dev/null' _ "$OUT" "$TMP/r.txt"
rep good 240 --minutes 0; check "bad --minutes refused" test $RC = 2
check "the report changed nothing in /sys, /proc or /etc" test "$(tree_sum)" = "$before"
unset PPR_UID FAKE_XFCONF
OUT=$(timeout 60 "$REPORT" --minutes 0.2 --no-color 2>&1); check "real run on this PC (not a Pixelbook)" test $? = 0

echo "== 3. pixelbook-power-defaults"
new() { V=$TMP/$1; rm -rf "$V"; mkdir -p "$V"/{etc,wk,ff/defaults/pref,kit,cdrom,sys/class/dmi/id}
  mkdir -p "$V/$(dirname $XMLP)"; cp "$PMXML" "$V/$XMLP"; cp -a "$R/usr/share/pixelbook-kit" "$V/kit/"; }
sb() { echo "$1" > "$V/sys/class/dmi/id/product_name"; shift
  bwrap --ro-bind / / --dev /dev --proc /proc --bind "$V/sys" /sys --bind "$V/etc" /etc --bind "$V/ff" /usr/lib/firefox \
    --overlay-src /usr/share --overlay "$V/kit" "$V/wk" /usr/share "${LIVE[@]}" --die-with-parent -- "$@"; }
LIVE=()
new vm; s0=$(sha256sum < "$V/$XMLP"); OUT=$(sb "Standard PC (Q35 + ICH9, 2009)" "$DEF")
check "other PC: nothing changed" test "$s0" = "$(sha256sum < "$V/$XMLP")" -a ! -e "$V/ff/defaults/pref/pixelbook-eve.js"
new steve; OUT=$(sb "Steve" "$DEF"); check "'Steve' is not eve" test "$s0" = "$(sha256sum < "$V/$XMLP")"
new eve; m0=$(stat -c %a "$V/$XMLP"); sb Eve "$DEF" >/dev/null; s1=$(sha256sum < "$V/$XMLP")
val() { python3 -I -c 'import sys,xml.etree.ElementTree as E
r=[p.get("value") for p in E.parse(sys.argv[1]).getroot().iter("property") if p.get("name")==sys.argv[2]]
print(",".join(r))' "$V/$XMLP" "$1"; }
for kv in lid-action-on-battery=1 lid-action-on-ac=1 inactivity-on-battery=5 brightness-on-battery=120 brightness-level-on-battery=20 dpms-on-battery-off=5 logind-handle-lid-switch=false; do
  check "eve: ${kv%=*} is ${kv#*=}, once" test "$(val "${kv%=*}")" = "${kv#*=}"; done
check "file mode kept, no temporary file left" test "$m0" = "$(stat -c %a "$V/$XMLP")" -a "$(ls "$V/$(dirname $XMLP)" | wc -l)" = 1
check "Firefox default installed" grep -q '^pref("media.av1.enabled", false);' "$V/ff/defaults/pref/pixelbook-eve.js"
sb Eve "$DEF" >/dev/null; check "second run changes nothing" test "$s1" = "$(sha256sum < "$V/$XMLP")"
OUT=$(sb Eve "$DEF" --status); check "--status lists the values" has "lid-action-on-battery = 1"
sb Eve "$DEF" --revert >/dev/null
check "--revert restores the file byte for byte, removes the Firefox file" test "$s0" = "$(sha256sum < "$V/$XMLP")" -a ! -e "$V/ff/defaults/pref/pixelbook-eve.js"
new own; sed -i 's|^  </property>$|    <property name="lid-action-on-ac" type="uint" value="0"/>\n&|' "$V/$XMLP"; sb Eve "$DEF" >/dev/null
check "a value the image sets itself is kept" test "$(val lid-action-on-ac)" = 0
new odd; echo '<channel name="xfce4-power-manager"/>' > "$V/$XMLP"; o=$(sha256sum < "$V/$XMLP"); sb Eve "$DEF" >/dev/null
check "an XML file of another shape is left alone" test "$o" = "$(sha256sum < "$V/$XMLP")"
new live; mkdir -p "$V/cdrom/casper"; LIVE=(--tmpfs /mnt --bind "$V/cdrom" /cdrom)
if [ -d /cdrom ]; then sb Eve "$DEF" >/dev/null; else
  # this PC has no /cdrom to mount over: run a copy that looks in /mnt instead
  LIVE=(--bind "$V/cdrom" /mnt); sed 's|/cdrom/casper|/mnt/casper|' "$DEF" > "$V/etc/def"; chmod 755 "$V/etc/def"; sb Eve /etc/def >/dev/null; fi
check "live session: no lid or idle defaults" test "$s0" = "$(sha256sum < "$V/$XMLP")"
LIVE=()
if [ -n "${XFCONF_ROOT:-}" ]; then
  new xf; sb Eve "$DEF" >/dev/null; mkdir -p "$TMP/xh"
  OUT=$(X=$XFCONF_ROOT LD_LIBRARY_PATH=$XFCONF_ROOT/usr/lib/x86_64-linux-gnu XDG_CONFIG_DIRS=$V/etc/xdg/xdg-xubuntu XDG_CONFIG_HOME=$TMP/xh \
    HOME=$TMP/xh env -u DISPLAY -u WAYLAND_DISPLAY dbus-run-session -- bash -c '"$X"/usr/lib/x86_64-linux-gnu/xfce4/xfconf/xfconfd & p=$!; sleep 1
    q="$X/usr/bin/xfconf-query -c xfce4-power-manager"; $q -lv
    $q -p /xfce4-power-manager/inactivity-on-battery -s 20; echo "user: $($q -p /xfce4-power-manager/inactivity-on-battery)"; kill $p' 2>/dev/null)
  check "the image's xfconfd reads the new values" bash -c 'grep -qE "lid-action-on-battery +1$" <<<"$1" && grep -qE "brightness-on-battery +120$" <<<"$1"' _ "$OUT"
  check "the user's own choice wins" has "user: 20"
else echo "  (XFCONF_ROOT not set: xfconfd test skipped)"; fi

echo "== 4. pixelbook-setup calls it (first boot on eve, other PC)"
KITFX=$PROJ/pixelhw/tests/fixtures; STUBS=$PROJ/pixelhw/tests/stubs
setup_env() { new "$1"; mkdir -p "$V"/{vl,sbin,log,alsa,ul,wk2}; cp -a "$KITFX/kit/." "$V/kit/pixelbook-kit/"; cp -a "$PB/usr/share/pixelbook-kit/paneless/." "$V/kit/pixelbook-kit/paneless/"
  cp -a "$KITFX/ucm2" "$V/alsa/"; mkdir -p "$V/ul/sbin"; cp "$DEF" "$V/ul/sbin/"; }
sbs() { local prod=$1; shift; echo "$prod" > "$V/sys/class/dmi/id/product_name"
  FAKE_LOG=$V/log/calls PATH="$STUBS:$PATH" bwrap --ro-bind / / --dev /dev --proc /proc --bind "$V/sys" /sys --bind "$V/etc" /etc --bind "$V/ff" /usr/lib/firefox \
    --overlay-src /usr/share --overlay "$V/kit" "$V/wk" /usr/share --bind "$V/alsa" /usr/share/alsa --bind "$V/ul" /usr/local --tmpfs /var/lib \
    --bind "$V/vl" /var/lib/pixelbook-kit --bind "$V/log" "$V/log" --ro-bind "$TREE" "$TREE" --die-with-parent -- "$@"; }
setup_env s1; sbs Eve "$SETUP"; check "eve: exit 0, done marker" test $? = 0 -a -e "$V/vl/done"
check "eve: lid default in place" test "$(val lid-action-on-battery)" = 1
check "eve: TLP file asks for S3 and firmware ASPM" bash -c 'grep -qx MEM_SLEEP_ON_BAT=deep "$1" && grep -qx PCIE_ASPM_ON_BAT=default "$1" && ! grep -qE "^(START|STOP)_CHARGE" "$1"' _ "$V/etc/tlp.d/91-pixelbook-eve.conf"
check "eve: logged" grep -q 'power manager: 5 eve default(s) added' "$V/vl/setup.log"
setup_env s2; sbs "82WQ" "$SETUP"; check "other PC: power manager file and TLP untouched" test "$s0" = "$(sha256sum < "$V/$XMLP")" -a ! -e "$V/etc/tlp.d"

echo "== 5. Keyboard light (real X server)"
if command -v xvfb-run >/dev/null && command -v xdotool >/dev/null; then
  OUT=$(timeout 90 xvfb-run -a "$HERE/keyboard-light.py" "$PB/usr/local/bin/pixelbook-tablet" 2>&1); sed 's/^/  /' <<<"$OUT"
  PASS=$((PASS + $(grep -c '^PASS' <<<"$OUT"))); n=$(grep -c '^FAIL' <<<"$OUT"); FAIL=$((FAIL + n)); [ "$n" = 0 ] && ! has PASS && FAIL=$((FAIL + 1))
else echo "  (no Xvfb or xdotool: skipped)"; fi

echo "== 6. pixelbook-check: sleep, lid and Wi-Fi lines"
# the fixture /sys is mounted over the real one, so only the lines below are looked at
pc() { local t=$1 prod=$2 xf=$3; echo "$prod" > "$FX/$t/sys/class/dmi/id/product_name"
  OUT=$(FAKE_XFCONF=$xf PATH="$HERE/stubs:$PATH" bwrap --ro-bind / / --dev /dev --proc /proc --ro-bind "$FX/$t/sys" /sys --die-with-parent -- \
    bash "$PB/usr/local/bin/pixelbook-check" --no-color 2>&1); }
pc good Eve "$FX/xf"
check "good eve: S3, lid and Wi-Fi are OK" bash -c 'grep -q "OK.*Suspend uses S3 (deep)" <<<"$1" && grep -q "OK.*Closing the lid on battery: sleep" <<<"$1" && grep -q "OK.*Wi-Fi card: 0x8086:0x095a driver=iwlwifi" <<<"$1"' _ "$OUT"
check "good eve: points to pixelbook-power-report" has "sudo pixelbook-power-report"
pc bad Eve "$FX/xf-none"
check "bad eve: s2idle is a warning with the fix" bash -c 'grep -q "WARN.*Suspend uses s2idle, this laptop is built for S3" <<<"$1"' _ "$OUT"
check "bad eve: lid warning" bash -c 'grep -q "WARN.*Closing the lid on battery does NOT" <<<"$1"' _ "$OUT"
check "bad eve: missing Wi-Fi card is a failure naming the firmware" bash -c 'grep -q "FAIL.*Wi-Fi card is not on the PCI bus (firmware MrChromebox-2512.1)" <<<"$1"' _ "$OUT"
pc bad "82WQ" "$FX/xf-none"
check "same machine under another name: no such warnings" bash -c '! grep -qE "built for S3|does NOT put|not on the PCI bus|No Bluetooth" <<<"$1"' _ "$OUT"

echo; echo "Result: $PASS passed, $FAIL failed"
[ $FAIL = 0 ]
