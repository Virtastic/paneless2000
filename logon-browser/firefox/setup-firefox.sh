#!/bin/bash
# PANELESS: Firefox (Mozilla .deb) restyled as Internet Explorer 5. Run INSIDE the chroot after
# logon-browser/firefox/rootfs has been copied to / (apt source, pin, key, autoconfig, policies,
# chrome files, desktop override, snap-cleanup unit). Uses chroot-setup.sh's APT array if set.
set -euo pipefail
APT_OPTS=("${APT[@]:-}")
[ -n "${APT_OPTS[0]}" ] || APT_OPTS=()
# chroot-setup.sh restricts apt to /tmp/apt-src: add Mozilla's source there too
if [ -d /tmp/apt-src ]; then cp /etc/apt/sources.list.d/mozilla.sources /tmp/apt-src/; fi
gpg --show-keys --with-colons /etc/apt/keyrings/packages.mozilla.org.asc 2>/dev/null \
  | grep -q '^fpr:*35BAA0B33E9EB396F59CA838C0BA5CE6DC6315A3:' || { echo "!! Mozilla key fingerprint mismatch"; exit 1; }

# 1. drop Ubuntu's snap-transitional firefox deb (its maintainer scripts expect snapd; tolerate failure)
if dpkg-query -W -f='${Status}' firefox 2>/dev/null | grep -q "install ok installed"; then
  if dpkg-query -W -f='${Version}' firefox | grep -q snap; then
    apt-get "${APT_OPTS[@]}" purge -y -qq firefox >/dev/null 2>&1 || dpkg --purge --force-all firefox || true
  fi
fi
# 2. remove the Firefox snap from the seed so it is never installed (live session + installed system)
SEED=/var/lib/snapd/seed
if [ -f "$SEED/seed.yaml" ] && grep -q "name: firefox" "$SEED/seed.yaml"; then
  python3 - "$SEED/seed.yaml" <<'PY'
import sys, re
p = sys.argv[1]; txt = open(p).read()
# seed.yaml: "snaps:\n  -\n    name: x\n    channel: ..\n    file: ..\n" (or "  - name: x") -> drop the entry
parts = re.split(r'(?m)^(?=  -(?: |$))', txt)
keep = [s for s in parts if not re.search(r'(?m)^  (?:- |  )name: firefox\s*$', s)]
if len(keep) != len(parts) - 1:
    print("  !! seed.yaml layout changed: firefox entry not removed")
open(p, 'w').write(''.join(keep))
PY
  rm -f "$SEED"/snaps/firefox_*.snap
fi
# 3. the real Firefox from packages.mozilla.org (pinned at 1000; Ubuntu's firefox* pinned at -1)
apt-get "${APT_OPTS[@]}" update -qq
apt-get "${APT_OPTS[@]}" install -y -qq --no-install-recommends firefox >/dev/null
apt-cache "${APT_OPTS[@]}" policy firefox | sed -n '1,4p'
# 4. IE5 skin files are in place via the rootfs overlay; first-boot snap safety net
systemctl enable paneless-firefox-snap-cleanup.service >/dev/null 2>&1 || true
# 5. defaults: Firefox stays the web browser (desktop id firefox.desktop, shown as "Internet Explorer")
install -d /etc/xdg/xfce4
if grep -q '^WebBrowser=' /etc/xdg/xfce4/helpers.rc 2>/dev/null; then
  sed -i 's/^WebBrowser=.*/WebBrowser=firefox/' /etc/xdg/xfce4/helpers.rc
else
  echo "WebBrowser=firefox" >> /etc/xdg/xfce4/helpers.rc
fi
update-alternatives --set x-www-browser /usr/bin/firefox >/dev/null 2>&1 || true
