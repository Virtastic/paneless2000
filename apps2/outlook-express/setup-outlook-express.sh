#!/bin/bash
# PANELESS: Thunderbird (official Mozilla tarball) restyled as Outlook Express 5.5.
# Run INSIDE the chroot after apps2/rootfs has been copied to /. Needs network, gpg, curl, xz, unzip.
#
# packages.mozilla.org has no Thunderbird (checked 2026-12-22: firefox* and mozillavpn only) and Ubuntu's
# "thunderbird" deb is a snap transitional package, so the build installs the signed release tarball:
#   https://archive.mozilla.org/pub/thunderbird/releases/<ver>/linux-x86_64/en-US/thunderbird-<ver>.tar.xz
# verified with SHA256SUMS + SHA256SUMS.asc (Mozilla release key 14F2 6682 D091 6CDD 81E3 7B6D 61B7 B526 D98F 0353).
# Thunderbird's own updater stays off (policies.json); rerun this script to update.
# Env: TB_VERSION (default: current ESR from product-details.mozilla.org, fallback 153.9.0esr)
set -euo pipefail
FPR=14F26682D0916CDD81E37B6D61B7B526D98F0353
OE=/usr/share/paneless/oe
DEST=/opt/thunderbird
ver=${TB_VERSION:-$(curl -fsSL -m 30 https://product-details.mozilla.org/1.0/thunderbird_versions.json 2>/dev/null \
  | python3 -c 'import json,sys; print(json.load(sys.stdin)["THUNDERBIRD_ESR"])' 2>/dev/null || true)}
ver=${ver:-153.9.0esr}
base=https://archive.mozilla.org/pub/thunderbird/releases/$ver
work=$(mktemp -d /var/tmp/paneless-tb.XXXXXX)
trap 'rm -rf -- "$work"' EXIT
echo "== Thunderbird $ver (Outlook Express)"
curl -fsSL -m 120 -o "$work/SHA256SUMS" "$base/SHA256SUMS"
curl -fsSL -m 120 -o "$work/SHA256SUMS.asc" "$base/SHA256SUMS.asc"
curl -fsSL -m 120 -o "$work/KEY" "$base/KEY"
export GNUPGHOME="$work/gnupg"; install -d -m700 "$GNUPGHOME"
gpg -q --import "$work/KEY" 2>/dev/null
gpg --status-fd 1 --verify "$work/SHA256SUMS.asc" "$work/SHA256SUMS" 2>/dev/null | grep -q "VALIDSIG.* $FPR\$" \
  || { echo "!! SHA256SUMS signature is not from the Mozilla release key"; exit 1; }
tarball=linux-x86_64/en-US/thunderbird-$ver.tar.xz
want=$(awk -v f="$tarball" '$2==f{print $1}' "$work/SHA256SUMS")
[ -n "$want" ] || { echo "!! $tarball not listed in SHA256SUMS"; exit 1; }
curl -fSL -m 1200 -o "$work/tb.tar.xz" "$base/$tarball"
echo "$want  $work/tb.tar.xz" | sha256sum -c --quiet
rm -rf "$DEST.new"; install -d "$DEST.new"
tar -xJf "$work/tb.tar.xz" -C "$DEST.new" --strip-components=1
rm -rf "$DEST"; mv "$DEST.new" "$DEST"
# OE skin: autoconfig + policies into the install dir, OE folder names generated from this release
cp -a "$OE/install/." "$DEST/"
bash "$OE/oe-folder-names.sh" "$DEST/omni.ja" "$OE/locale/messenger.properties"
ln -sfn "$DEST/thunderbird" /usr/local/bin/thunderbird
# the snap transitional deb would shadow /usr/local/bin/thunderbird only via /usr/bin; drop it and its seed
if dpkg-query -W -f='${Status} ${Version}' thunderbird 2>/dev/null | grep -q "installed.*snap"; then
  apt-get purge -y -qq thunderbird >/dev/null 2>&1 || dpkg --purge --force-all thunderbird || true
fi
SEED=/var/lib/snapd/seed
if [ -f "$SEED/seed.yaml" ] && grep -q "name: thunderbird" "$SEED/seed.yaml"; then
  python3 - "$SEED/seed.yaml" <<'PY'
import re, sys
p = sys.argv[1]; txt = open(p).read()
parts = re.split(r'(?m)^(?=  -(?: |$))', txt)   # "  -\n    name: x" or "  - name: x"
keep = [s for s in parts if not re.search(r'(?m)^  (?:- |  )name: thunderbird\s*$', s)]
if len(keep) != len(parts) - 1:
    print("  !! seed.yaml layout changed: thunderbird entry not removed")
open(p, 'w').write(''.join(keep))
PY
  rm -f "$SEED"/snaps/thunderbird_*.snap
fi
# default mail program: mailto: -> Outlook Express (xdg + Xfce preferred applications)
install -d /etc/xdg/xfce4
if grep -q '^MailReader=' /etc/xdg/xfce4/helpers.rc 2>/dev/null; then
  sed -i 's/^MailReader=.*/MailReader=paneless-outlook-express/' /etc/xdg/xfce4/helpers.rc
else
  echo "MailReader=paneless-outlook-express" >> /etc/xdg/xfce4/helpers.rc
fi
install -d /usr/share/xfce4/helpers
cat > /usr/share/xfce4/helpers/paneless-outlook-express.desktop <<'H'
[Desktop Entry]
NoDisplay=true
Version=1.0
Encoding=UTF-8
Type=X-XFCE-Helper
X-XFCE-Category=MailReader
X-XFCE-CommandsWithParameter=paneless-outlook-express -compose "%s"
Icon=msimn
Name=Outlook Express
X-XFCE-Commands=paneless-outlook-express
H
for f in /usr/share/applications/mimeapps.list /etc/xdg/mimeapps.list; do
  [ -f "$f" ] || printf '[Default Applications]\n' >"$f"
  grep -q '^\[Default Applications\]' "$f" || printf '\n[Default Applications]\n' >>"$f"
  sed -i '/^x-scheme-handler\/mailto=/d; /^message\/rfc822=/d' "$f"
  sed -i '/^\[Default Applications\]/a x-scheme-handler/mailto=paneless-outlook-express.desktop\nmessage/rfc822=paneless-outlook-express.desktop' "$f"
done
update-desktop-database -q /usr/share/applications 2>/dev/null || true
echo "   installed $DEST ($ver); Outlook Express is the mailto: handler"
