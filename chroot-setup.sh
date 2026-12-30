#!/bin/bash
# Runs INSIDE the chroot (minimal + standard layers, changes captured in the new layer).
set -euo pipefail
S=/tmp/paneless-stage
log() { echo "  -- $*"; }

# Never start services inside the chroot
printf '#!/bin/sh\nexit 101\n' > /usr/sbin/policy-rc.d; chmod +x /usr/sbin/policy-rc.d
trap 'rm -f /usr/sbin/policy-rc.d' EXIT

log "packages"
# Build-time apt: only the Ubuntu mirrors (the image's own sources include file:/cdrom,
# which the installer manages; we leave that config untouched).
mkdir -p /tmp/apt-src
cp /etc/apt/sources.list.d/ubuntu.sources /tmp/apt-src/
# A connection that stands still must not hang the build (2026-12-23: 22 minutes in "wine"): one request at a time, give up and try again.
APT=(-o Dir::Etc::SourceList=/dev/null -o Dir::Etc::SourceParts=/tmp/apt-src
     -o Acquire::Retries=5 -o Acquire::http::Timeout=60 -o Acquire::https::Timeout=60 -o Acquire::http::Pipeline-Depth=0)
apt-get "${APT[@]}" update -qq
PKGS=(
  marco mate-settings-daemon-common picom gtk2-engines-pixbuf xfce4-panel-profiles   # PANELESS requirements
  fonts-wine                                             # free Tahoma clone (Wine project)
  plymouth-theme-script plymouth-label                   # boot/shutdown splash engine
  keyd                                                   # Pixelbook top-row keys (only enabled on EVE)
  tlp thermald systemd-zram-generator                    # battery + thermals + zram
  intel-media-va-driver-non-free vainfo                  # hardware video decode on HD 615
  iio-sensor-proxy onboard                               # Pixelbook auto-rotation + on-screen keyboard (tablet mode)
  python3-pil                                            # renders boot artwork; used by the art importer
  libcanberra-gtk3-module gnome-session-canberra sound-theme-freedesktop   # Win2K event sounds
  pulseaudio-utils pipewire-bin alsa-utils python3-gi gir1.2-gtk-3.0 libglib2.0-bin   # players, Shut Down dialog, gdbus
  gtkterm orca                                           # Start menu backends: HyperTerminal, Narrator
)
avail=()
for p in "${PKGS[@]}"; do
  if apt-cache "${APT[@]}" show "$p" >/dev/null 2>&1; then avail+=("$p"); else echo "  !! package not in archive: $p"; fi
done
apt-get "${APT[@]}" install -y -qq --no-install-recommends "${avail[@]}" >/dev/null
# Not Windows 2000 programs, and the owner does not want them (2026-12-22). Their own libraries go with the autoremove at the end.
# Unused (user, 2026-12-24: "take them out"): kernel developers' tools, the old help viewer, LibreOffice's spare pictures, and programs whose
# Windows 2000 counterpart is ours. Installed machines keep them (update/make-update). Keep cpp (xrdb, so the whole desktop, needs it),
# the compiler (the games installer builds with it) and xfburn (the only program that writes CDs).
UNUSED=(linux-perf bpftrace bpfcc-tools python3-bpfcc libbpfcc bpftool trace-cmd ubuntu-kernel-accessories libc6-dbg libclang-cpp21 libclang1-21
        yelp yelp-xsl libyelp-1-0 libwebkitgtk-6.0-4 libjavascriptcoregtk-6.0-1
        libreoffice-style-yaru libreoffice-style-elementary
        sgt-puzzles sgt-launcher gnome-mines gnome-sudoku mate-calc mate-calc-common xfce4-taskmanager catfish gucharmap gnome-font-viewer
        baobab xfce4-dict mugshot menulibre gigolo gnome-accessibility-themes libgtk-4-bin memtest86+)
NOTWIN=()
for p in hexchat hexchat-common hexchat-lua hexchat-perl hexchat-plugins hexchat-python3 gimp gimp-data libgimp-3.0-0 gir1.2-gimp-3.0 \
         transmission-gtk transmission-common rhythmbox rhythmbox-data rhythmbox-plugins rhythmbox-plugin-alternative-toolbar librhythmbox-core10 \
         xubuntu-docs "${UNUSED[@]}"; do
  [ "$(dpkg-query -W -f='${db:Status-Abbrev}' "$p" 2>/dev/null | cut -c1-2)" = ii ] && NOTWIN+=("$p")
done
[ ${#NOTWIN[@]} = 0 ] || apt-get "${APT[@]}" purge -y -qq "${NOTWIN[@]}" >/dev/null || echo "  !! HexChat, GIMP, Transmission, Rhythmbox, the Xubuntu help or the unused programs could not be removed"
for p in xubuntu-desktop-minimal xfce4-session x11-xserver-utils atril cpp gcc xfburn libreoffice-writer; do   # nothing else may go with them
  dpkg-query -W -f='${db:Status-Abbrev}' "$p" 2>/dev/null | grep -q ^ii || { echo "  !! slim: $p was removed too"; exit 1; }
done

log "PANELESS theme files"
install -d /usr/share/themes /usr/share/icons /usr/share/paneless
cp -a "$S/PANELESS/Theme/PANELESS" /usr/share/themes/
cp -a "$S/PANELESS/Icons/Idk2k" /usr/share/icons/
cp -a "$S/PANELESS/Cursors/Chicago95 Standard Cursors" /usr/share/icons/Chicago95_Standard_Cursors
cp -a "$S/Redmond97/Redmond97 Millennium" /usr/share/themes/
install -Dm644 "$S/PANELESS/Lightdm/lightdm-gtk-greeter.css" /usr/share/themes/PANELESS/gtk-3.0/apps/lightdm-gtk-greeter.css
install -m644 "$S/PANELESS/Misc/windowsstart2.png" /etc/windowsstart2.png       # path baked into the panel profile
install -m644 "$S/PANELESS/Misc/Background.png" /usr/share/paneless/Background.png
install -m644 "$S/PANELESS/Misc/Panel-profiles/PANELESS.tar.bz2" /usr/share/paneless/PANELESS.tar.bz2
sed -i 's/^use-damage = false;/use-damage = true;   # PANELESS: only redraw what changed (battery)/' "$S/PANELESS/Misc/picom.conf"
install -m644 "$S/PANELESS/Misc/picom.conf" /usr/share/paneless/picom.conf
# Idk2k upstream bugs: empty PNGs/dangling links draw blanks; inline comment breaks Inherits
find /usr/share/icons/Idk2k -type f -size 0 \( -name '*.png' -o -name '*.svg' \) -delete
find /usr/share/icons/Idk2k -xtype l -delete
sed -i 's/^Inherits=.*/Inherits=hicolor/' /usr/share/icons/Idk2k/index.theme
# Original Windows 2000 SP4 icons, overlaid on Idk2k
rm -rf /usr/share/icons/Win2K; cp -a "$S/Win2K-icons" /usr/share/icons/Win2K
rm -f /usr/share/icons/Win2K/BUILD-LOG.tsv
for t in Win2K Idk2k; do gtk-update-icon-cache -f -t -q /usr/share/icons/$t 2>/dev/null || true; done
# Win2K-style Start menu layout + folder names, for every new user
install -d /etc/skel/.config/menus /etc/skel/.local/share/desktop-directories
cp -a "$S/PANELESS/Misc/menus/applications-merged" "$S/PANELESS/Misc/menus/xfce-applications.menu" /etc/skel/.config/menus/
cp -a "$S/PANELESS/Misc"/xfce-*.directory /etc/skel/.local/share/desktop-directories/
# Default cursor for X apps that don't read xsettings
update-alternatives --install /usr/share/icons/default/index.theme x-cursor-theme \
  /usr/share/icons/Chicago95_Standard_Cursors/index.theme 90 >/dev/null 2>&1 || true
# Licences/credits travel with the files
install -d /usr/share/doc/paneless
cp -a "$S/PANELESS/README.md" "$S/PANELESS/CREDITS" /usr/share/doc/paneless/ 2>/dev/null || true
cp -a "$S/PANELESS"/LICENSE* /usr/share/doc/paneless/ 2>/dev/null || true
cp -a "$S/Redmond97"/LICENSE* /usr/share/doc/paneless/ 2>/dev/null || true

log "rootfs overlay (session setup, login screen, power, Pixelbook kit)"
cp -a "$S/rootfs/." /
chmod 755 /usr/local/bin/paneless-session-setup /usr/local/lib/paneless/logon-cover /usr/local/sbin/pixelbook-setup
chmod 755 /usr/local/lib/paneless/end_session.py /usr/local/lib/paneless/x-first-paint /usr/local/bin/paneless-powerbutton /usr/local/bin/xfce4-session-logout /usr/local/lib/paneless/cmd/shutdown-cmd      # log off / shut down, first paint of every X server
systemctl enable paneless-quiet-end.service >/dev/null      # shut down / restart end behind the picture, not in console text
glib-compile-schemas /usr/share/glib-2.0/schemas

log "Windows 2000 screen savers (screensavers/)"
cp -a "$S/screensavers/rootfs/." /
chmod 755 /usr/local/bin/paneless-ssaver /usr/local/bin/paneless-screensaver-apply /usr/local/bin/paneless-screensaver-lockd

log "WordPad, Outlook Express, Win2K icons (apps2/)"
apt-get "${APT[@]}" install -y -qq --no-install-recommends curl gpg xz-utils unzip >/dev/null || true
cp -a "$S/apps2/rootfs/." /
chmod 755 /usr/local/bin/paneless-wordpad /usr/local/bin/paneless-outlook-express /usr/local/sbin/paneless-oe-snap-chrome 2>/dev/null || true
python3 -m compileall -q /usr/lib/paneless-wordpad
gtk-update-icon-cache -f -t -q /usr/share/icons/Win2K || true
bash "$S/apps2/outlook-express/setup-outlook-express.sh" || echo "  !! Outlook Express (Thunderbird) setup failed; launcher falls back to the snap"
chmod 755 /usr/lib/paneless/oe-tray /usr/share/paneless/oe/oe-folder-names.sh   # oexpress/: envelope beside the clock, folder names

log "System Tools: Disk Cleanup, Disk Defragmenter, Backup, Magnifier (systools/)"
apt-get "${APT[@]}" install -y -qq --no-install-recommends e2fsprogs util-linux polkitd pkexec x11-utils zstd gir1.2-atspi-2.0 >/dev/null || echo "  !! some systools packages missing"
cp -a "$S/systools/rootfs/." /
chmod 755 /usr/libexec/paneless-systools-helper /usr/local/bin/paneless-{cleanmgr,dfrg,ntbackup,magnify}
gtk-update-icon-cache -f -q /usr/share/icons/Win2K || true

log "Command Prompt: Win2K console window, cmd mode, DOS commands"
apt-get "${APT[@]}" install -y -qq --no-install-recommends gir1.2-vte-2.91 python3-gi-cairo gir1.2-pango-1.0 traceroute wmctrl >/dev/null || echo "  !! some cmd packages missing"
cp -a "$S/cmd/rootfs/." /
chmod 755 /usr/local/bin/paneless-console /usr/local/bin/paneless-cmd /usr/local/bin/cmd \
          /usr/local/lib/paneless/cmd/cmd-shell /usr/local/lib/paneless/cmd/wincmd /usr/local/lib/paneless/cmd/cmdlang /usr/local/lib/paneless/cmd/wintools /usr/local/lib/paneless/cmd/winnet
ln -sf cmd /usr/local/bin/cmd.exe
fc-cache -f /usr/share/fonts/truetype/paneless

log "Administrative Tools: Computer Management, Device Manager, Disk Management, Services, Event Viewer, Registry Editor, System Information"
cp -a "$S/admintools/rootfs/." /
chmod 0755 /usr/local/libexec/paneless-admintools-helper /usr/local/bin/{compmgmt,devmgmt,diskmgmt,services,eventvwr,regedit,regedt32,msinfo32}
chown root:root /usr/local/libexec/paneless-admintools-helper /usr/share/polkit-1/actions/org.paneless.admintools.policy
gtk-update-icon-cache -f -q /usr/share/icons/Win2K || true
update-desktop-database -q /usr/local/share/applications || true

log "Win2K network tray, Network and Dial-up Connections, Wi-Fi chooser, Bluetooth"
apt-get "${APT[@]}" install -y -qq --no-install-recommends network-manager network-manager-gnome gir1.2-nm-1.0 \
  bluez blueman rfkill libspa-0.2-bluetooth >/dev/null || echo "  !! some network packages missing"
cp -a "$S/network/rootfs/." /
chmod 755 /usr/local/bin/paneless-nettray /usr/local/bin/paneless-ncpa /usr/local/bin/paneless-netstatus \
          /usr/local/bin/paneless-wireless /usr/local/bin/paneless-bluetooth /usr/local/bin/paneless-connect-wizard \
          /usr/local/bin/paneless-network-setup
gtk-update-icon-cache -f -t -q /usr/share/icons/hicolor

log "Everyday Win2K: Getting Started, Help, Windows Update, tray volume/power, wallpapers"
apt-get "${APT[@]}" install -y -qq --no-install-recommends gir1.2-webkit2-4.1 packagekit gir1.2-packagekitglib-1.0 \
  gir1.2-upowerglib-1.0 upower pulseaudio-utils wmctrl network-manager-gnome mate-polkit >/dev/null || echo "  !! some everyday packages missing"
cp -a "$S/everyday/rootfs/." /
chmod 755 /usr/local/bin/paneless-welcome /usr/local/bin/paneless-help /usr/local/bin/paneless-windowsupdate \
          /usr/local/bin/paneless-tray /usr/local/bin/paneless-everyday-setup

log "Win2K accessories: Calculator, Paint, Minesweeper, Solitaire, FreeCell, Sound Recorder, Media Player, Character Map"
apt-get "${APT[@]}" install -y -qq --no-install-recommends python3-gi-cairo python3-cairo gir1.2-gdkpixbuf-2.0 gir1.2-pango-1.0 \
  gir1.2-gstreamer-1.0 gir1.2-gst-plugins-base-1.0 gstreamer1.0-plugins-base gstreamer1.0-plugins-good gstreamer1.0-gtk3 \
  gstreamer1.0-pipewire gstreamer1.0-libav gstreamer1.0-plugins-ugly ristretto gtkterm >/dev/null || echo "  !! some accessories packages missing"
# MPEG-1 video (.mpg, CDs of the 1990s) in Windows programs: two parts of gstreamer1.0-plugins-bad, the whole package brings 110 MB more.
# The splitter alone is not enough: without the parser the picture is full of wrong blocks.
( d=$(mktemp -d) && cd "$d" && chmod 755 . && apt-get "${APT[@]}" download -qq gstreamer1.0-plugins-bad >/dev/null && dpkg-deb -x gstreamer1.0-plugins-bad_*.deb x &&
  install -m 644 x/usr/lib/x86_64-linux-gnu/gstreamer-1.0/libgst{mpegpsdemux,videoparsersbad}.so /usr/lib/x86_64-linux-gnu/gstreamer-1.0/ && cd / && rm -rf "$d"
) || echo "  !! no MPEG-1 video for Windows programs"
ldd /usr/lib/x86_64-linux-gnu/gstreamer-1.0/libgstvideoparsersbad.so 2>&1 | grep -q "not found" && echo "  !! MPEG-1 parser: a library is missing"
cp -a "$S/accessories/rootfs/." /
cp -a "$S/accessories2/rootfs/." /      # original cards, icons and dialog layouts, saver textures, help topics
chmod 755 /usr/local/bin/paneless-calc /usr/local/bin/paneless-winmine /usr/local/bin/paneless-sol \
  /usr/local/bin/paneless-freecell /usr/local/bin/paneless-mspaint /usr/local/bin/paneless-sndrec32 \
  /usr/local/bin/paneless-mplayer2 /usr/local/bin/paneless-charmap /usr/local/bin/paneless-import-cards
python3 -m compileall -q /usr/lib/paneless-accessories
mkdir -p /usr/local/share/applications
for d in org.xfce.ristretto gtkterm gucharmap; do
  [ -f /usr/share/applications/$d.desktop ] && sed '/^NoDisplay=/d; /^\[Desktop Entry\]/a NoDisplay=true' /usr/share/applications/$d.desktop \
    > /usr/local/share/applications/$d.desktop
done
cat >> /etc/xdg/mimeapps.list <<'MIME'
[Default Applications]
image/bmp=paneless-mspaint.desktop
audio/x-wav=paneless-mplayer2.desktop
audio/mpeg=paneless-mplayer2.desktop
video/x-msvideo=paneless-mplayer2.desktop
video/mp4=paneless-mplayer2.desktop
application/rtf=paneless-wordpad.desktop
image/png=paneless-imaging.desktop
image/jpeg=paneless-imaging.desktop
image/tiff=paneless-imaging.desktop
MIME

log "Win2K Start menu + Run dialog"
cp -a "$S/startmenu/rootfs/." /
chmod 755 /usr/local/bin/paneless-startmenu /usr/local/bin/paneless-startmenu-toggle /usr/local/bin/paneless-run /usr/local/lib/paneless/startmenu-panel-setup

log "Windows Security (Ctrl+Alt+Del), Task Manager, Computer Locked"
apt-get "${APT[@]}" install -y --no-install-recommends light-locker
cp -a "$S/security/rootfs/." /
chmod 755 /usr/local/bin/paneless-security /usr/local/bin/paneless-taskmgr /usr/local/bin/paneless-lock \
          /usr/local/lib/paneless/security/*.py
glib-compile-schemas /usr/share/glib-2.0/schemas
[ -f /usr/share/applications/xfce4-taskmanager.desktop ] && \
  sed -i '/^\[Desktop Entry\]/a NoDisplay=true' /usr/share/applications/xfce4-taskmanager.desktop

log "PANELESS fonts + HiDPI (pixel-exact Tahoma, 2x cursors, crisp marco buttons)"
cp -a "$S/fonts/rootfs/." /
chmod 755 /usr/local/bin/paneless-hidpi /usr/local/lib/paneless/xcursor-add-2x.py /usr/local/lib/paneless/marco-vectorize-buttons.py
fc-cache -f >/dev/null
python3 /usr/local/lib/paneless/xcursor-add-2x.py /usr/share/icons/Chicago95_Standard_Cursors 2 3
python3 /usr/local/lib/paneless/marco-vectorize-buttons.py "/usr/share/themes/Redmond97 Millennium"

log "theme-fixes: Win2K palette, menus, widgets, marco frames, message boxes, xfconf defaults"
cp -a "$S/theme-fixes/rootfs/." /
chmod 755 /usr/local/lib/paneless/theme-fixes/*.py /usr/local/lib/paneless/theme-fixes/desktop-icon-order
bash "$S/theme-fixes/apply.sh"

log "helpbtn: Win2K '?' caption button (patched marco, theme-3, What's This? helper)"
# animations/ (staged as hidpi2/marco): +paneless15 = 1016, the X greyed on questions with only Yes and No, 1015, no size pointer after a window closed over another at 2x, 1014, dialogs stay away after Show Desktop, 1011, no size pointer under menus opened by keyboard, 1010, full arrow-key step at 2x, and 1006, flying captions, busy pointer, and 1007+1008 (keys/), keyboard focus, on +paneless5 = 1005, the system menu for taskbar buttons, on hidpi2's +paneless4 = games2 +paneless3 (helpbtn 1001, wmpolish 1002, games2 1003: no "(as superuser)" on
# Flatpak windows) plus patch 1004 (caption icon at 2x = 16 px mini icon pixel-doubled)
if apt-get "${APT[@]}" install -y -qq --allow-downgrades "$S"/hidpi2/marco/debs/*.deb >/dev/null; then
  apt-mark hold marco marco-common libmarco-private2 >/dev/null   # keep the patched marco across updates
else
  echo "  !! patched marco not installed; stock marco draws dialogs without the ? button"
fi
cp -a "$S/helpbtn/rootfs/." /
python3 "$S/helpbtn/make-theme3.py" "/usr/share/themes/Redmond97 Millennium"
log "hidpi2, tray: xfce4-panel +paneless6 (2x taskbar icons = 16 px doubled, no tray arrow, Win2K tray cells and taskbar menu, system menu on taskbar buttons, button pressed while a box is open), crisp-bitmap helper"
if apt-get "${APT[@]}" install -y -qq --allow-downgrades "$S"/hidpi2/xfce4-panel/debs/*.deb >/dev/null; then
  apt-mark hold xfce4-panel libxfce4panel-2.0-4 >/dev/null   # keep the patched panel across updates
else
  echo "  !! patched xfce4-panel not installed; 2x taskbar icons stay the 32 px art, tray keeps a gap"
fi
cp -a "$S/hidpi2/rootfs/." /   # /usr/lib/python3/dist-packages/paneless_crisp.py
python3 "$S/wmpolish/fix-frames.py" "/usr/share/themes/Redmond97 Millennium"   # Win2K 3 px dialog frames, 18 px captions
python3 "$S/fidelity4/fix-caption-gradient.py" "/usr/share/themes/Redmond97 Millennium" \
  || echo "  !! fix-caption-gradient failed; captions keep the full-width gradient"   # Win2K: gradient ends at the buttons
cp -a "$S/whatsthis/rootfs/." /    # authentic Win2K What's This? texts (whatsthis/)
glib-compile-schemas /usr/share/glib-2.0/schemas

log "Win2K 'Log On to Windows' greeter + Firefox restyled as Internet Explorer 5"
cp -a "$S/logon-browser/greeter/rootfs/." /
( . "$S/logon-browser/greeter/setup-greeter.sh" )   # subshell inherits the APT array
cp -a "$S/logon-browser/firefox/rootfs/." /
( . "$S/logon-browser/firefox/setup-firefox.sh" )   # subshell inherits the APT array

log "IE5/OE fonts + authentic IE 5.01 toolbar art (iefonts/)"
cp -a "$S/iefonts/rootfs/." /   # after logon-browser: replaces its ie5 toolbar art

log "Internet Options: the Win2K Internet Properties sheet for Internet Explorer/Firefox (inetcpl/)"
cp -a "$S/inetcpl/rootfs/." /
chown root:root /usr/local/libexec/paneless-advisor-helper /usr/share/polkit-1/actions/org.paneless.advisor.policy; chmod 755 /usr/local/libexec/paneless-advisor-helper /usr/lib/paneless/ie-shortcut
chmod 755 /usr/local/bin/paneless-inetcpl
python3 -m compileall -q /usr/lib/paneless/inetcpl
cat >> /etc/xdg/mimeapps.list <<'MIME'
[Default Applications]
x-scheme-handler/http=firefox.desktop
x-scheme-handler/https=firefox.desktop
text/html=firefox.desktop
application/xhtml+xml=firefox.desktop
MIME

log "GRUB: Windows 2000 NTLDR boot menu"
cp -a "$S/grub/rootfs/." /
chmod 755 /etc/grub.d/00_0paneless_toplevel /etc/grub.d/09_paneless /etc/grub.d/25_paneless_end /etc/grub.d/42_paneless_f8
chmod 644 /etc/default/grub.d/90-paneless.cfg
install -d /usr/share/paneless/grub/themes /usr/share/doc/paneless
rm -rf /usr/share/paneless/grub/themes/ntldr
cp -a "$S/grub/theme/ntldr" /usr/share/paneless/grub/themes/
install -m644 "$S/grub/SOURCES.md" /usr/share/doc/paneless/grub-SOURCES.md

log "Windows 2000 sound scheme"
install -d /usr/share/sounds/Windows2000 /usr/share/paneless/media
cp -a "$S/sounds/theme/Windows2000/." /usr/share/sounds/Windows2000/
cp -a "$S/sounds/wav/." /usr/share/paneless/media/
cp -a "$S/sounds/rootfs/." /
chmod 755 /usr/local/bin/paneless-session-sounds /usr/local/bin/paneless-shutdown /usr/local/lib/paneless/shutdown-dialog.py
chmod 644 /usr/local/lib/paneless/sound-lib.sh /etc/paneless/sounds.conf
for f in /etc/xdg/autostart/libcanberra-login-sound.desktop; do
  [ -e "$f" ] && ! grep -q '^NotShowIn=.*XFCE' "$f" && echo 'NotShowIn=XFCE;' >> "$f"
done

log "Games package (run 'sudo install-games' after installing)"
rm -rf /usr/share/paneless-games; cp -a "$S/games" /usr/share/paneless-games
chmod 755 /usr/share/paneless-games/paneless-game /usr/share/paneless-games/paneless-games-folders /usr/share/paneless-games/paneless-games-install /usr/share/paneless-games/ask-password
ln -sf /usr/share/paneless-games/paneless-games-install /usr/local/sbin/paneless-games-install
ln -sf /usr/share/paneless-games/paneless-games-install /usr/local/sbin/install-games   # the name users see: PANELESS must never show

log "Xubuntu defaults -> PANELESS (new users + live session)"
X=/etc/xdg/xdg-xubuntu/xfce4/xfconf/xfce-perchannel-xml
sed -i -e 's|name="ThemeName" type="string" value="[^"]*"|name="ThemeName" type="string" value="PANELESS"|' \
       -e 's|name="IconThemeName" type="string" value="[^"]*"|name="IconThemeName" type="string" value="Win2K"|' \
       -e 's|name="CursorThemeName" type="string" value="[^"]*"|name="CursorThemeName" type="string" value="Chicago95_Standard_Cursors"|' \
       -e 's|name="FontName" type="string" value="[^"]*"|name="FontName" type="string" value="Tahoma 8"|' \
       -e 's|name="Antialias" type="int" value="[^"]*"|name="Antialias" type="int" value="-1"|' \
       -e 's|name="RGBA" type="string" value="[^"]*"|name="RGBA" type="string" value="none"|' \
       -e 's|name="Lcdfilter" type="string" value="[^"]*"|name="Lcdfilter" type="string" value="lcdnone"|' \
       -e 's|name="CursorThemeSize" type="int" value="[^"]*"|name="CursorThemeSize" type="int" value="32"|' \
       -e 's|name="DPI" type="int" value="[^"]*"|name="DPI" type="int" value="96"|' \
       -e 's|name="HintStyle" type="string" value="[^"]*"|name="HintStyle" type="string" value="hintfull"|' \
       "$X/xsettings.xml"
python3 - "$X/xsettings.xml" <<'EOF'
import re, sys
p = sys.argv[1]; s = open(p).read()
want = {"SoundThemeName": ('string', 'Windows2000'), "EnableEventSounds": ('bool', 'true'),
        "EnableInputFeedbackSounds": ('bool', 'false')}
for name, (typ, val) in want.items():
    pat = r'<property name="%s" type="[^"]*" value="[^"]*"/>' % name
    new = '<property name="%s" type="%s" value="%s"/>' % (name, typ, val)
    s = re.sub(pat, new, s) if re.search(pat, s) else re.sub(r'(<property name="Net" type="empty">)', r'\1\n    ' + new, s, count=1)
open(p, "w").write(s)
EOF
# Session window manager: marco (gradient titlebars) instead of xfwm4
python3 - "$X/xfce4-session.xml" <<'EOF'
import sys, re
p = sys.argv[1]; s = open(p).read()
new = '''<property name="Client0_Command" type="array">
        <value type="string" value="marco"/>
        <value type="string" value="--replace"/>
        <value type="string" value="--no-composite"/>
      </property>'''
s2 = re.sub(r'<property name="Client0_Command" type="array">.*?</property>', new, s, count=1, flags=re.S)
assert s2 != s, "Client0_Command not found"
open(p, "w").write(s2)
EOF
# No "Thunar --daemon" session client: it owns org.xfce.FileManager on the session bus, so folders
# opened from the desktop (e.g. the Games shortcut) came up in Thunar with /home/... paths instead of
# Explorer (whose D-Bus service file is activated when nobody owns the name).
python3 - "$X/xfce4-session.xml" <<'EOF'
import sys
import xml.etree.ElementTree as ET
p = sys.argv[1]; t = ET.parse(p); n = 0
for sess in t.getroot().iter("property"):
    count = sess.find("property[@name='Count']")
    if count is None:
        continue
    props = {c.get("name"): c for c in sess.findall("property")}
    total = int(count.get("value")); keep = []
    for i in range(total):
        cmd = props.get("Client%d_Command" % i)
        group = [c for k, c in props.items() if k.startswith("Client%d_" % i)]
        for c in group:
            sess.remove(c)
        if cmd is not None and cmd.find("value").get("value") in ("Thunar", "thunar"):
            n += 1
            continue
        keep.append(group)
    for j, group in enumerate(keep):
        for c in group:
            c.set("name", "Client%d_%s" % (j, c.get("name").split("_", 1)[1]))
            sess.append(c)
    count.set("value", str(len(keep)))
assert n, "Thunar --daemon session client not found"
ET.indent(t, space="  ")
t.write(p, encoding="UTF-8", xml_declaration=True)
EOF

log "Plymouth: PANELESS boot + shutdown screens"
T=/usr/share/plymouth/themes/paneless
install -d "$T"
install -m644 "$S/plymouth/paneless.plymouth" "$S/plymouth/paneless.script" "$T/"
WF=/usr/share/fonts/truetype/wine
REG=$(ls $WF/tahoma.ttf 2>/dev/null || fc-match -f '%{file}' 'Tahoma')
BOLD=$(ls $WF/tahomabd.ttf 2>/dev/null || fc-match -f '%{file}' 'Tahoma:bold')
cp "$S"/plymouth/rendered/*.png "$T/"   # native-resolution Win2K art (render_hires.py)
update-alternatives --install /usr/share/plymouth/themes/default.plymouth default.plymouth "$T/paneless.plymouth" 200 >/dev/null
update-alternatives --set default.plymouth "$T/paneless.plymouth" >/dev/null
# native-resolution art: never let plymouth's HiDPI auto-scale (2x on eve) pick the 640x480 fallback
printf '[Daemon]\nTheme=paneless\nDeviceScale=1\n' > /etc/plymouth/plymouthd.conf

log "Pixelbook kit (applied on first boot only if hardware is EVE)"
K=/usr/share/pixelbook-kit
install -d "$K/keyboard" "$K/audio" "$K/ucm"
cp -a "$S/cros-keyboard-map/configs/cros-pixel.conf" "$S/cros-keyboard-map/configs/61-pixel-keyboard.hwdb" \
      "$S/cros-keyboard-map/local-overrides.quirks" "$K/keyboard/"
cp -a "$S/chromebook-linux-audio/conf" "$K/audio/"
cp -a "$S/alsa-ucm-conf-cros/ucm2" "$S/alsa-ucm-conf-cros/overrides" "$K/ucm/"
for r in cros-keyboard-map chromebook-linux-audio alsa-ucm-conf-cros; do
  install -d "$K/licenses/$r"; cp -a "$S/$r"/LICENSE* "$K/licenses/$r/" 2>/dev/null || true
done
# PANELESS Pixelbook layer (pixelbook/rootfs): keyd layout, TLP/WirePlumber overrides, tablet daemon,
# amp guard, pixelbook-check. Every piece is gated on DMI product_name EVE.
cp -a "$S/pixelbook-rootfs/." /
chmod 755 /usr/local/bin/pixelbook-check /usr/local/bin/pixelbook-tablet \
          /usr/local/sbin/pixelbook-amp-guard /usr/local/sbin/pixelbook-tune /usr/local/sbin/pixelbook-charge-limit
# evepower: battery defaults (applied by pixelbook-setup on EVE only) and the measuring tool
cp -a "$S/evepower-rootfs/." /
chmod 755 /usr/local/bin/pixelbook-power-report /usr/local/sbin/pixelbook-power-defaults
ls /usr/lib/firmware/intel/avs >/dev/null 2>&1 && log "AVS DSP firmware present" || echo "  !! no /usr/lib/firmware/intel/avs (Pixelbook audio may need linux-firmware update)"

log "services"
systemctl enable pixelbook-setup.service >/dev/null
# ConditionFirmware=smbios-field(product_name...EVE): skipped on every other machine
systemctl enable pixelbook-amp-guard.service pixelbook-tune.service >/dev/null
systemctl disable keyd.service >/dev/null 2>&1 || true   # pixelbook-setup enables it on EVE only
systemctl enable tlp.service thermald.service >/dev/null 2>&1 || true
systemctl mask systemd-rfkill.service systemd-rfkill.socket >/dev/null 2>&1 || true  # TLP manages radios

log "Win2K look for GTK4/libadwaita apps, no crash popups"
T4=/usr/share/themes/PANELESS
log "Control Panel + Notepad (apps/)"
cp -a "$S/apps/rootfs/." /
chmod 755 /usr/local/bin/paneless-cpl /usr/local/bin/paneless-control-panel /usr/local/bin/paneless-trust-launchers \
          /usr/local/bin/paneless-notepad \
          /usr/local/sbin/paneless-notepad-patch
chmod 755 "/usr/share/paneless/Control Panel/"*.desktop "/usr/share/paneless/Control Panel/".*.desktop \
          "/usr/share/paneless/Administrative Tools/"*.desktop
grep -q 'apps/mousepad.css' /usr/share/themes/PANELESS/gtk-3.0/gtk.css || \
  printf '\n@import url("apps/mousepad.css");\n' >> /usr/share/themes/PANELESS/gtk-3.0/gtk.css
gtk-update-icon-cache -f -t -q /usr/share/icons/Win2K
glib-compile-schemas /usr/share/glib-2.0/schemas
/usr/local/sbin/paneless-notepad-patch || true
fc-cache -f /usr/share/fonts/truetype/paneless-console >/dev/null 2>&1 || true
rm -rf "$T4/gtk-4.0"; cp -a "$S/gtk-4.0" "$T4/gtk-4.0"   # full GTK4/libadwaita Win2K port (gtk4/)
install -d /etc/xdg/gtk-4.0
cat > /etc/xdg/gtk-4.0/settings.ini <<'INI'
[Settings]
gtk-theme-name = PANELESS
gtk-font-name = Tahoma 8
gtk-font-rendering = manual
gtk-hint-font-metrics = true
gtk-xft-antialias = 0
gtk-xft-hinting = 1
gtk-xft-hintstyle = hintfull
gtk-xft-rgba = none
gtk-enable-animations = false
gtk-overlay-scrolling = false
gtk-decoration-layout = icon:minimize,maximize,close
INI
printf '# libadwaita ignores xsettings themes; force PANELESS (also used by plain GTK3/4)\nexport GTK_THEME=PANELESS\n' > /etc/X11/Xsession.d/90paneless-gtk-theme
cat /usr/share/paneless/alttab/marco-alttab.css >> /usr/share/themes/PANELESS/gtk-3.0/gtk.css   # Win2K CoolSwitch Alt+Tab (everyday/)
apt-get "${APT[@]}" purge -y apport apport-gtk apport-core-dump-handler whoopsie >/dev/null 2>&1 || true
[ -f /etc/default/apport ] && sed -i 's/^enabled=.*/enabled=0/' /etc/default/apport

log "Windows 2000 Setup: installer launcher, Win2K welcome page, installer whitelabel (installer/)"
# Runs BEFORE branding: branding's ubuntu-desktop-bootstrap .desktop is copied with cp -n, so ours wins.
cp -a "$S/installer/rootfs/." /
chmod 755 /usr/local/bin/paneless-setup /usr/local/lib/paneless/installer/setup-welcome.py \
          /usr/local/lib/paneless/installer/setup-launcher-user
# installer3/: Setup background + Win2K caption behind/around the live installer
chmod 755 /usr/local/lib/paneless/installer/setup-backdrop-run /usr/local/lib/paneless/installer/setup-backdrop.py
chmod 644 /usr/share/themes/PANELESS/gtk-3.0/gtk-setup.css
chmod 644 /etc/systemd/system/paneless-installer-branding.service
systemctl enable paneless-installer-branding.service >/dev/null   # live-only (ConditionPath*), inert when installed
# installer2/: "Windows 2000" names inside the live installer (checksum-guarded, /run bind mounts)
chmod 755 /usr/local/lib/paneless/installer/installer-strings /usr/local/bin/subiquity.os-prober
chmod 644 /etc/systemd/system/paneless-installer-strings.service /usr/share/paneless/installer/storage-windows.svg
# qa/round7/setup: our own Setup pages on the installer's engine (PANELESS_SETUP_STOCK=1 or /etc/paneless/setup-stock: stock pages)
chmod 755 /usr/local/lib/paneless/installer/setup-wizard.py
chmod 644 /usr/local/lib/paneless/installer/setup_engine.py /usr/share/paneless/installer/wizard/*.png
chmod 755 /usr/local/lib/paneless/installer/make-theme16
chmod -R u=rwX,go=rX /usr/share/paneless/installer/wizard16 /usr/share/paneless/installer/watermark16-1x.png
# not enabled: its After=snapd.seeded + Before=display-manager would make every login screen of the
# installed system wait for snapd, condition or not. The ISO's kernel line starts it (build.sh).
gtk-update-icon-cache -f -t -q /usr/share/icons/hicolor
python3 -m py_compile /usr/local/lib/paneless/installer/setup-welcome.py /usr/local/lib/paneless/installer/setup-backdrop.py \
  /usr/local/lib/paneless/installer/setup-wizard.py /usr/local/lib/paneless/installer/setup_engine.py || true

# Branding runs LAST: its .desktop fallbacks use cp -n so every other workstream's files win.
log "Control Panel round 2: Display tabs, Power, Accessibility, Date/Time, Regional, Users, Add/Remove, Fonts, Printers (cpl2/)"
for pkg in python3-gi-cairo packagekit accountsservice cups-client system-config-printer simple-scan sane-utils \
           xfce4-screensaver xfce4-power-manager; do
  apt-get "${APT[@]}" install -y -qq --no-install-recommends "$pkg" >/dev/null 2>&1 || echo "  !! cpl2 package not installed: $pkg"
done
# Add/Remove Programs talks to PackageKit's library itself (cpl2/packages.py): packagekit-tools (pkcon) is not needed
cp -a "$S/cpl2/rootfs/." /
chmod 755 /usr/local/bin/paneless-cpl2
python3 -m compileall -q /usr/lib/paneless/cpl2

log "Branding: Windows 2000 names, folders, drive letters, winver (presentation only)"
BR="$S/branding/rootfs"
# conffiles we replace: divert so package updates never prompt or overwrite
dpkg-divert --local --rename --divert /etc/xdg/user-dirs.defaults.xdg --add /etc/xdg/user-dirs.defaults >/dev/null
for f in issue issue.net; do dpkg-divert --local --rename --divert /etc/$f.ubuntu --add /etc/$f >/dev/null; done
# .desktop overrides: no-clobber, the owning workstream's file wins
install -d /usr/local/share/applications
cp -an "$BR/usr/local/share/applications/." /usr/local/share/applications/
tar -C "$BR" --exclude=./usr/local/share/applications -cf - . | tar -C / -xf -
install -m644 /usr/share/paneless/branding/issue /etc/issue
install -m644 /usr/share/paneless/branding/issue.net /etc/issue.net
chmod 755 /usr/local/bin/winver /usr/local/bin/paneless-drive-properties /usr/local/bin/paneless-explore \
  /usr/local/lib/paneless/branding/branding-user-setup /usr/local/lib/paneless/branding/drive-letter \
  /usr/local/lib/paneless/branding/uca-merge.py
# GTK3 About-box module: rebuild against the image's glibc (gcc is in the standard layer);
# the prebuilt copy stays if gcc is missing
command -v gcc >/dev/null && gcc -shared -fPIC -O2 -fno-stack-protector \
  -o /usr/local/lib/paneless/branding/libpaneless-about.so /usr/local/lib/paneless/branding/paneless-about-module.c
# Help > About Xfce -> About Windows
dpkg-divert --local --rename --add /usr/bin/xfce4-about >/dev/null
ln -sf /usr/local/bin/winver /usr/bin/xfce4-about
update-desktop-database -q /usr/local/share/applications 2>/dev/null || true
# Local Disk (C:) presentation: Win2K's root folders as symlinks at / (C:\home shows under its real name, the owner's wish;
# "Documents and Settings" is hidden and only works when typed) plus a /.hidden
# that GLib/GTK/Thunar honour (ls, scripts, apt, the installer are unaffected; nothing moves).
ln -sfn /home "/Documents and Settings"
ln -sfn /opt "/Program Files"
ln -sfn /usr/share/paneless/drive-c/WINNT /WINNT
install -m644 /usr/share/paneless/branding/root.hidden /.hidden

log "Windows Explorer (explorer/), replaces Thunar as the file manager"
# Thunar owns files with the same names / bus names: divert them so package upgrades can't put them back
for f in org.xfce.FileManager org.xfce.Thunar.FileManager1; do
  dpkg-divert --local --rename --divert /usr/share/dbus-1/services/$f.service.thunar \
              --add /usr/share/dbus-1/services/$f.service
done
cp -a "$S/explorer/rootfs/." /
cp -a "$S/shellfolders/rootfs/." /      # Printers, Network, Fonts, Scheduled Tasks as Explorer folders (after explorer, cpl2, network, apps)
chmod 755 /usr/lib/paneless/schedtasks.py
gtk-update-icon-cache -f -t -q /usr/share/icons/hicolor
chmod 755 /usr/local/bin/paneless-explorer /usr/local/bin/paneless-explore
python3 -m compileall -q /usr/lib/paneless-explorer
# default handler for folders and the shell URI schemes
cat >> /etc/xdg/mimeapps.list <<'MIME'
[Default Applications]
inode/directory=paneless-explorer.desktop
x-scheme-handler/trash=paneless-explorer.desktop
x-scheme-handler/computer=paneless-explorer.desktop
x-scheme-handler/network=paneless-explorer.desktop
MIME
# desktop icons (theme-fixes/ skel launchers call thunar directly)
sed -i 's|^Exec=thunar computer:///$|Exec=paneless-explorer mycomputer|' "/etc/skel/Desktop/My Computer.desktop"
sed -i 's|^Exec=thunar network:///$|Exec=paneless-explorer network|'     "/etc/skel/Desktop/My Network Places.desktop"
sed -i 's|^Exec=thunar trash:///$|Exec=paneless-explorer recycle|'       "/etc/skel/Desktop/Recycle Bin.desktop"
sed -i "s|^Exec=sh -c 'thunar \"\$(xdg-user-dir DOCUMENTS)\"'\$|Exec=paneless-explorer mydocs|" "/etc/skel/Desktop/My Documents.desktop"
update-desktop-database -q /usr/share/applications /usr/local/share/applications || true

log "Search Assistant, Taskbar and Start Menu Properties, Folder Options, Open With (shell2/)"
cp -a "$S/shell2/rootfs/." /
chmod 755 /usr/local/bin/paneless-search /usr/local/bin/paneless-taskbar-props /usr/local/bin/paneless-folderoptions \
          /usr/local/bin/paneless-openwith /usr/local/bin/xfdesktop-settings /usr/lib/paneless-shell2/session-setup
apt-get "${APT[@]}" install -y -qq --no-install-recommends plocate >/dev/null || echo "  !! plocate missing"
update-desktop-database -q /usr/share/applications || true

log "combos: Win2K drop-down lists (list below the field, 13 px items, 8 items + scrollbar)"
cp -a "$S/combos/rootfs/." /
if command -v gcc >/dev/null && pkg-config --exists gtk+-3.0 2>/dev/null; then
  gcc -shared -fPIC -O2 -Wall $(pkg-config --cflags gtk+-3.0) -o /usr/local/lib/paneless/combos/libpaneless-combos.so \
      /usr/local/lib/paneless/combos/paneless-combos-module.c $(pkg-config --libs gtk+-3.0) || true   # prebuilt .so shipped
fi
# imported before filedlg appends paneless-tooltips.css, which must stay last
for v in gtk-3.0 gtk-4.0; do
  G=/usr/share/themes/PANELESS/$v/gtk.css
  grep -q 'paneless-combos.css' "$G" || printf '\n/* PANELESS combos: Win2K combo boxes / drop-down lists */\n@import url("paneless-combos.css");\n' >> "$G"
done

log "winelook: Win2K colours, metrics, fonts and crash dialog for Wine programs"
cp -a "$S/winelook/rootfs/." /
chmod 755 /usr/lib/paneless/wine/apply-look /usr/lib/paneless/wine/net-look /usr/lib/paneless/wine/run-ours

log "deskmenu: Win2K right-click menus for desktop icons and the desktop (xfdesktop GTK module)"
cp -a "$S/deskmenu/rootfs/." /
chmod 755 /usr/local/lib/paneless/deskmenu/deskmenu-helper
if command -v gcc >/dev/null && pkg-config --exists gtk+-3.0 2>/dev/null; then
  gcc -shared -fPIC -O2 -Wall $(pkg-config --cflags gtk+-3.0) -o /usr/local/lib/paneless/deskmenu/libpaneless-deskmenu.so \
      /usr/local/lib/paneless/deskmenu/paneless-deskmenu-module.c $(pkg-config --libs gtk+-3.0) -ldl || true   # prebuilt .so shipped
fi

log "keys: Windows 2000 keyboard shortcuts, menu/dialog keys, edit menus"
cp -a "$S/keys/rootfs/." /              # after deskmenu/, everyday/, startmenu/ and security/
chmod 755 /usr/local/bin/paneless-winkey /usr/local/bin/paneless-utilman /usr/local/lib/paneless/keys/keys-setup
if command -v gcc >/dev/null && pkg-config --exists gtk+-3.0 2>/dev/null; then
  gcc -shared -fPIC -O2 -Wall $(pkg-config --cflags gtk+-3.0) -o /usr/local/lib/paneless/keys/libpaneless-keys.so \
      /usr/local/lib/paneless/keys/paneless-keys-module.c $(pkg-config --libs gtk+-3.0) || true   # prebuilt .so shipped
  gcc -shared -fPIC -O2 -Wall $(pkg-config --cflags gtk+-3.0) -o /usr/local/lib/paneless/cues/libpaneless-cues.so \
      /usr/local/lib/paneless/cues/paneless-cues-module.c $(pkg-config --libs gtk+-3.0) || true
fi
glib-compile-schemas /usr/share/glib-2.0/schemas

log "office: LibreOffice as Word / Excel / PowerPoint 2000"
cp -a "$S/office/rootfs/." /             # after icons/ and every other mimeapps.list addition
cp -a "$S/office-excel/rootfs/." /       # Calc menus, toolbars, defaults, Book template
cp -a "$S/office-ppt/rootfs/." /         # Impress as PowerPoint 2000: menus, toolbars, status bar, templates, start-up dialog
sh "$S/updatesafe/rootfs/usr/lib/paneless/reapply.d/31-libreoffice-name" apply || [ $? = 10 ]   # window title before a document is there
# office-word: Writer as Word 2000. Divert the stock Writer UI files it replaces so
# libreoffice-uiconfig-writer updates keep the Word 2000 menus/toolbars/status bar.
for f in menubar/menubar.xml toolbar/standardbar.xml toolbar/textobjectbar.xml statusbar/statusbar.xml; do
  dpkg-divert --local --rename --divert /usr/lib/libreoffice/share/config/soffice.cfg/modules/swriter/$f.libreoffice \
    --add /usr/lib/libreoffice/share/config/soffice.cfg/modules/swriter/$f >/dev/null
done
cp -a "$S/office-word/rootfs/." /        # Writer menus, toolbars, status bar, defaults, Normal.ott
cp -a "$S/officedlg/rootfs/." /          # save question, wording, file types; after office/ and office-ppt/ (its sd.mo contains theirs)
[ -s /usr/local/lib/paneless/officedlg/libpaneless-officedlg.so ] || log "!! officedlg: module missing"
chmod 755 /usr/local/bin/paneless-powerpoint-startup
chmod 755 /usr/local/bin/paneless-office /usr/local/lib/paneless/office-splash
sed -i '/^application\/rtf=/d' /etc/xdg/mimeapps.list      # .rtf opens in Word, as with Office installed
cat /usr/share/paneless/office/mimeapps-office.list >> /etc/xdg/mimeapps.list
update-desktop-database -q /usr/share/applications /usr/local/share/applications || true
gtk-update-icon-cache -f -t -q /usr/share/icons/Win2K || true
fc-cache -f /usr/share/fonts/truetype/paneless-win2k >/dev/null || true

log "linuxapps: Atril, simple-scan, Engrampa, Imaging as Win2K programs; file types"
cp -a "$S/linuxapps/rootfs/." /          # after branding/ (its simple-scan and Volume Control entries are replaced)
chmod 755 /usr/local/lib/paneless/linuxapps/launch
if command -v gcc >/dev/null; then
  for m in gtk3app gtk4app; do
    gcc -shared -fPIC -O2 -Wall -o /usr/local/lib/paneless/linuxapps/libpaneless-$m.so \
        /usr/local/lib/paneless/linuxapps/paneless-$m.c -ldl || true   # prebuilt .so shipped
  done
fi
glib-compile-schemas /usr/share/glib-2.0/schemas
update-desktop-database -q /usr/share/applications /usr/local/share/applications || true
gtk-update-icon-cache -f -t -q /usr/share/icons/Win2K || true

log "filedlg: Win2K common dialogs (module + portal), tooltips, balloons"
cp -a "$S/filedlg/rootfs/." /
chmod 755 /usr/local/lib/paneless/filedlg/paneless-filedlg /usr/local/lib/paneless/filedlg/paneless-portal \
          /usr/local/lib/paneless/filedlg/paneless-balloon
if command -v gcc >/dev/null; then
  gcc -shared -fPIC -O2 -Wall -o /usr/local/lib/paneless/filedlg/libpaneless-filedlg.so \
      /usr/local/lib/paneless/filedlg/paneless-filedlg-module.c || true   # a prebuilt .so is shipped anyway
fi
# tooltips: imported last, after theme-fixes' paneless-fixes.css
for v in gtk-3.0 gtk-4.0; do
  G=/usr/share/themes/PANELESS/$v/gtk.css
  grep -q 'paneless-tooltips.css' "$G" || printf '\n/* PANELESS filedlg: Win2K tooltips, must stay last */\n@import url("paneless-tooltips.css");\n' >> "$G"
done
# balloons: paneless-balloon owns org.freedesktop.Notifications; xfce4-notifyd stays installed as fallback
dpkg-divert --local --rename --divert /etc/xdg/autostart/xfce4-notifyd.desktop.paneless-off \
  --add /etc/xdg/autostart/xfce4-notifyd.desktop
dpkg-divert --local --rename \
  --divert /usr/share/dbus-1/services/org.xfce.xfce4-notifyd.Notifications.service.paneless-off \
  --add /usr/share/dbus-1/services/org.xfce.xfce4-notifyd.Notifications.service
systemctl --global mask xfce4-notifyd.service || true    # its autostart tries `systemctl --user start` first

log "pkginstall: Win2K Setup Wizard for .deb/AppImage/flatpak/snap, Run As prompt, Add/Remove providers, Automatic Updates"
apt-get "${APT[@]}" install -y -qq --no-install-recommends gir1.2-polkit-1.0 squashfs-tools libglib2.0-bin \
  >/dev/null || echo "  !! some pkginstall packages missing"
cp -a "$S/pkginstall/rootfs/." /
chmod 755 /usr/local/bin/paneless-pkgsetup /usr/local/bin/paneless-polkit-agent /usr/local/bin/paneless-update-notifier \
          /usr/local/bin/paneless-askpass /usr/local/bin/gdebi-gtk /usr/local/bin/snap-store \
          /usr/local/bin/gnome-software /usr/local/bin/update-manager \
          /usr/lib/paneless/pkginstall/helper /usr/lib/paneless/arp.d/*
chown root:root /usr/lib/paneless/pkginstall/helper /usr/share/polkit-1/actions/org.paneless.pkginstall.policy
install -d -m755 /var/lib/paneless/appimages
update-mime-database /usr/share/mime
cat /usr/share/paneless/pkginstall/mimeapps.list >> /etc/xdg/mimeapps.list
update-desktop-database -q /usr/share/applications /usr/local/share/applications || true
# Ubuntu's software-update popups and the MATE password box are replaced (binaries stay: ours falls back to mate-polkit)
for f in update-notifier ubuntu-advantage-notification polkit-mate-authentication-agent-1; do
  dpkg-divert --local --rename --divert /etc/xdg/autostart/$f.desktop.paneless-off \
    --add /etc/xdg/autostart/$f.desktop >/dev/null
done

log "tray: taskbar menu commands, notification-area settings, <Connection> Properties"
cp -a "$S/tray/rootfs/." /      # after everyday/ (its 16 px speaker is replaced) and cpl2/
chmod 755 /usr/local/bin/paneless-taskbar

log "appsnew: Volume Control and the other Windows 2000 accessories that were still missing"
apt-get "${APT[@]}" install -y -qq --no-install-recommends speech-dispatcher speech-dispatcher-espeak-ng gir1.2-atspi-2.0 gir1.2-vte-2.91 >/dev/null || echo "  !! some appsnew packages missing"
cp -a "$S/appsnew/rootfs/." /            # after accessories2/ (same package), everyday/ (its launchers are replaced) and tray/
find "$S/appsnew/rootfs/usr/local/bin" -type f -printf '/usr/local/bin/%f\n' | xargs -r chmod 755
f=/usr/share/paneless/help/contents.txt    # Windows Help > Contents: under Sound Recorder
grep -q 'sndvol32.htm' $f || sed -i 's/^\( *\)Sound Recorder|sndrec32.htm$/\1CD Player|cdplayer.htm\n\1HyperTerminal|hypertrm.htm\n&\n\1Volume Control|sndvol32.htm/' $f
grep -q 'narrator.htm' $f || sed -i 's/^\( *\)Magnifier, Narrator, and On-Screen Keyboard|accesstools.htm$/&\n\1Using Narrator|narrator.htm/' $f
grep -q 'osk.htm' $f || sed -i 's/^\( *\)Magnifier, Narrator, and On-Screen Keyboard|accesstools.htm$/&\n\1Using On-Screen Keyboard|osk.htm/' $f
chmod 755 /usr/local/bin/osk
python3 -m compileall -q /usr/lib/paneless-accessories/w2k
fc-cache -f >/dev/null 2>&1 || true
gtk-update-icon-cache -qf /usr/share/icons/Win2K || true

log "winupdate: Windows Update web site over PackageKit, snaps, Flatpaks and firmware; Automatic Updates in Control Panel"
for p in python3-apt packagekit fwupd unattended-upgrades; do       # all in the stock layers; only a missing one is added
  dpkg-query -W -f='${Status}' "$p" 2>/dev/null | grep -q 'ok installed' \
    || apt-get "${APT[@]}" install -y -qq --no-install-recommends "$p" >/dev/null || echo "  !! winupdate package missing: $p"
done
cp -a "$S/winupdate/rootfs/." /          # after everyday/ (replaces its paneless-windowsupdate), cpl2/ and pkginstall/
chmod 755 /usr/local/bin/paneless-windowsupdate /usr/lib/paneless/winupdate/{app.py,aptinfo,sources,helper}
chown -R root:root /usr/lib/paneless/winupdate /usr/share/polkit-1/actions/org.paneless.winupdate.policy
python3 -m compileall -q /usr/lib/paneless/winupdate /usr/lib/paneless/cpl2
fc-cache -f >/dev/null 2>&1 || true
gtk-update-icon-cache -qf /usr/share/icons/Win2K || true

log "GTK3 theme: drop CSS the GTK parser rejects (silences ~24 warnings per app in ~/.xsession-errors)"
python3 "$S/theme-fixes/gtk3-css-clean.py" /usr/share/themes/PANELESS/gtk-3.0   # after every theme CSS edit

log "HiDPI: pixel-exact @2 copies of every GTK theme bitmap (crisp check boxes, tabs, handles at 2x)"
python3 /usr/local/lib/paneless/gtk-theme-add-2x.py /usr/share/themes/PANELESS   # after all theme edits above

log "appsnew: HyperTerminal may use USB serial adapters (person logged on at this computer only)"
printf '%s\n' '# HyperTerminal: USB serial adapters belong to whoever is logged on at the screen; built-in ports stay with the group dialout' \
  'SUBSYSTEM=="tty", KERNEL=="ttyUSB[0-9]*|ttyACM[0-9]*", SUBSYSTEMS=="usb", TAG+="uaccess"' > /usr/lib/udev/rules.d/72-paneless-serial.rules

log "shell3: Run/cmd program table, cmd help, Mouse/Keyboard/System dialogs, Help books"
cp -a "$S/shell3/rootfs/." /             # after startmenu/, shell2/, cpl2/, everyday/, admintools/, cmd/ and winupdate/
cp -a "$S/cplreal/rootfs/." /             # after shell3/ (both ship cpl2/dlg/sysdm/strings.txt; this one has the lines of both)
chmod 755 /usr/local/libexec/paneless-env-helper
cp -a "$S/appsreal/rootfs/." /            # Notepad, WordPad, Paint, Magnifier: their real dialogs (after apps/, apps2/, accessories2/, cpl2/)
# Media Player: .mpg (repacked by ffmpeg) and .mid (fluidsynth with a small sound font). The synthesizer never runs by itself.
apt-get "${APT[@]}" install -y -qq --no-install-recommends ffmpeg fluidsynth timgm6mb-soundfont >/dev/null || echo "  !! ffmpeg or fluidsynth missing (.mpg and .mid do not play)"
systemctl --global mask fluidsynth.service >/dev/null 2>&1 || true
cp -a "$S/toolsreal/rootfs/." /           # Performance, Local Users and Groups, Disk Management: real changes (after admintools/)
chmod 755 /usr/local/bin/perfmon /usr/local/libexec/paneless-lusrmgr-helper
chown root:root /usr/local/bin/perfmon /usr/local/libexec/paneless-lusrmgr-helper /usr/share/polkit-1/actions/org.paneless.lusrmgr.policy
chmod 755 /usr/local/lib/paneless/startmenu-connections /usr/local/lib/paneless/admintools/console.py
cp -a "$S/sweep/rootfs/." /               # Map Network Drive, Add Network Place, Format, Favorites, Synchronize (after cpl2/, explorer/ and toolsreal/: Format uses its diskops.py)
# Sharing and Security of a folder, Customize This Folder, connection sharing (after cpl2/, explorer/, toolsreal/, shellfolders/).
# Samba: both services off until a folder is shared; our smb.conf goes in after the package, so its own never runs on a machine.
apt-get "${APT[@]}" install -y -qq --no-install-recommends samba smbclient >/dev/null || echo "  !! samba missing (no folder sharing)"
systemctl disable smbd.service nmbd.service samba-ad-dc.service >/dev/null 2>&1 || true
cp -a "$S/shellnet/rootfs/." /
cp -a "$S/offline/rootfs/." /             # Briefcase, Offline Files, Synchronization Manager: nothing runs until something is made available offline
chmod 755 /usr/local/libexec/paneless-*-helper              # all of them: `patch` drops the mark on new files
chown root:root /usr/local/libexec/paneless-share-helper /usr/share/polkit-1/actions/org.paneless.sharing.policy /etc/samba/smb.conf

log "popups: windows and notices that open by themselves (low battery, unplugged drives, End Program, passwords, keyboard)"
cp -a "$S/popups/rootfs/." /             # after branding/ (two of its catalogs are extended), everyday/ and filedlg/
chmod 755 /usr/local/bin/zenity /usr/local/lib/paneless/popups/zenity-w2k /usr/local/lib/paneless/popups/gcr-prompter /usr/local/lib/paneless/popups/crash-note
if command -v gcc >/dev/null; then
  gcc -shared -fPIC -O2 -Wall -o /usr/local/lib/paneless/popups/libpaneless-prompt.so \
      /usr/local/lib/paneless/popups/paneless-prompt-module.c || true   # a prebuilt .so is shipped anyway
fi
glib-compile-schemas /usr/share/glib-2.0/schemas   # On-Screen Keyboard defaults

log "animations: menu, tooltip and list effects, busy pointers, Windows 2000's own clips and flag"
cp -a "$S/animations/rootfs/." /         # after explorer/, winupdate/, network/, shell2/, cpl2/ (their programs use w2kthrobber.py, w2kclip.py) and fonts/ (its 2x cursors: two are replaced)
if command -v gcc >/dev/null && pkg-config --exists gtk+-3.0 x11 2>/dev/null; then
  gcc -shared -fPIC -O2 -Wall $(pkg-config --cflags gtk+-3.0 x11) -o /usr/local/lib/paneless/effects/libpaneless-effects.so \
      /usr/local/lib/paneless/effects/paneless-effects-module.c $(pkg-config --libs gtk+-3.0 x11) -lpthread || true   # prebuilt .so shipped
fi
# the busy pointer (arrow with hourglass) while a program starts: GTK ends it with the program's first window
for a in calc charmap freecell help hypertrm imaging mplayer2 mspaint sndrec32 sol taskmgr welcome windowsupdate winmine wordpad; do
  f=/usr/share/applications/paneless-$a.desktop; [ -f "$f" ] || continue
  sed -i '/^StartupNotify=/d; /^\[Desktop Entry\]/a StartupNotify=true' "$f"
done

log "dragicons: icons and files are dragged as in Windows 2000 (xfdesktop +paneless1, see-through picture, drag pointers, shortcut arrow)"
if ! apt-get "${APT[@]}" install -y -qq --allow-downgrades "$S"/dragicons/debs/*.deb >/dev/null; then
  echo "  !! patched xfdesktop not installed; desktop icons snap to the grid"
fi
cp -a "$S/dragicons/rootfs/." /          # after fonts/ (its xcursor-add-2x.py; ours carry all sizes) and animations/
if command -v gcc >/dev/null && pkg-config --exists gtk+-3.0 x11 xdamage; then
  gcc -shared -fPIC -O2 -Wall $(pkg-config --cflags gtk+-3.0 x11 xdamage) -o /usr/local/lib/paneless/dragicons/libpaneless-drag.so \
      /usr/local/lib/paneless/dragicons/paneless-drag-module.c $(pkg-config --libs gtk+-3.0 x11 xdamage) || true   # prebuilt .so shipped
fi

log "panelmenus: Windows 2000's own menus on the Start button and the Quick Launch buttons; Start Menu folders"
cp -a "$S/panelmenus/rootfs/." /         # after startmenu/, explorer/, deskmenu/ and animations/ (its Xsession.d file is the last module)
PM=/usr/local/lib/paneless/panelmenus; chmod 755 $PM/allusers
if command -v gcc >/dev/null && pkg-config --exists gtk+-3.0; then
  gcc -shared -fPIC -O2 -Wall $(pkg-config --cflags gtk+-3.0 gio-unix-2.0) -o $PM/libpaneless-panelmenus.so \
      $PM/paneless-panelmenus-module.c $(pkg-config --libs gtk+-3.0) -ldl || true   # prebuilt .so shipped
fi

log "taskbar3: toolbars, moving and sizing the taskbar, several buttons with Ctrl, files dragged over the taskbar"
cp -a "$S/taskbar3/rootfs/." /           # its Xsession.d file sorts before panelmenus' on purpose; both .so files come prebuilt (INTEGRATION.md)

log "Windows programs (wine/): Wine from the Ubuntu archive; .exe/.msi/.bat open by double-click"
# amd64 Wine 10 runs 32-bit programs through WoW64 (libwine ships the i386-windows DLLs), so no i386
# multiarch is needed. Wine Mono/Gecko (.NET and web pages inside programs) are not in the archive: the .msi files
# from winehq.org (sums in wine/ADDONS.sha256) are in wine/rootfs/usr/share/wine. unpack-addons turns them into
# Wine's shared install (/usr/share/wine/mono/wine-mono-<ver>, gecko/wine-gecko-<ver>-x86[_64]), so each user's
# ~/.wine needs no copy (1.2 GB instead of 1.9 GB, quicker first start); an .msi it could not unpack stays and is
# installed into each prefix silently instead. paneless-wine disables mscoree or mshtml only when that add-on is
# absent, so no download prompt ever appears. The listed libraries are libwine's
# Recommends that matter for real programs (TLS, OpenGL/Vulkan, sound, printing, joysticks); most are
# already in the desktop layers. Only the missing ones are named, so installed ones are not upgraded
# (an upgraded Mesa alone would pull in a new libllvm).
WINE_RECS="libgnutls30t64 libgl1 libegl1 libgl1-mesa-dri libvulkan1 libsdl2-2.0-0 libcups2t64 libasound2-plugins
  libxcomposite1 libxcursor1 libxi6 libxinerama1 libxrandr2 libxrender1 libxxf86vm1 libdbus-1-3
  libgssapi-krb5-2 libkrb5-3 libodbc2 gstreamer1.0-plugins-good fonts-liberation"
WINE_MISSING=$(for p in $WINE_RECS; do
  dpkg-query -W -f='${Status}\n' "$p" 2>/dev/null | grep -q 'ok installed' || echo "$p"; done)
# shellcheck disable=SC2086
apt-get "${APT[@]}" install -y -qq --no-install-recommends wine wine64 $WINE_MISSING >/dev/null \
  || echo "  !! wine missing"
cp -a "$S/wine/rootfs/." /
chmod 755 /usr/lib/paneless/wine/paneless-wine /usr/lib/paneless/wine/wine-shortcuts.py /usr/lib/paneless/arp.d/wine \
  /usr/lib/paneless/wine/wine-wait /usr/lib/paneless/wine/peinfo.py /usr/lib/paneless/wine/exe-icon \
  /usr/lib/paneless/wine/unpack-addons /usr/lib/paneless/wine/wine-watch.py /usr/lib/paneless/wine/wine-shellmenu.py \
  /usr/lib/paneless/wine/real-tahoma-bold.sh /usr/lib/paneless/wine/dosrun.py /usr/lib/paneless/wine/drag-out \
  /usr/lib/paneless/wine/host-open /usr/lib/paneless/wine/wine-drives.py /usr/lib/paneless/wine/wine-midi.py \
  /usr/lib/paneless/wine/wine-startup.py /usr/lib/paneless/wine/wine-types.py
/usr/lib/paneless/wine/real-tahoma-bold.sh || echo "  !! wine: bold Tahoma not replaced"
/usr/lib/paneless/wine/unpack-addons || echo "  !! wine add-ons left as .msi (each prefix installs them itself)"
/usr/lib/paneless/wine/net-look || echo "  !! net-look: .NET programs keep Mono's beige"
update-mime-database /usr/share/mime
cat >> /etc/xdg/mimeapps.list <<'MIME'
[Default Applications]
application/x-msdownload=paneless-wine.desktop
application/x-ms-dos-executable=paneless-wine.desktop
application/vnd.microsoft.portable-executable=paneless-wine.desktop
application/x-dosexec=paneless-wine.desktop
application/x-ms-ne-executable=paneless-wine.desktop
application/x-msi=paneless-wine.desktop
application/x-bat=paneless-wine.desktop
application/x-ms-shortcut=paneless-wine.desktop
application/x-ms-pif=paneless-wine.desktop
MIME
update-desktop-database -q /usr/share/applications || true

gtk-update-icon-cache -f -t -q /usr/share/icons/hicolor || true
update-desktop-database -q /usr/share/applications || true

log "futureapps: programs installed later (Qt, GTK3/4, Electron, Flatpak) follow the Win2K look by themselves"
# after every theme, icon, font and Wine step above. ~10 MB download, ~31 MB installed
apt-get "${APT[@]}" install -y -qq --no-install-recommends qt5ct qt6ct qt5-xdgdesktopportal-platformtheme \
  qt6-xdgdesktopportal-platformtheme >/dev/null || echo "  !! futureapps: Qt platform theme packages missing"
cp -a "$S/futureapps/rootfs/." /
FA=/usr/local/lib/paneless/futureapps
chmod 755 $FA/flatpak-share $FA/prune-icons $FA/stock-list
if command -v gcc >/dev/null; then
  gcc -shared -fPIC -O2 -Wall -o $FA/libpaneless-apps3.so $FA/paneless-apps3.c -ldl || true   # prebuilt .so shipped
  gcc -shared -fPIC -O2 -Wall -o $FA/gio/libpanelessapps4.so $FA/paneless-apps4.c -ldl || true
fi
glib-compile-schemas /usr/share/glib-2.0/schemas
$FA/prune-icons || echo "  !! futureapps: prune-icons failed"   # Chrome, VLC, Spotify... keep their own icons
for t in Win2K Idk2k; do gtk-update-icon-cache -f -t -q /usr/share/icons/$t || true; done

log "Windows 2000 Setup: the theme in 16 colours, for Setup only (qa/round8/setup; after every step that edits PANELESS)"
/usr/local/lib/paneless/installer/make-theme16 || echo "  !! setup: no 16-colour theme, Setup keeps the desktop's look"

log "perf: PNG colour profiles, cached bytecode, quick Python start (keep last: works on every file of ours)"
cp -a "$S/perf/rootfs/." /
chmod 755 /usr/lib/paneless/pyrun /usr/local/lib/paneless/perf/finalize.py
python3 -B /usr/local/lib/paneless/perf/finalize.py
# after finalize.py: it replaces theme files, and Flatpak gets hard links to them
$FA/flatpak-share || echo "  !! futureapps: flatpak-share failed"   # theme + font rules that Flatpak programs may read

log "winelook: Windows 2000 builds of Wine's files"
# Built from Ubuntu's wine source + winelook/patches; diverts only the changed files and depends on the exact
# libwine version (see winelook/INTEGRATION.md "Wine updates"). Skipped, with a warning, if the archive has moved on.
WL=$(ls "$S"/winelook/debs/wine-paneless-look_*_amd64.deb 2>/dev/null | tail -1)
WLV=$(dpkg-query -W -f='${Version}' libwine 2>/dev/null)
if [ -n "$WL" ] && dpkg-deb -f "$WL" Depends | grep -qF "libwine (= $WLV)"; then
  dpkg -i "$WL" >/dev/null || echo "  !! wine-paneless-look failed"
else
  echo "  !! wine-paneless-look not installed (no package, or built for another libwine than '$WLV')"
fi

log "slim: Ubuntu's snaps that nothing here uses (1.7 GB; build.sh takes their files out of the stock layer)"
python3 -I "$S/slim/drop-snaps.py" / bare firefox firmware-updater gnome-46-2404 gtk-common-themes mesa-2404 snap-store snapd-desktop-integration thunderbird \
  || echo "  !! slim: the unused snaps are still in"
log "slim: firmware for servers, network switches and ARM chips (list: /etc/dpkg/dpkg.cfg.d/50-paneless-firmware)"
n=0
while IFS= read -r p; do
  case "$p" in /usr/lib/firmware/?*|/usr/share/fonts/?*) ;; *) echo "  !! slim: not a firmware or font path: $p"; continue ;; esac
  for f in ${p%/\*}; do                      # a folder, or the files a pattern stands for
    if [ -e "$f" ]; then rm -rf -- "$f"; n=$((n+1)); fi
  done
done < <(sed -n 's/^path-exclude=//p' /etc/dpkg/dpkg.cfg.d/50-paneless-firmware /etc/dpkg/dpkg.cfg.d/51-paneless-fonts)
# our versions of menu entries whose program is not in the image any more, and two scripts of the icon theme's makers
for d in abiword bleachbit bleachbit-root org.bleachbit.BleachBit firmware-updater_firmware-updater gigolo gucharmap hardinfo hardinfo2 mate-calc menulibre \
         org.bluesabre.Mugshot org.bluesabre.SgtLauncher org.gnome.Mines org.gnome.Sudoku org.gnome.Yelp org.gnome.baobab org.gnome.font-viewer \
         org.xfce.Catfish xfce4-dict xfce4-taskmanager; do
  [ -e "/usr/share/applications/$d.desktop" ] || rm -f "/usr/local/share/applications/$d.desktop"
done
update-desktop-database -q /usr/local/share/applications
rm -f /usr/share/icons/Idk2k/fix_ln.awk /usr/share/icons/Idk2k/table_grassmunk
[ "$n" -ge 19 ] || echo "  !! slim: only $n folders and files found, a package changed its layout"

log "cleanup"
apt-mark manual libinih1 >/dev/null || echo "  !! libinih1 missing"      # xfsprogs in the live layer (installer) needs it; it came with GIMP. build.sh prints "!! live:" when more is missing
apt-get "${APT[@]}" autoremove -y -qq >/dev/null
# the Start menu treats every launcher that is not in this list as installed by the owner
/usr/local/lib/paneless/futureapps/stock-list > /tmp/stock-apps.list && [ "$(grep -c desktop /tmp/stock-apps.list)" -gt 20 ] \
  && install -m644 /tmp/stock-apps.list /usr/share/paneless/futureapps/stock-apps.list
rm -f /tmp/stock-apps.list
# the shared Start Menu folder (Start button > Open All Users), written from the Start menu itself: after the last
# program was installed or removed and after stock-apps.list; the path unit keeps it up to date later
/usr/local/lib/paneless/panelmenus/allusers || echo "  !! panelmenus: no All Users Start Menu folder"
systemctl enable paneless-allusers.path >/dev/null 2>&1 || echo "  !! panelmenus: path unit not enabled"
# after the last install/removal: Add/Remove Programs lists only what the user adds later
mkdir -p /usr/share/paneless/pkginstall; dpkg-query -W -f '${Package}\n' | sort -u > /usr/share/paneless/pkginstall/base-packages.txt
apt-get clean

log "functions that waited for the owner's decision (qa/round22/, user 2026-12-27: \"All of them\"): their Ubuntu packages"
# one line a part; everything these packages start by themselves is switched off below, the Windows 2000 windows switch it on
cp -a "$S/domain/rootfs/." /             # after security, shellnet and toolsreal: new files only
chmod 700 /usr/lib/cups/backend/paneless-domain   # CUPS runs it as root only this way, and only then can it use the user's ticket
PKG22=(
  libpam-pwquality                                    # logon: Password Policy (acctpolicy.py)
  # input: Chinese, Japanese and Korean typing; nothing starts until a user adds such an input locale. array30-large, not array30
  fcitx5 fcitx5-frontend-gtk3 fcitx5-frontend-gtk4 fcitx5-frontend-qt5 fcitx5-frontend-qt6 fcitx5-mozc fcitx5-pinyin fcitx5-chewing fcitx5-hangul fcitx5-table
  nut-server                                          # power: drivers for a UPS; its own services are masked (rootfs/etc/systemd/system/nut*)
  efax                                                # telephony: sends and receives faxes; started only by paneless-faxd
  fscrypt libpam-fscrypt quota                        # files: Encrypting File System, disk quotas; both off (recipe 35-efs-quota)
  systemd-coredump gdb                                # consoles: Dr. Watson's memory dump, registers and stack; popups/crash-note starts them
  winbind libnss-winbind libpam-winbind               # domain: joining a Windows domain; all three off until then (recipe 33-domain)
  # vpn: Incoming Connections; all four by name, or apt takes go-l2tp. Never network-manager-l2tp: a user could become root through it (qa/round22/vpn)
  xl2tpd strongswan-starter strongswan-swanctl libstrongswan-standard-plugins
  mdbtools python3-numpy                              # round 24, shell: .mdb files (paneless-foreign), .xcf pictures (foreign/xcf.py)
  unixodbc odbcinst tdsodbc odbc-mdbtools libsqliteodbc # round 24, consoles: Data Sources (ODBC) with drivers for SQL Server, Access and SQLite; no service
  dosbox-x                                            # round 26, dosbox: the MS-DOS machine behind wine/dosrun.py; dosview.so there is made for this version
  wsdd                                                # round 26, print: this computer in the network folder of newer Windows; no service of its own, paneless-wsdd.service only runs while folders are shared
  fcitx5-table-cangjie3 fcitx5-table-quick3 fcitx5-table-zhengma fcitx5-table-array30-large fcitx5-module-fullwidth fcitx5-module-chttrans
)
for p in "${PKG22[@]}"; do apt-get "${APT[@]}" install -y -qq --no-install-recommends "$p" >/dev/null || echo "  !! round22: package $p missing"; done
python3 -I /usr/local/lib/paneless/security/acctpolicy.py repair || [ $? = 10 ]     # libpam-pwquality switches its own rules on when it is installed
rm -f /etc/avahi/services/nut.service               # would announce a UPS server that never runs
sh "$S/updatesafe/rootfs/usr/lib/paneless/reapply.d/35-efs-quota" apply || [ $? = 10 ]
sh /usr/lib/paneless/reapply.d/33-domain apply || [ $? = 10 ]
sh "$S/updatesafe/rootfs/usr/lib/paneless/reapply.d/37-vpn-services" apply || [ $? = 10 ]
sh "$S/updatesafe/rootfs/usr/lib/paneless/reapply.d/38-odbc" apply || [ $? = 10 ]                 # the drivers under the names Windows programs ask for
# round 26, print: the hours of printers, TCP/IP filtering and the Advanced page of network cards. The units do nothing until somebody sets something
chown root:root /usr/local/libexec/paneless-{print,tcpfilter,adapter}-helper /usr/local/libexec/paneless-{printhours,wsdd} /usr/share/polkit-1/actions/org.paneless.{print,tcpfilter,adapter}.policy /usr/lib/NetworkManager/dispatcher.d/90-paneless-wsdd
chmod 755 /usr/local/libexec/paneless-{print,tcpfilter,adapter}-helper /usr/local/libexec/paneless-{printhours,wsdd} /usr/lib/NetworkManager/dispatcher.d/90-paneless-wsdd
# round 26, consoles: the closed part of the System State for Backup
chown root:root /usr/libexec/paneless-backup-helper /usr/share/polkit-1/actions/org.paneless.backup.policy; chmod 755 /usr/libexec/paneless-backup-helper
systemctl enable paneless-tcpfilter.service paneless-printhours.service paneless-printhours.path >/dev/null 2>&1 || echo "  !! round26: print: units not enabled"
for u in winbind xl2tpd strongswan-starter paneless-ras paneless-messenger paneless-audit paneless-wsdd; do ! systemctl is-enabled -q $u.service 2>/dev/null || echo "  !! round22: $u would start by itself"; done
if grep -rnE '^[^#]*(winbind|pwquality|faillock|pwhistory|pam_fscrypt)' /etc/pam.d; then echo "  !! round22: rules for passwords or a domain are on in a fresh system"; fi

log "syserr: Windows 2000's words for the system's own errors (\"Access is denied.\"), viewer title, console greeting"
cp -a "$S/syserr/rootfs/." /             # late: nothing in the build itself reads these texts
for r in 32-atril-name 33-console-greeting; do sh "$S/updatesafe/rootfs/usr/lib/paneless/reapply.d/$r" apply || [ $? = 10 ]; done

log "update: release number of this image (raise update/RELEASE before each image that goes to a machine)"
N=$(cat "$S/update/RELEASE"); install -d /usr/share/paneless
printf "RELEASE=%s\nNAME=%s\nBUILT=%s\n" "$N" "$(python3 -I /usr/lib/python3/dist-packages/paneless_release.py name "$N")" "$(date +%F)" > /usr/share/paneless/release

log "updatesafe: keep our changes across Ubuntu updates (must stay after the last apt run and the last file edit)"
cp -a "$S/updatesafe/rootfs/." /
chmod 755 /usr/local/sbin/paneless-reapply /usr/local/sbin/paneless-oe-update /usr/lib/paneless/reapply.d/*
rm -f /etc/apt/apt.conf.d/99paneless-notepad          # now the recipe /usr/lib/paneless/reapply.d/10-notepad
systemctl enable paneless-reapply.timer paneless-oe-update.timer >/dev/null 2>&1
# writes the manifest, diverts what we replaced, and turns the "apt-mark hold"s above into pins that let security fixes in
/usr/local/sbin/paneless-reapply --build --stage "$S" || echo "  !! updatesafe: no manifest, package updates can undo our changes"

rm -rf /var/lib/apt/lists/* /var/cache/apt/*.bin /var/log/apt/* /var/log/dpkg.log
echo "  -- chroot setup finished"
