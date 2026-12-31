# oesweep: every window of Internet Explorer and Outlook Express, before and after

Outlook Express (Thunderbird 153.9.0esr): `SCREENS-oe.md`. This file: Internet Explorer (Firefox 162.0.2).

**Win2K** = the real window, rebuilt from the CD's own menus, dialog layouts and pictures. **dressed** = Firefox's own window with all its contents, in Win2K dress (grey, Tahoma, 3D edges). **modern** = still not Windows 2000. "not opened" = I did not see it, so no verdict.
Pictures: `sheet-ie-*.png`, `compare-ie-*.png` (main window against a real screenshot, the others before/after). For the small windows I found no real screenshots; they follow the resources of `browselc.dll` and `shdoclc.dll` from the CD.

| Surface | How reached | Before | What I did | After |
|---|---|---|---|---|
| Menus File, Edit, View, Favorites, Tools, Help | menu bar | Firefox's lists | IE 5.01 menus from the CD; every item runs Firefox's own command, items with nothing behind them are greyed | Win2K |
| Right-click menus: page, link, picture, text, field | right click | Firefox's lists | IE 5.01 menus | Win2K (page seen; link picture missed the link, the others only listed as text) |
| New tab | Ctrl+T, links | tab without a visible tab bar | opens a window, as IE 5 | Win2K |
| Find | Ctrl+F, Edit > Find | bar at the bottom | IE 5 Find window over Firefox's own search | Win2K |
| Open | Ctrl+O, Ctrl+L | file picker | IE 5 Open window | Win2K |
| About | Help > About | dark Firefox window | IE 5 About; names Mozilla Firefox, its version and licences | Win2K |
| Add to Favorites | Favorites menu, Ctrl+D | **did nothing at all**, no favourite was saved | Firefox's other window for it, as "Add Favorite" | dressed, works |
| Favorites bar, History bar | toolbar, Ctrl+I | round search box, line icons | grey caption, white list, yellow folders | dressed; folder names still "Bookmarks Toolbar/Menu", "Other Bookmarks" |
| Address bar list | type | rounded, icons, "Switch to Tab" | white list, thin frame | dressed |
| Padlock | status bar | **none, on no page** | IE 5 padlock in the status bar; shows only Firefox's verdict (closed / red mark / nothing); click opens Page Info > Security | Win2K |
| Alert, confirm, prompt, sign-in, "leave page?" | web page | rounded box, dark page | caption, 3D frame; site name stays; long texts scroll, buttons stay visible | dressed |
| Location, save password | web page | rounded panel over the toolbar | caption, Win2K buttons, below the Address bar; same words, same buttons, Firefox's delay before a click counts was not touched | dressed; password fields 32 px high, small arrow button beside "Not now" |
| Notifications question without a click | web page | could not be reached (no icon) | icon in the Address bar while a question waits | dressed |
| Download question | download | saved without asking | asks open or save (`always_ask_before_handling_new_types`) | IE 5's "File Download" (dialog 4416), then Save As, then the progress window with the flying pages (4352, `dl.xhtml`) |
| Print | Ctrl+P | Firefox's print page | system Print window | dressed (GTK print window in the harness; not tried with filedlg/) |
| Server not found, cannot connect, redirect loop, file not found | address | fox drawing, purple button | IE page look; "The page cannot be displayed" | dressed |
| Certificate warning, first and second step | bad certificate | same | same look with warning triangle; every word, both steps and the order unchanged | dressed |
| Page Info / Properties | File > Properties, padlock | light header | grey header | dressed; still three big pictures as tabs |
| Settings, add-ons, saved passwords, troubleshooting, about:config, downloads, licences, certificate viewer | addresses, links | modern | Win2K page dress | dressed; some buttons that only had a picture are blank (add-ons gear, passwords menu) |
| Organize Favorites | Favorites menu | "Library" | list and buttons, own names (seen in round 28) | dressed |
| View source | View > Source | tab | opens as a window | dressed (IE opens Notepad) |
| PDF page | .pdf | modern bar | nothing | **modern** |
| Date, time, date and time fields and their calendar | web page | flat field, round calendar | controls of comctl32.dll; month and week stay text fields, as Firefox has none | Win2K (round 28) |
| Color field | web page | GTK colour window | Windows 2000 Color box | Win2K (round 28) |
| Crashed page (about:tabcrashed) | a page's process ends | "Gah.", report ticked | look and words of the IE 5 error page; report never ticked by itself | dressed (round 28) |
| Private window | File > New | dark page | plain page | dressed |
| Camera/microphone, phishing/malware page, tooltips, translation, "close tabs?" | - | - | nothing | not opened |
| Profile chooser, Troubleshoot Mode, crash reporter, "already running" | before our code runs | modern | not possible from here | **modern** |

## The two reports
- **Minimized, then X did not work:** could not be reproduced. In the harness, at 1x and 2x: minimized and restored, once normal and once maximized: 0 pixels different after restoring. The X was then clicked on the restored maximized window: it closed (window gone; I did not check that the process ended; not clicked on a normal-size window) (`tools/ff-win.sh`, `sheet-ie-minimize.png`). It was tried with enough disk space and with the patched window manager of the harness, not on the laptop.
- **First start of Outlook Express:** always our Internet Connection Wizard, never Account Hub (see `SCREENS-oe.md`).
