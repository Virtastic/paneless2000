# logon-browser: integration

Two parts: **A** the "Log On to Windows" LightDM greeter, **B** Firefox (Mozilla .deb) restyled as
Internet Explorer 5. Both are rootfs overlays plus a small setup script run inside the chroot.

## Part A: paneless-greeter (custom LightDM greeter, Python + GTK3 + liblightdm-gobject)

Why custom: web-greeter/nody-greeter are not in the resolute archive, and lightdm-gtk-greeter and
slick-greeter cannot reproduce the Win2K layout (banner, Options >> button, Shutdown dialog, error
boxes). `gir1.2-lightdm-1` (universe) gives full LightDM access from Python.

chroot-setup.sh, after the main `rootfs/` copy:
```bash
cp -a "$S/logon-browser/greeter/rootfs/." /
APT=("${APT[@]}") bash "$S/logon-browser/greeter/setup-greeter.sh"
#  = apt-get "${APT[@]}" install -y --no-install-recommends python3-gi python3-gi-cairo gir1.2-gtk-3.0 \
#      gir1.2-lightdm-1 lightdm-gtk-greeter fonts-wine ; chmod 755 /usr/sbin/paneless-greeter
```
(`$S` = repo root; universe must be in /tmp/apt-src/ubuntu.sources, which it is for Xubuntu.)

Files:
- `/usr/sbin/paneless-greeter` launcher: falls back to `lightdm-gtk-greeter` if python3-gi/LightDM GIR fail to import.
- `/usr/share/paneless-greeter/paneless-greeter.py`, `paneless-greeter.css`, art (`banner-*`, `stripe-*`, glyphs).
- `/usr/share/xgreeters/paneless-greeter.desktop`
- `/etc/lightdm/lightdm.conf.d/60-paneless-greeter.conf` (`greeter-session=paneless-greeter`, `greeter-hide-users=true`).
  Must sort after any other conf that sets greeter-session; the existing lightdm-gtk-greeter theme
  config stays as the fallback's look.
- `/etc/lightdm/paneless-greeter.conf`: `require-ctrl-alt-del` (Welcome screen, default false), `scale=auto`
  (2 at >=1800 px high, so 2x on the Pixelbook), `banner=native|pixel`, `session=` (empty = user's/default),
  `remember-last-user`, `theme-name=PANELESS`, `icon-theme-name=Idk2k`, `cursor-theme-name`, `cursor-size`.
- Live session: casper autologin is unaffected; the greeter only appears on the installed system
  (and on log off).

Screens: Welcome (optional Ctrl+Alt+Del), Log On to Windows (collapsed/expanded Options, "Log on using
dial-up connection" checkbox), Logon Message error with the exact Win2K text, Shut Down Windows dialog
(Shut down / Restart / Stand by / Hibernate, filtered by what LightDM allows), "Please wait... Loading
your personal settings". Last user name is remembered in `~lightdm/.cache/paneless-greeter/state`.

Regenerate art: `greeter/tools/render_banner.py ../assets/reference ../assets/fonts/LibreFranklin.ttf greeter/rootfs/usr/share/paneless-greeter`.
Test without LightDM: `greeter/tools/shoot.sh 800x600 1 logon out.png` (mock backend, password "password").

## Part B: Firefox as Internet Explorer 5

chroot-setup.sh, after the main `rootfs/` copy:
```bash
cp -a "$S/logon-browser/firefox/rootfs/." /
APT=("${APT[@]}") bash "$S/logon-browser/firefox/setup-firefox.sh"
```
setup-firefox.sh does exactly:
1. copies `/etc/apt/sources.list.d/mozilla.sources` into `/tmp/apt-src/` (chroot-setup.sh restricts APT to it);
   verifies key `/etc/apt/keyrings/packages.mozilla.org.asc` = fingerprint `35BAA0B33E9EB396F59CA838C0BA5CE6DC6315A3`
   (shipped in the overlay; source https://packages.mozilla.org/apt/repo-signing-key.gpg).
2. purges Ubuntu's snap-transitional `firefox` deb if present;
3. deletes the firefox entry from `/var/lib/snapd/seed/seed.yaml` and its `.snap` (Thunderbird snap untouched);
4. `apt-get update && apt-get install firefox` from packages.mozilla.org;
5. enables `paneless-firefox-snap-cleanup.service` (first boot: `snap remove --purge firefox` if it still exists);
6. sets `WebBrowser=firefox` in `/etc/xdg/xfce4/helpers.rc` and the x-www-browser alternative.

Repo + pin (in overlay):
```
# /etc/apt/sources.list.d/mozilla.sources
Types: deb
URIs: https://packages.mozilla.org/apt
Suites: mozilla
Components: main
Signed-By: /etc/apt/keyrings/packages.mozilla.org.asc
# /etc/apt/preferences.d/mozilla
Package: *            Pin: origin packages.mozilla.org   Pin-Priority: 1000
Package: firefox*     Pin: release o=Ubuntu              Pin-Priority: -1
```
NOTE: if the seed.yaml is in the read-only lower layer, the edit still works because the chroot is an
overlay; check `snap list` in the test VM. If the seed has an assertion-checked model listing firefox as
required, the snap may come back: then the first-boot unit removes it.

Thunderbird: Mozilla publishes no Thunderbird .deb, so the thunderbird snap stays as is.

### How the skin is applied
- `/usr/lib/firefox/defaults/pref/paneless-autoconfig.js` → loads `/usr/lib/firefox/paneless.cfg` (autoconfig, sandbox off).
- `paneless.cfg`:
  - default prefs: legacy userChrome on, system title bar (`browser.tabs.inTitlebar=0`),
    home page `file:///usr/share/paneless/ie/home.html`, `browser.link.open_newwindow=2` (+restriction 0) so links open
    new windows, no tab strip, compact density, light theme, Win-style scrollbars, telemetry/studies/surveys off;
  - `browser.uiCustomization.state` with an IE5 layout;
  - on each window: creates the **Standard Buttons** toolbar (`#paneless-buttons-bar`, a registered
    CustomizableUI area) with Back, Forward, Stop, Refresh, Home | Search, Favorites, History | Mail, Print;
    widgets for Search (focuses address bar search), Favorites/History (toggle sidebar = IE Explorer bar), Go;
    renames Bookmarks menu → **Favorites** (Add to Favorites..., Organize Favorites..., Links folder);
    window title = `<page title> - Microsoft Internet Explorer`;
  - copies `/usr/share/paneless/firefox/chrome/` into `<profile>/chrome/` whenever `paneless-version` differs
    (a user's own chrome dir is kept as `chrome.bak`). Bump `paneless-version` when changing CSS/art.
- `/etc/firefox/policies/policies.json`: menu bar always shown, no updates/telemetry/Pocket/first-run, IE5 Links
  (Free Hotmail, Windows Update, Windows) and Favorites (MSN, Radio Station Guide, Web Events).
- `userChrome.css` + `ie5/*.png` (1x and 2x via `image-set`): grey #d4d0c8 bevelled bands with grippers, menu bar with
  the animated Windows flag throbber at the right, big buttons with text labels and IE5 hot/cold (colour on hover)
  icons, "Address" label + sunken combo with page icon and drop arrow, green-arrow "Go", "Links" band,
  Win2K menus/tooltips, status bar ("Done", empty panes, "Internet" zone with globe) built from Firefox's
  status panel, so link URLs show there on hover.
- `/usr/local/share/applications/firefox.desktop` shows Firefox as "Internet Explorer" in menus (needs an IE icon
  name from the icons workstream; currently `web-browser`).
- `/usr/share/paneless/ie/home.html`: local IE5-era start page (original text, no MS logos copied).

Regenerate art: `firefox/tools/render_ie5_art.py ../icons/sources/icons_win2k_sp4_en <Windows logo svg> firefox/rootfs/usr/share/paneless/firefox/chrome/ie5 screenshots/ie5-toolbar-art-contact-sheet.png`.
Test: `WORK=<tmp> FONTDIR=<dir with tahoma.ttf> PANELESS_SHARE=<share with PANELESS theme> firefox/tools/test_firefox.sh 1024x768 1 out.png [url]`.

Maintenance: the CSS/cfg use Firefox 162 DOM ids (`#nav-bar`, `#urlbar`, `.urlbar-background`, `#statuspanel`,
`#bookmarksMenu`, ...). After a major Firefox update re-run test_firefox.sh and fix selectors.

### Sources consulted (no code copied)
- https://github.com/MrOtherGuy/firefox-csshacks (MPL-2.0): status-bar-from-statuspanel idea
- https://github.com/osem598/Firefox-98 (licence unclear): reference only
- AMO "Fire 2000" and "Windows 98 (Standard)" themes: reference only
- Art: Back/Forward/Stop/Refresh/Home/History/throbber/Go redrawn; Search, Favorites, Mail, Print, page,
  Windows Update icons are authentic Win2K SP4 icons (shell32/msimn/mshtml) from icons/sources.
