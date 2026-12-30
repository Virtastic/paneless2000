# inetcpl: Internet Options / Internet Properties

Fixes G1 of `qa/round4/REPORT.txt`. Control Panel > Internet Options opens the Windows 2000 "Internet Properties" sheet.
Tools > Internet Options in the IE5-styled Firefox opens the same sheet, titled "Internet Options".

## Merge

1. `for p in inetcpl/patches/*.patch; do patch -p1 < "$p"; done`
   | Patch | Changes |
   |---|---|
   | 01-paneless-cfg-internet-options | `logon-browser/.../paneless.cfg`: one helper on line 2, the rest appended as section 4 |
   | 02-control-panel-opens-internet-properties | Control Panel entry in `apps/` and `cpl2/`, and `apps/tools/gen_control_panel.py` |
   | 03-chroot-setup-inetcpl | copies `rootfs/`, makes Firefox the default for http, https and HTML (the image had no such default) |
   | 04-build-stage-inetcpl | stages `inetcpl/rootfs` |
2. Patch 01 applies in any order with `iefonts/patches/04` and `discordwin/patches/01` (checked). Its section 4 is skipped when `PANELESS_APP` is set.
3. Needs `cpl2/` (sheet frame) and `helpbtn/` ("?" button). Both are already in the image.
4. To change the browser side, edit `src/agent.js` and rebuild with `tools/mkcfg.py OUT BASE`, BASE being the file without section 4.

## How settings are applied

Firefox is the only program that writes its profile.

- **Browser running:** the dialog talks to section 4 of `paneless.cfg` over `$XDG_RUNTIME_DIR/paneless-ie-<profile>.sock` (mode 0600). Changes apply at once.
- **Browser closed:** changes wait in `~/.config/paneless/internet-options.pending.json` and are applied at the next start.
  Clearing history, forms or passwords starts Firefox once without a window. The cache folder is deleted directly.
- **Stored-only values:** `~/.config/paneless/internet-options.json`.
- **Allowed settings:** a fixed list with a check on each value. Certificates, TLS, safe browsing, sandbox, add-on signing and updates are not in it.
- **Updates:** nothing in the Firefox package is modified. `paneless.cfg` is our own file, but section 4 uses Firefox internals, so test it after a major update.

The code is inside `paneless.cfg` because Firefox refuses to load a script from a `file://` address there.

## What works

"Seen" = the effect was seen in the browser or its files. "Value" = the setting was written, its effect was not checked. "Not tested" = coded only.

| Control | State |
|---|---|
| Home page: Use Current, Default, Blank, typed address | seen |
| Delete Files, Clear History, Clear Forms, Clear Passwords (each asks first) | seen, browser running and closed; Clear Forms only running |
| Days to keep pages in history | seen (30-day-old visit removed at 5 days) |
| Settings: disk space, check for newer versions | value |
| Settings: View Files | seen; Move Folder and View Objects not tested |
| Colors: visited, unvisited, hover, background | seen |
| Fonts, Languages | seen |
| Accessibility: ignore font sizes | seen; ignore colors, ignore font styles, own style sheet not tested |
| AutoComplete check boxes | not tested |
| Certificates, Publishers | opens Firefox's certificate manager (Certificates seen) |
| My Profile (Address Book) | not tested, Thunderbird is not in the harness |
| LAN Settings: proxy server on and off | seen (page fetched through a local test proxy) |
| LAN Settings: exceptions | value; automatic detection and script not tested |
| Dial-up list, Add, Remove, Settings, Setup | not tested, no NetworkManager in the harness |
| E-mail program | seen; the other handlers use the same code, not tested |
| Reset Web Settings | home page seen; search provider reset returned success |
| Default browser check | seen, our own Windows-style question |
| Advanced: underline links, Go button, show pictures, empty Temporary Internet Files on close | seen |
| Advanced: reuse windows, play sounds, print backgrounds, no search from the Address bar, encrypted pages, IE desktop icon | value |
| Advanced: downloads notice, inline AutoComplete, smooth scrolling, HTTP 1.1 (2), animations, videos, placeholders | not tested |
| Restore Defaults | seen |

**Only store a value:** zone levels and zone site lists, dialing mode and default connection, HTML editor, FTP, and in Advanced: ALT text, caret,
UTF-8 URLs, close unused folders, script debugging, script errors, Install On Demand, offline sync, hit counting, page transitions, Personalized
Favorites, friendly errors, friendly URLs, the three Java items, dithering, Profile Assistant. The three other "When searching" choices behave alike.

**Cannot be changed, and say why when clicked:** updates, certificate revocation (2), Fortezza, PCT, SSL 2/3, TLS 1.0, certificate and form warnings.

**Security wording:** the level texts say that the level is saved, has no effect on Web sites, and that the browser's protection is the same in
every zone. Custom Level shows what the browser really does. Content Advisor says that it is not available.

**Firefox's own settings page:** right-click the sheet > More Settings..., or `paneless-inetcpl --browser-settings`. Edit > Settings is hidden.

## Prompts removed

- "Open previous tabs?" bar. It appears on the second start, also after a normal exit. Reproduced without the patch, gone with it.
- "Open Firefox in Troubleshoot Mode?" after several crashes. Reproduced without the patch, gone with it.
- "Close window and quit Firefox?" on Ctrl+Q.
- Firefox's in-product messages (default browser, sign-in, what's new, feature tips): turned off by preference, not each one provoked.

After a crash the browser now opens the home page, where Firefox by itself reopened the last pages. Ctrl+Shift+T brings them back (seen).

## Tested only in the harness

Private Xvfb with the image's Firefox 162.0.2, theme and marco, throwaway profiles, scale 1 and 2 (`tools/run.sh`).
All tabs and ten sub-dialogs were captured at both scales with the raised tabs of `fidelity4/`. The functions were tested at scale 1; at
scale 2 the menu route and the Go button. Most of this ran on top of
an earlier iefonts patch 04 and discordwin patch 01. With the iefonts patch 04 of 10:16 only the start, the agent's answer and
Tools > Internet Options were run again, at both scales.
Two checks of the protections: 12 forbidden changes were refused, and no security preference in the test profile was changed.

**Not tested:** a built ISO, a real session, AppArmor, Pixelbook hardware, a Firefox update, and opening the sheet from the Control Panel
window itself (the same command was run directly).

## Compared with the original

`compare-*.png`. Security, Connections, Advanced, AutoComplete, Colors and Accessibility are next to figures of the Internet Explorer 5 Resource Kit
(black and white, IE 5.0; see `refs/SOURCES.md`). **No picture of General, Content or Programs was found**, so those show the control positions
measured in the dialog templates of the Windows 2000 CD. A script compared the numbered controls of General, Security, Content, Connections,
Advanced, Settings, Colors, Fonts, Languages and AutoComplete with the templates. They match except the days field (3 px wider, so "999" fits),
the taller font lists, the color buttons and the slider. Programs was compared by eye; LAN Settings and the zone site lists were not compared.

## Gaps

- The icons are our own drawings or built from icons already in the image. The originals are on the CD (`I386/INETCPL.CP_`, `INETCPLC.DL_`)
  but were not used, because nothing from `whatsthis/src/` may ship. The popup help texts are our own too.
- "Customize Links" in the links bar (`policies.json`) and on the start page (`home.html`) still opens Firefox's settings page.
- Choosing a color opens the GTK color dialog, as in `cpl2/`, not the Windows one.
- Certificate manager and settings page keep Firefox's look.
- The Tools menu still has Firefox entries (Sign In, Edit PDF, Extensions and Themes, Browser Tools). Not changed here.
- In other `cpl2/` applets, drop-down lists open only from the arrow. Here a click on the field works too (`ui.py`, `_drop`); worth copying.

## Decisions for the owner

1. Days in history: shows 999 and removes nothing until the user sets a number. The Windows 2000 default is 20, which would delete older history.
2. "Reuse windows" is off, as Firefox behaves now. Windows 2000 had it on.
3. The default browser check is off. Windows 2000 had it on.
4. After a crash: home page (now, as in IE5) or Firefox's silent reopening of the last pages (remove the `resume_from_crash` line).
