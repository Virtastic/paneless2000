#!/bin/bash
# Emulated tests for the PANELESS Pixelbook (EVE) kit. No sudo, no hardware, no real system
# changes: every script runs inside bubblewrap with a fake /sys (DMI, power_supply, block,
# lru_gen), a fake /proc/asound, empty private /etc /usr/local /var/lib, a fixture
# /usr/share/alsa (Intel's upstream EVE UCM), an overlay-protected /usr/share,
# and stub systemctl/udevadm/systemd-hwdb/logger/amixer/alsactl that only log.
#
#   pixelhw/tests/run-tests.sh            test the CURRENT tree (rootfs/ + pixelbook/)
#   pixelhw/tests/run-tests.sh --patched  test the tree with pixelhw/patches/*.patch applied
#
# Needs: bash, bwrap >= 0.11 (--overlay), python3, systemd-analyze, systemd-hwdb, udevadm, patch.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
PROJ=$(cd "$HERE/../.." && pwd)
TMP=$(mktemp -d "${TMPDIR:-/tmp}/pixelhw-test.XXXXXX")
[ -n "${KEEP:-}" ] || trap 'chmod -R u+w "$TMP" 2>/dev/null; rm -rf "$TMP"' EXIT   # KEEP=1 keeps the sandbox state
PASS=0; FAIL=0
pass() { printf '  \e[32mPASS\e[0m %s\n' "$*"; PASS=$((PASS+1)); }
fail() { printf '  \e[31mFAIL\e[0m %s\n' "$*"; FAIL=$((FAIL+1)); }
check() { local d=$1; shift; if "$@"; then pass "$d"; else fail "$d"; fi; }
hdr() { printf '\n== %s\n' "$*"; }
nogrep() { ! grep -Eqi -- "$1" <<<"$2"; }   # nogrep <regex> <text>

# ---------------------------------------------------------------- tree under test
TREE=$TMP/tree; mkdir -p "$TREE"
cp -a "$PROJ/rootfs" "$PROJ/pixelbook" "$TREE/"
MODE=current
if [ "${1:-}" = "--patched" ]; then
  MODE=patched
  for p in "$PROJ"/pixelhw/patches/*.patch; do
    (cd "$TREE" && patch -p1 -s < "$p") || { echo "patch failed: $p"; exit 2; }
  done
fi
PB=$TREE/pixelbook/rootfs
SETUP=$TREE/rootfs/usr/local/sbin/pixelbook-setup
echo "Testing the $MODE tree ($TREE)"

# ---------------------------------------------------------------- sandbox
# new_env <name>: fresh fake root state under $TMP/<name>
new_env() {
  E=$TMP/$1; rm -rf "$E"; mkdir -p "$E"/{up,wk}/{etc,usrshare,usrlocal,varlib} "$E/sys/class/dmi/id" "$E/log"
  : > "$E/log/calls"; mkdir -p "$E/up/varlib/pixelbook-kit"
  # /usr/share upper layer: the pixelbook kit as chroot-setup.sh assembles it, plus Intel's
  # upstream EVE UCM profiles (alsa-ucm-conf) so results do not depend on the host's version.
  local K=$E/up/usrshare/pixelbook-kit
  mkdir -p "$K" "$E/up/alsa"
  cp -a "$HERE/fixtures/kit/." "$K/"
  cp -a "$PB/usr/share/pixelbook-kit/paneless" "$K/"
  cp -a "$HERE/fixtures/ucm2" "$E/up/alsa/"
}
# sb <product_name> <cmd...>: run cmd in the sandbox of the current $E
sb() {
  local prod=$1; shift
  printf '%s\n' "$prod" > "$E/sys/class/dmi/id/product_name"
  FAKE_LOG=$E/log/calls PATH="$HERE/stubs:$PATH" \
  bwrap --ro-bind / / --dev /dev --proc /proc \
    --bind "$E/sys" /sys \
    --tmpfs /proc/asound --dir /proc/asound/card0 \
    --bind "$E/up/etc" /etc \
    --overlay-src /usr/share --overlay "$E/up/usrshare" "$E/wk/usrshare" /usr/share \
    --bind "$E/up/alsa" /usr/share/alsa \
    --bind "$E/up/usrlocal" /usr/local \
    --tmpfs /var/lib --bind "$E/up/varlib/pixelbook-kit" /var/lib/pixelbook-kit \
    --bind "$E/log" "$E/log" \
    --ro-bind "$TREE" "$TREE" \
    --die-with-parent -- "$@"
}
snapshot() { (cd "$E/up" && find etc usrlocal usrshare alsa varlib \( -type f -o -type l -o -type c \) | sort); }
UP=; ucm_up() { UP=$E/up/alsa/ucm2; }

command -v bwrap >/dev/null || { echo "bwrap missing"; exit 2; }

# ================================================================ 1. syntax / lint
hdr "1. Syntax"
for f in "$SETUP" "$PB"/usr/local/sbin/* "$PB/usr/local/bin/pixelbook-check"; do
  check "bash -n $(basename "$f")" bash -n "$f"
done
check "python3 compiles pixelbook-tablet" python3 -I -c "import ast,sys; ast.parse(open(sys.argv[1]).read())" "$PB/usr/local/bin/pixelbook-tablet"
if command -v shellcheck >/dev/null; then
  for f in "$SETUP" "$PB"/usr/local/sbin/* "$PB/usr/local/bin/pixelbook-check"; do
    check "shellcheck -S error $(basename "$f")" shellcheck -S error "$f"
  done
else echo "  (shellcheck not installed: skipped)"; fi
for r in "$PB"/etc/udev/rules.d/*.rules; do
  check "udevadm verify $(basename "$r")" udevadm verify --no-style "$r"
done

# ================================================================ 2. non-EVE: nothing happens
hdr "2. Non-EVE machine (QEMU DMI): every script must be inert"
new_env noneve
mkdir -p "$E/sys/kernel/mm/lru_gen" "$E/sys/block/nvme0n1/queue" "$E/sys/class/power_supply/BAT0"
echo 0 > "$E/sys/kernel/mm/lru_gen/min_ttl_ms"; echo "[mq-deadline] none" > "$E/sys/block/nvme0n1/queue/scheduler"
echo Battery > "$E/sys/class/power_supply/BAT0/type"; echo 90 > "$E/sys/class/power_supply/BAT0/capacity"
echo "[auto] inhibit-charge force-discharge" > "$E/sys/class/power_supply/BAT0/charge_behaviour"
printf 'Left Speaker Volume=6\nRight Speaker Volume=6\nLeft Current Limit=31\nRight Current Limit=31\n' > "$E/log/amixer"
export FAKE_AMIXER_STATE=$E/log/amixer
before=$(snapshot)
QEMU="Standard PC (Q35 + ICH9, 2009)"
sb "$QEMU" "$SETUP"; rc=$?
check "pixelbook-setup exits 0" test $rc = 0
after=$(snapshot)
new=$(comm -13 <(echo "$before") <(echo "$after"))
check "pixelbook-setup only writes its log + done marker (got: $(echo $new))" \
  test "$new" = "$(printf 'varlib/pixelbook-kit/done\nvarlib/pixelbook-kit/setup.log')"
check "pixelbook-setup called no systemctl/udevadm/hwdb" test ! -s "$E/log/calls"
for s in pixelbook-amp-guard pixelbook-tune pixelbook-charge-limit; do
  sb "$QEMU" timeout 5 "$PB/usr/local/sbin/$s"; rc=$?
  check "$s exits 0 immediately" test $rc = 0
done
sb "$QEMU" timeout 5 "$PB/usr/local/sbin/pixelbook-amp-guard" --watch
check "pixelbook-amp-guard --watch exits 0 immediately" test $? = 0
check "no amixer cset off EVE" bash -c "! grep -q CSET '$E/log/calls'"
check "lru_gen untouched off EVE" test "$(cat "$E/sys/kernel/mm/lru_gen/min_ttl_ms")" = 0
check "charge_behaviour untouched off EVE" grep -q '^\[auto\]' "$E/sys/class/power_supply/BAT0/charge_behaviour"
out=$(sb "$QEMU" python3 -I "$PB/usr/local/bin/pixelbook-tablet" 2>&1); rc=$?
check "pixelbook-tablet exits 0 silently off EVE" test "$rc:$out" = "0:"
ex=$(sed -n 's/^Exec=//p' "$PB/etc/xdg/autostart/pixelbook-tablet.desktop")
sb "$QEMU" bash -c "${ex#sh -c }" >/dev/null 2>&1   # sh -c '...' quoting reused by bash -c
check "autostart Exec= gate does not start the daemon off EVE" test $? != 0
sb "$QEMU" grep -qix eve /sys/class/dmi/id/product_name; check "autostart grep gate false on QEMU" test $? = 1
sb "Eve" grep -qix eve /sys/class/dmi/id/product_name; check "autostart grep gate true on 'Eve'" test $? = 0

# ConditionFirmware expression used by the units
cf=$(sed -n 's/^ConditionFirmware=//p' "$PB/etc/systemd/system/pixelbook-amp-guard.service")
if systemd-analyze condition "ConditionFirmware=$cf" >/dev/null 2>&1; then hostok=1; else hostok=0; fi
if grep -qix eve /sys/class/dmi/id/product_name 2>/dev/null; then want=1; else want=0; fi
check "ConditionFirmware=$cf evaluates correctly on this host" test $hostok = $want
check "ConditionFirmware glob matches 'Eve'/'EVE'/'eve', not 'Steve'" bash -c '
  for p in Eve EVE eve; do case $p in [Ee][Vv][Ee]) ;; *) exit 1;; esac; done
  case Steve in [Ee][Vv][Ee]) exit 1;; esac'

# ================================================================ 3. EVE: pixelbook-setup
hdr "3. EVE: pixelbook-setup (first boot), then apt Post-Invoke (--ucm-only) twice"
new_env eve; ucm_up
I=$UP/Intel/avs/avs_max98927/Google-Eve-1.0.conf
sha_before=$(sha256sum < "$I")
sb "Eve" "$SETUP"; check "first run exits 0" test $? = 0
check "/etc/keyd/cros.conf = PANELESS layout" grep -q 'PANELESS keyd layout' "$E/up/etc/keyd/cros.conf"
check "modprobe snd-avs.conf installed (dsp_driver=4)" grep -q dsp_driver=4 "$E/up/etc/modprobe.d/snd-avs.conf"
check "no max98357a speaker kill on EVE (no MX98357A ACPI device)" test ! -e "$E/up/etc/modprobe.d/avs-max98357a.conf"
check "WirePlumber speaker cap installed" test -e "$E/up/etc/wireplumber/wireplumber.conf.d/52-pixelbook-speaker-cap.conf"
check "Pro Audio disabled" test -e "$E/up/etc/wireplumber/wireplumber.conf.d/51-disable-pro-audio.conf"
check "TLP EVE override installed" test -e "$E/up/etc/tlp.d/91-pixelbook-eve.conf"
check "libinput keyd quirk installed once" test "$(grep -c '^\[keyd virtual keyboard\]' "$E/up/etc/libinput/local-overrides.quirks")" = 1
check "keyd enabled + started" bash -c "grep -q 'enable keyd.service' '$E/log/calls' && grep -q 'start --no-block keyd.service' '$E/log/calls'"
check "done marker written" test -e "$E/up/varlib/pixelbook-kit/done"
for d in avs_max98927 avs_rt5514 avs_rt5663; do
  check "conf.d/$d/$d.conf -> Intel EVE profile" test "$(readlink "$UP/conf.d/$d/$d.conf")" = "../../Intel/avs/$d/Google-Eve-1.0.conf"
done
check "Intel EVE speaker profile intact after first run" test "$(sha256sum < "$I")" = "$sha_before"
sb "Eve" "$SETUP" --ucm-only
sb "Eve" "$SETUP" --ucm-only
check "Intel EVE speaker profile intact after 2x --ucm-only (apt upgrades)" test "$(sha256sum < "$I")" = "$sha_before"
check "no HOT gains (Speaker Volume 5 / 3.00A) reachable through conf.d/avs_max98927" \
  bash -c "! grep -Eq \"Speaker Volume' [4-6]|3\\.00A\" '$UP/conf.d/avs_max98927/avs_max98927.conf' '$UP/conf.d/avs_max98927/Google-Eve-1.0.conf'"
check "other AVS overrides still installed (avs_da7219)" test -e "$UP/conf.d/avs_da7219/HiFi.conf"
calls=$(cat "$E/log/calls")
if echo "$calls" | grep -E '^systemctl (enable|disable)' | grep -qv -- '--no-reload'; then
  fail "systemctl enable/disable during early boot without --no-reload (each one is a daemon-reload)"
else pass "systemctl enable/disable use --no-reload"; fi

# keyboard hwdb: what does the top row produce with a systemd that has the v263 Eve entry?
hdr "4. Keyboard hwdb: top row must reach keyd as F1-F10, even with systemd v263+ hwdb"
H=$TMP/hwdb; mkdir -p "$H/usr/lib/udev/hwdb.d" "$H/etc/udev/hwdb.d"
cat > "$H/usr/lib/udev/hwdb.d/60-keyboard.hwdb" <<'EOF'
# excerpt of systemd commit 0490b976 (v263): Google Pixelbook (Eve)
evdev:atkbd:dmi:bvn*:bvr*:bd*:svnGoogle:pnEve:*
 KEYBOARD_KEY_3b=back
 KEYBOARD_KEY_3c=refresh
 KEYBOARD_KEY_3d=zoom
 KEYBOARD_KEY_44=volumeup
 KEYBOARD_KEY_5d=controlpanel
 KEYBOARD_KEY_d8=assistant
EOF
cp "$E/up/etc/udev/hwdb.d/"*.hwdb "$H/etc/udev/hwdb.d/" 2>/dev/null
systemd-hwdb update --root="$H" --strict 2>/dev/null; check "hwdb compiles (strict)" test $? = 0
MA='evdev:atkbd:dmi:bvncoreboot:bvrMrChromebox-2609.0:bd09/01/2026:br4.24:svnGoogle:pnEve:pvr1.0:rvnGoogle:rnEve:rvr1.0:cvnGoogle:ct3:cvr:sku:'
q=$(systemd-hwdb query --root="$H" "$MA" 2>/dev/null)
check "scancode 3b (F1 key) -> f1   [got: $(echo "$q" | grep KEY_3b=)]" grep -q 'KEYBOARD_KEY_3b=f1' <<<"$q"
check "scancode 44 (F10 key) -> f10 [got: $(echo "$q" | grep KEY_44=)]" grep -q 'KEYBOARD_KEY_44=f10' <<<"$q"
check "scancode d8 (Assistant) -> leftmeta [got: $(echo "$q" | grep KEY_d8=)]" grep -q 'KEYBOARD_KEY_d8=leftmeta' <<<"$q"

# ================================================================ 5. amp guard
hdr "5. EVE: pixelbook-amp-guard clamps, never raises"
new_env amp
cat > "$E/log/amixer" <<'EOF'
Left Speaker Volume=5
Right Speaker Volume=2
Left Digital Volume=127
Right Digital Volume=40
Left Boost Output Voltage=28
Right Boost Output Voltage=0
Left Current Limit=20
Right Current Limit=3
Left DAI Sel Mux=1
EOF
export FAKE_AMIXER_STATE=$E/log/amixer
sb "Eve" "$PB/usr/local/sbin/pixelbook-amp-guard"; check "exits 0" test $? = 0
v() { grep "^$1=" "$E/log/amixer" | cut -d= -f2; }
check "Left Speaker Volume 5 -> 3"        test "$(v 'Left Speaker Volume')" = 3
check "Right Speaker Volume 2 stays 2"    test "$(v 'Right Speaker Volume')" = 2
check "Left Digital Volume 127 -> 60"     test "$(v 'Left Digital Volume')" = 60
check "Right Digital Volume 40 stays 40"  test "$(v 'Right Digital Volume')" = 40
check "Left Boost 10 V (28) -> 6.5 V (0)" test "$(v 'Left Boost Output Voltage')" = 0
check "Left Current Limit 3.00 A (20) -> 1.70 A (7)" test "$(v 'Left Current Limit')" = 7
check "Right Current Limit 1.30 A (3) stays" test "$(v 'Right Current Limit')" = 3
printf 'Left Speaker Volume=6\nLeft Digital Volume=127\n' > "$E/log/amixer2"   # card without Current Limit ctl
FAKE_AMIXER_STATE=$E/log/amixer2 sb "Eve" "$PB/usr/local/sbin/pixelbook-amp-guard"
check "ignores cards that are not a max98927 pair" test "$(grep -c . "$E/log/amixer2")" = 2 -a "$(grep '^Left Speaker' "$E/log/amixer2")" = "Left Speaker Volume=6"
if grep -q -- '--watch' "$PB/usr/local/sbin/pixelbook-amp-guard"; then
  : > "$E/log/calls"
  sb "Eve" timeout 3 "$PB/usr/local/sbin/pixelbook-amp-guard" --watch
  check "--watch: gain raised while running (alsamixer) is clamped live: Speaker $(v 'Left Speaker Volume'), Current $(v 'Right Current Limit')" \
    test "$(v 'Left Speaker Volume'):$(v 'Right Current Limit')" = "3:7"
  check "service runs the watcher" grep -q 'ExecStart=.*--watch' "$PB/etc/systemd/system/pixelbook-amp-guard.service"
else
  fail "no live protection: a gain raised in alsamixer after boot stays until the next boot (no --watch)"
fi

# ================================================================ 6. tune + charge limit
hdr "6. EVE: pixelbook-tune and pixelbook-charge-limit"
new_env pw
mkdir -p "$E/sys/kernel/mm/lru_gen" "$E/sys/block/nvme0n1/queue" "$E/sys/class/power_supply/BAT0" "$E/sys/class/power_supply/AC"
echo 0 > "$E/sys/kernel/mm/lru_gen/min_ttl_ms"; echo "[mq-deadline] none" > "$E/sys/block/nvme0n1/queue/scheduler"
sb "Eve" "$PB/usr/local/sbin/pixelbook-tune" >/dev/null
check "lru_gen min_ttl_ms = 1000" test "$(cat "$E/sys/kernel/mm/lru_gen/min_ttl_ms")" = 1000
check "nvme scheduler = none" test "$(cat "$E/sys/block/nvme0n1/queue/scheduler")" = none
B=$E/sys/class/power_supply/BAT0; echo Battery > "$B/type"; echo Mains > "$E/sys/class/power_supply/AC/type"
# cl_live <capacity> <initial charge_behaviour>: state while the limiter runs (it restores
# "auto" when stopped, which the last check verifies)
cl_live() {
  echo "$1" > "$B/capacity"; echo "$2" > "$B/charge_behaviour"
  sb "Eve" timeout 3 "$PB/usr/local/sbin/pixelbook-charge-limit" >/dev/null & local pid=$!
  sleep 1.5; LIVE=$(cat "$B/charge_behaviour"); wait $pid
}
cl_live 85 "[auto] inhibit-charge force-discharge"
check "85 % -> inhibit-charge (live: $LIVE)" test "$LIVE" = inhibit-charge
check "stopping the limiter restores auto" test "$(cat "$B/charge_behaviour")" = auto
cl_live 78 "[auto] inhibit-charge force-discharge"
check "78 % (inside hysteresis, fresh start) -> auto, charges on to 80 (live: $LIVE)" test "$LIVE" = auto
cl_live 70 "auto [inhibit-charge] force-discharge"
check "70 % -> auto (live: $LIVE)" test "$LIVE" = auto
echo inhibit-charge > "$B/charge_behaviour"; sb "Eve" "$PB/usr/local/sbin/pixelbook-charge-limit" --restore
check "--restore -> auto" test "$(cat "$B/charge_behaviour")" = auto
echo 100 > "$B/charge_control_end_threshold"; echo 0 > "$B/charge_control_start_threshold"
sb "Eve" timeout 2 "$PB/usr/local/sbin/pixelbook-charge-limit" >/dev/null
check "native EC thresholds used when present (75/80)" test "$(cat "$B/charge_control_start_threshold")/$(cat "$B/charge_control_end_threshold")" = 75/80

# ================================================================ 7. tablet daemon logic
hdr "7. pixelbook-tablet: gating + xrandr parsing + rotation mapping"
out=$(sb "Eve" env -u DISPLAY python3 -I "$PB/usr/local/bin/pixelbook-tablet" 2>&1); rc=$?
check "EVE without X: exits 1 with a message (autostart only runs it in XFCE)" test "$rc" = 1
python3 -I - "$PB/usr/local/bin/pixelbook-tablet" <<'EOF'
import importlib.machinery, importlib.util, sys
loader = importlib.machinery.SourceFileLoader("pt", sys.argv[1])
spec = importlib.util.spec_from_loader("pt", loader); pt = importlib.util.module_from_spec(spec); loader.exec_module(pt)
cases = [
 ("eDP-1 connected primary 2400x1600+0+0 (normal left inverted right x axis y axis) 259mm x 173mm", ("eDP-1", "normal")),
 ("eDP-1 connected primary 1600x2400+0+0 left (normal left inverted right x axis y axis) 259mm x 173mm", ("eDP-1", "left")),
 ("eDP1 connected 2400x1600+0+0 inverted (normal left inverted right x axis y axis) 259mm x 173mm", ("eDP1", "inverted")),
 ("eDP-1 connected (normal left inverted right x axis y axis)", ("eDP-1", "normal")),
]
bad = 0
for line, want in cases:
    pt.run = lambda *a, l=line: "Screen 0: minimum 8 x 8\nDP-1 disconnected (normal left inverted right x axis y axis)\n" + l + "\n"
    got = pt.internal_output()
    print("  %s internal_output %-10s -> %s" % ("PASS" if got == want else "FAIL", want[1], got)); bad += got != want
# rotation mapping: iio-sensor-proxy orientation -> xrandr rotation (defaults)
class C(dict):
    def get(self, k, d=None): return dict.get(self, k, d)
    def getboolean(self, k, d=None): return d
calls = []
pt.run = lambda *a: calls.append(a) or "eDP-1 connected primary 2400x1600+0+0 (normal left inverted right x axis y axis)\n"
d = pt.Daemon.__new__(pt.Daemon); d.cfg = C(); d.schedule_remap = lambda *a: None
for o, want in (("left-up", "left"), ("right-up", "right"), ("bottom-up", "inverted"), ("bogus", None)):
    calls.clear(); d.rotate(o)
    got = [c[-1] for c in calls if c[:1] == ("xrandr",) and "--rotate" in c]
    ok = got == ([want] if want else [])
    print("  %s rotate(%s) -> %s" % ("PASS" if ok else "FAIL", o, got)); bad += not ok
sys.exit(1 if bad else 0)
EOF
check "tablet daemon unit checks" test $? = 0

# ================================================================ 8. systemd ordering
hdr "8. systemd-analyze verify: no ordering cycles (Ubuntu-like plymouth edge emulated)"
U=$TMP/units; mkdir -p "$U/sysinit.target.wants" "$U/multi-user.target.wants" "$U/local-fs.target.d"
cp "$TREE/rootfs/etc/systemd/system/pixelbook-setup.service" "$PB"/etc/systemd/system/*.service "$U/"
ln -s ../pixelbook-setup.service "$U/sysinit.target.wants/"
for s in pixelbook-amp-guard pixelbook-tune pixelbook-charge-limit; do ln -s "../$s.service" "$U/multi-user.target.wants/"; done
# On Ubuntu, local-fs.target ends up after plymouth-start (which is after udev-trigger): this
# edge is what turned the old Before=systemd-udev-trigger.service into a cycle.
printf '[Unit]\nAfter=plymouth-start.service\n' > "$U/local-fs.target.d/ubuntu-like.conf"
vout=$(SYSTEMD_UNIT_PATH="$U:" systemd-analyze verify --man=no "$U"/pixelbook-*.service sysinit.target graphical.target 2>&1)
check "no ordering cycle with the current units" nogrep 'ordering cycle' "$vout"
check "no unit errors" nogrep 'pixelbook-[a-z-]+\.service:' "$(grep -v 'not executable' <<<"$vout")"
sed -i 's/^Before=sysinit.target$/Before=sysinit.target systemd-udev-trigger.service/' "$U/pixelbook-setup.service"
vold=$(SYSTEMD_UNIT_PATH="$U:" systemd-analyze verify --man=no "$U/pixelbook-setup.service" sysinit.target 2>&1)
check "control: the OLD Before=systemd-udev-trigger.service ordering IS reported as a cycle" grep -qi 'ordering cycle' <<<"$vold"

# ================================================================ 9. pixelbook-check on this (non-EVE) host
hdr "9. pixelbook-check on this host (read-only)"
pc=$(bash "$PB/usr/local/bin/pixelbook-check" --no-color 2>&1); rc=$?
check "runs, exit 0" test $rc = 0
check "no [FAIL] lines on a non-EVE machine" nogrep '\[FAIL\]' "$pc"

printf '\n%s tree: %d passed, %d failed\n' "$MODE" "$PASS" "$FAIL"
[ $FAIL = 0 ]
