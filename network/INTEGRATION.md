# network/ — Win2K network & Bluetooth UI: integration

Windows 2000-style network connection tray icons, the Status dialog, the Wi-Fi chooser, the
"Network and Dial-up Connections" folder, and Bluetooth (tray, property sheet, Add Device
wizard). It is GTK3 Python with libnm (gir1.2-nm-1.0) and BlueZ over D-Bus (Gio, no dbus-python).
NetworkManager, bluetooth.service, nm-applet and blueman all keep running. Only their tray
icons and bubbles are hidden.

## 0. Since release 16: wireless networks from the originals of Service Pack 4 (2026-12-25)
| What | Where | Original |
|---|---|---|
| "Connect to Wireless Network" (list, key, confirm) | `panelessnet/wireless.py` | wzcdlg.dll dialog 2001, pictures of bitmap 103; behaviour read from the file |
| "Connect NAME" (user name, password, domain), Authentication page, Protected EAP and certificate windows | `shellfolders/rootfs/usr/lib/paneless/cpl2/eap.py` | wzcdlg 117 and 16007, rastls 1000, 1002, 9000 |
| Balloon when a key or password no longer works | `panelessnet/wlanagent.py` (runs in paneless-nettray) | wzcdlg strings |

- `wlanagent.py` is NetworkManager's secret agent in place of nm-applet's own box. NetworkManager does **not** ask agents again for a network that worked before; it only fails with
  "no secrets": the agent therefore also watches the device's `StateChanged`, and remembers the connection at state 50, because it is gone at state 120.
- An authority chosen with Browse counts for that one connection (`~/.config/paneless/netauth/UUID.cer`), never for the computer. With "Any trusted root" a server name must be typed: without it
  anyone with a certificate of a public authority could pose as the network.
- `bt_backend.py` asks the bus with `DO_NOT_AUTO_START`: without a radio the wait for org.bluez (25 s) held up the whole tray.
- Ours in addition: Refresh (F5) and Add... (hidden network) in the list's right-click menu; the original had neither.
- Test: `qa/round16/tests/eapnet.sh` (company network with its own logon server) and `psk.sh KEY` (ordinary network) in a throw-away machine, on simulated cards in a network of their own.
- `nm-connection-editor` stays installed only for kinds of VPN that are not ours. What sections 4 and 5 say about it and about nm-applet is history.

## 1. Files (`rootfs/` mirrors `/`)

| Path | What |
|---|---|
| usr/local/bin/paneless-nettray | Tray app. One Win2K "two monitors" icon per adapter: lights blink on tx/rx, red X when unplugged or disconnected. Tooltip: name / Speed / Status. Double-click opens Status (or the chooser if Wi-Fi is disconnected). Right-click menu: **Status**, Disable/Enable, View Available Wireless Networks, Open Network Connections. A Bluetooth icon appears only when an adapter exists. It is also the default BlueZ pairing agent (Win2K-style message boxes). |
| usr/local/bin/paneless-ncpa | **Network and Dial-up Connections** folder (Explorer-style, Web-view pane) |
| usr/local/bin/paneless-netstatus [iface] | "Local Area Connection Status" / "Wireless Network Connection Status" (General + Support tabs, Details...) |
| usr/local/bin/paneless-wireless [iface] | "Connect to Wireless Network" (dialog 2001 of wzcdlg.dll) |
| usr/local/bin/paneless-bluetooth [--add] | "Bluetooth Devices" property sheet; `--add` = Add Bluetooth Device Wizard |
| usr/local/bin/paneless-connect-wizard | "Connect to the Internet" target (used by everyday/ `paneless-welcome`): Wi-Fi chooser if a Wi-Fi device exists, else `nm-connection-editor --create` |
| usr/local/bin/paneless-network-setup | Per-user setup (§4) |
| usr/lib/paneless/network/panelessnet/*.py | The code (one Gtk.Application per tool, so a second launch raises the open window) |
| usr/share/applications/paneless-ncpa.desktop | **Desktop ID `paneless-ncpa.desktop`**, Name "Network and Dial-up Connections" |
| usr/share/applications/paneless-bluetooth.desktop | Desktop ID `paneless-bluetooth.desktop`, "Bluetooth Devices" (+ action "Add a Device...") |
| usr/share/applications/paneless-wireless.desktop | NoDisplay helper entry |
| etc/xdg/autostart/paneless-nettray.desktop | Autostart, `OnlyShowIn=XFCE;` |
| usr/share/icons/hicolor/{16,22,24,32,48}x…{,@2}/{status,apps}/paneless-*.png | Original Win2K SP4 netshell.dll icons (tray 190-195, connection objects 121-128, Make New Connection 10010, folder 0), plus a Bluetooth icon in the Win2K palette. @2 copies are nearest-neighbour doubles (crisp at 2x). |
| usr/share/paneless/network/*.png (+@2) | Wizard watermark and header emblem, Web-view header art |

Command line: the iface argument is optional (default: first Wi-Fi, then first wired).
Environment variables for testing: `PANELESS_NET_MOCK=1` (fake NM/BlueZ), `PANELESS_NET_READONLY=1`
(every write action is refused with a message box).

## 2. Packages (Ubuntu 26.04 archive)
```
network-manager network-manager-gnome   # nm-applet (secret agent) + nm-connection-editor (Properties/Advanced)
libnm0 gir1.2-nm-1.0 python3-gi gir1.2-gtk-3.0
bluez blueman rfkill                    # blueman-manager = "Advanced..." fallback
pipewire-audio wireplumber libspa-0.2-bluetooth   # BT headsets show up in PipeWire automatically
xdg-user-dirs                           # Create Shortcut -> Desktop
mate-polkit                             # polkit agent (everyday/ already installs it)
```
Most of these are already in the Xubuntu seed. The new ones are `gir1.2-nm-1.0` and
`libspa-0.2-bluetooth`, and `blueman` only if it isn't already there.

## 3. build.sh / chroot-setup.sh
build.sh (next to the everyday/ line):
```sh
rsync -a --exclude screenshots --exclude tools --exclude refs --exclude sources "$HERE/network/" "$STAGE/network/"
```
chroot-setup.sh:
```sh
apt-get install -y --no-install-recommends network-manager network-manager-gnome gir1.2-nm-1.0 \
  python3-gi gir1.2-gtk-3.0 bluez blueman rfkill libspa-0.2-bluetooth >/dev/null || echo "  !! some network packages missing"
cp -a "$S/network/rootfs/." /
chmod 755 /usr/local/bin/paneless-nettray /usr/local/bin/paneless-ncpa /usr/local/bin/paneless-netstatus \
          /usr/local/bin/paneless-wireless /usr/local/bin/paneless-bluetooth /usr/local/bin/paneless-connect-wizard \
          /usr/local/bin/paneless-network-setup
gtk-update-icon-cache -f -t -q /usr/share/icons/hicolor
update-desktop-database -q /usr/share/applications || true
```

## 4. paneless-session-setup (per user)
Add one line, next to `paneless-everyday-setup`:
```sh
/usr/local/bin/paneless-network-setup
```
It does three things:
- **Hides the nm-applet and blueman tray icons.** For every xfce4-panel `systray` plugin it
  sets both `hidden-items` (StatusNotifier) and `hidden-legacy-items` (XEmbed) to
  `nm-applet, blueman, blueman-applet, network, bluetooth`.
- **Silences nm-applet bubbles.** It sets `org.gnome.nm-applet` `disable-connected-notifications`,
  `disable-disconnected-notifications`, `disable-vpn-notifications` and
  `suppress-wireless-networks-available` to true.
- **Turns off blueman's pairing agent and connect bubbles.** It sets `org.blueman.general
  plugin-list` to `['!AuthAgent', '!ConnectionNotifier']`, so paneless-nettray's Win2K boxes
  answer pairing requests. This key could not be tested on the build host, which doesn't have
  the blueman schema. If it does nothing, the result is that both agents are registered and
  blueman's agent wins only while blueman-manager is in front.

Why the icons are hidden instead of the applets being disabled:
- **nm-applet** is NetworkManager's secret agent. It handles key re-prompts, 802.1X/Enterprise
  and VPN.
- **blueman-manager** needs blueman-applet running.

So both keep running. Their stock autostart files (`/etc/xdg/autostart/nm-applet.desktop` and
`blueman.desktop`) stay untouched.

**Alternative (harder cut, not recommended):** install overrides with `Hidden=true` in
`/etc/xdg/autostart/nm-applet.desktop` and `blueman.desktop`. Editing the stock files would be
overwritten by package upgrades, so use `dpkg-divert` or a copy with `NotShowIn=XFCE;`. This
costs the following:
- Wi-Fi re-prompts and Enterprise logins have no agent. paneless-wireless still asks for the key
  up front.
- blueman-manager starts its own applet when it opens. `paneless-bluetooth` "Advanced..." already
  starts it if needed.

## 5. Coordination with startmenu/, apps/ and explorer/ (edits for their owners)
- **apps/** `rootfs/usr/share/paneless/Control Panel/ncpa.desktop`: change it to
  `Exec=paneless-ncpa`. Keep `Icon=preferences-system-network` (the Win2K theme icon). Explorer's
  "Network and Dial-up Connections" links call `launch_cpl('ncpa')`, so they follow
  automatically.
- **apps/** (optional) add `Control Panel/bluetooth.desktop`: `Name=Bluetooth Devices`,
  `Exec=paneless-bluetooth`, `Icon=paneless-bluetooth`.
- **startmenu/** `paneless-startmenu`, `W2K_APPS["network"]`: change it to
  `(["paneless-ncpa.desktop", "nm-connection-editor.desktop"], ["paneless-ncpa", "nm-connection-editor"])`.
  This is Settings > Network and Dial-up Connections.
- **startmenu/**, `WIN_COMMANDS`: set `"ncpa.cpl": ["paneless-ncpa", "nm-connection-editor"]` so
  that Run "ncpa.cpl" works.
- **everyday/** `paneless-welcome`, "Connect to the Internet": `paneless-connect-wizard` now exists.
- Fallbacks stay reachable:
  - Every Properties / "Advanced..." button opens `nm-connection-editor` (`--edit=<uuid>` or
    `--create`).
  - WPA/WPA2/WPA3-Enterprise networks are created with a PEAP/MSCHAPv2 skeleton, then opened in
    nm-connection-editor for the identity and certificates.
  - "Advanced..." in Bluetooth Devices opens `blueman-manager`.

## 6. Behaviour notes
- **Names.** Wi-Fi is "Wireless Network Connection" and wired is "Local Area Connection" (then
  "Local Area Connection 2", ...). Renames made in the folder are stored in
  `~/.config/paneless/network-names`.
- **Duration.** The activation time is kept in `$XDG_RUNTIME_DIR/paneless-net/activated.json`.
- **Packet counts** come from `/sys/class/net/<if>/statistics`. The tray polls every 500 ms;
  nothing else polls.
- **Passwords.**
  - They are passed straight to NetworkManager (`add_and_activate_connection`), which stores
    them according to its settings.
  - They are never logged, never written by us and never put on a command line.
  - For a saved network the key fields stay empty ("already stored on this computer").
- **Polkit.**
  - Enable/disable and connecting use NetworkManager's own actions. On the default desktop
    policy these need no password.
  - Saving a system connection may ask through mate-polkit.
  - BlueZ needs no polkit for an active-seat user.
  - If the Bluetooth adapter is rfkill-blocked, "Turn Adapter On" runs `rfkill unblock bluetooth`.
- **Captive portals.** When NetworkManager reports connectivity `portal` after Connect, the
  chooser runs `xdg-open` on NetworkManager's connectivity-check URI (Ubuntu's
  `connectivity-check.ubuntu.com`), which the portal redirects to its login page in IE5/Firefox.
- **Hidden networks.** Use Add... ("Wireless Network Properties": SSID, Network Authentication,
  key).
- **Bluetooth audio.** Paired headsets become PipeWire sinks without help from us. The wizard's
  last page points to Volume Control.

## 7. Testing (no sudo)
Run `tools/test_xvfb.py <network dir> mock|real <scale> [:display]`. It uses Xvfb, a private
dbus session, and marco frames with the PANELESS theme from the build tree. `real` sets
`PANELESS_NET_READONLY=1` and only lists the host's devices, networks and connections; it never
connects, toggles or pairs.

`tools/compare.py` rebuilds `screenshots/compare-*.png`.

`tools/make_icons.py` regenerates all icons and art from `sources/` and `refs/`. It needs
Pillow and is a build-time-only step.

## 8. Known limits
- Gtk.StatusIcon (XEmbed) works with xfce4-panel 4.20's systray, but it was tested here only in
  a demo taskbar strip. The host has no xfce4-panel.
- Windows 2000 had no Wi-Fi or Bluetooth UI. Those screens are built from Win2K dialog parts
  and compared with the closest real Win2K dialogs (see refs/SOURCES.md).
- The wizard watermark is drawn in the style of Win2K's own (dark navy, globe, framed emblem).
  It is not a Microsoft bitmap, because Win2K never shipped a Bluetooth one.

## 9. Dialled connections (VPN, broadband)
Status (`conn:UUID`) uses netshell.dll 1802 and 1804; the tray shows an icon for each open one. Details come from what pppd wrote to the system
log, so a user who may not read it sees fewer lines. To test: `update/tests/vm/pptpsrv.py` (a small PPTP server) and `pppoe-server` in a network
namespace of a throw-away machine. pppd 2.5: `require-mppe` alone offers 40-bit encryption only, `require-mppe-128` must be set with it.
