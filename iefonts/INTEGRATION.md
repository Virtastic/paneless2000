# iefonts/: IE5 / Outlook Express fonts, crisp 2x, authentic IE 5.01 toolbar art and layout

Round 1 (patches 01-03, rootfs art) is merged. **Round 2** adds patches 04-05, new rootfs files and the compare
sheets `compare-ie5-r2-1x.png`, `compare-ie5-r2-2x.png`, `compare-ie5-r2-menus-1x.png`, `compare-web-fonts-r2.png`.

## Round 2 in short
Against the real Win2K screenshot (`refs/gbg-ie5-win2000pro.png`, IE 5.01, 592x385 client), the same-size
PANELESS window now differs in only three places, at 1x and at 2x (2x sampled every second pixel):

| What differs | Pixels | Why |
|---|---|---|
| IE's vertical scrollbar | 2456 | IE always shows a (disabled) vertical scrollbar, even on about:blank. Not done, see the notes. |
| Page icon colours | 63 | The reference is a 16-bit screenshot (128 is stored as 132, and so on). The shapes match. |
| Menu accelerator underlines | 37 (1x only) | These are visible in PANELESS and hidden in the reference. That choice belongs to keys/ (see the notes). |

All other client pixels are identical: menu bar, throbber band, Standard Buttons, Address/Go/Links band, the
sunken page edge and the status bar with its zone icon and size grip. At 2x every 2x2 block is uniform except the
37-pixel underline row (Gecko draws the accesskey underline 1 device px thick there).

## Findings (round 2)
- **IE 5.01's default Standard Buttons** use browseui RT_BITMAP **267/268** (16x16 cold/hot, same cell order as
  265/266). Back, stop, refresh, home, search, favorites, print, history and mail match the reference with 0
  differing pixels.
  - Text appears only on Back, Search, Favorites and History, to the right of the icon.
  - Drop arrows (5x3) appear on Back, Forward and Mail. Mail is one drop-down button, not a split button.
  - Widths: Back 49+13 (split), Forward 24+13, Stop/Refresh/Home 24, separator 7, Search 64, Favorites 76,
    History 64, separator 6, Mail 31, Print 24. The icon is 4 px in and the text starts 2 px after the icon.
  - IE never greys Stop, Refresh or Home (Firefox disables Stop and Reload on about:blank).
- **comctl32's disabled emboss** turns every opaque pixel that is *not white* into grey 128 and adds a white copy at
  (+1,+1). Round 1 used luminance < 192, which was wrong. The tool is fixed and all `*-disabled` art is regenerated.
  The disabled Forward now matches the reference with 0 differing pixels.
- **The throbber sat next to Help because of Firefox's `<spacer>`.** `#toolbar-menubar` holds a flexible spacer
  that is laid out after `::after`. It is hidden now. **apps2/oexpress OE userChrome has the same
  `#toolbar-menubar::after` construction and probably the same bug** (see the notes for oexpress/).
- **Address bar.** `var gInitialPages` in browser.js blanks the field for about:blank. paneless.cfg removes
  "about:blank" from it, so the field shows `about:blank` as IE does.
  - Firefox rounds `.urlbar-input-container` (24 px radius, overflow clip). That clipped the drop button's corner,
    so the radius is now 0.
  - In 18 px the input text was centred at 2.5 px, which rounds differently at 1x and 2x. A 1 px top padding makes
    2x an exact double.
- **Links band.** The band is collapsed to "Links" plus the » chevron, as in the reference.
  - Firefox's bookmarks toolbar skips its overflow check while its items box is 0 px wide, so it is 1 px wide now.
  - The chevron menu shows IE's Internet-shortcut icon. Firefox 162 menus draw icons as `html:img.menu-icon`, so the
    rule uses `content:`.
- **Button order after a chrome re-copy.** The fix is `fixButtonOrder()` in paneless.cfg: it moves widgets with
  CustomizableUI to the fixed index, then reorders the DOM. It runs on window setup, after delayed startup and
  once more after a timeout.
  - Test: 3 starts on a profile whose saved state was deliberately scrambled to the old flake order (with
    `email-link-button`) and whose chrome stamp was stale. The chrome was re-copied and the order was correct
    every time.
- **Title bar icon.** Firefox calls SetIcon("default"), which asks the icon theme for the brand name "firefox". The
  Win2K theme maps that to the big desktop "e" (web-browser.png).
  - paneless.cfg now sets `icon="main-window"` on the browser window. iefonts installs `main-window.png` in the Win2K
    theme at 16/32/48 px and @2: iexplore.exe group 32529, the 256-colour page-with-e.
  - `_NET_WM_ICON` is that icon (0 px difference), in the title bar and on the taskbar button.
  - Against the reference title bar, the "e" is identical and the page's grey right/bottom shading is lighter in
    the reference. The reference is probably IE 5.01 gold; ours is the SP4 file.
  - The firefox.png -> web-browser.png mapping in icons/ is left alone.
- **Status bar** (new in this round; it was a single wide pane before). IE 5.01 has two face rows, then 18 px
  sunken panes with 2 px gaps, flush with the window edges: [page icon "Done" ... ][22][22][zone icon "Internet",
  151 px].
  - The zone icon is inetcpl.cpl icon group 1313 (`Zones\3` Icon = `inetcpl.cpl#001313`, 16x16). It matches the
    reference with 0 differing pixels.
  - The size grip is comctl32's 13x13 pattern, drawn over the last pane's corner. It is hidden when the window is
    maximized, as comctl32 does.
  - Hovering a link shows the URL in pane 1.
  - The page edge is EDGE_SUNKEN: shadow/hilite outside, dkshadow/face inside. As in GDI, the bottom/right colour
    owns the mixed corners.
- **Back/Forward drop-downs.** Clicking within 13 px of the right edge of Back or Forward opens the history list and
  does not navigate.
  - Firefox's list holds the whole session with the current page as a radio item. IE's Back list holds only the
    pages behind (nearest first) and Forward only the pages ahead, so paneless.cfg filters and orders the list on
    every showing.
  - Titles only, with no favicons. This is from memory: there is no reference screenshot of this menu in refs/, and
    a web search found Microsoft's description but no screenshot.
- **Mail button** (the `paneless-mail-button` widget replaces `email-link-button`) offers: Read Mail, New Message...,
  Send a Link..., Send Page..., separator, Read News.
  - Read Mail/News start `/usr/local/bin/paneless-outlook-express`, or `thunderbird` if that is missing.
  - New Message runs it with `-compose`.
  - Send a Link/Send Page use Firefox's `MailIntegration`.

## Fonts (round 2)
- **Arial, Times New Roman and Courier New** (office/'s real Win2K files) are used by web pages. fonts/' alias rules
  no longer redirect them: `fc-match` gives arial.ttf, times.ttf and cour.ttf.
- **New: 25 more real Win2K faces** from the same SP4 CD (`I386/*.TT_`, 7z + cabextract, extracted fonts only) are
  in `rootfs/usr/share/fonts/truetype/paneless-win2k/`:
  - Verdana x4, Georgia x4, Trebuchet MS x4, Palatino Linotype x4, Comic Sans MS x2
  - Arial Black, Impact, Lucida Console, Lucida Sans Unicode, Symbol, Webdings, Wingdings
  - Tahoma, MS Sans Serif and Marlett are deliberately left out (the pixel-exact PANELESS Tahoma stays). Sylfaen is
    also left out.
  - The folder is shared with office/. There are no name clashes: office/ ships `README`, and ours is
    `README.iefonts`.
- `29-paneless-win2k-aliases.conf` uses `<accept>`, so it steps aside by itself. `fc-match` gives the CD file for
  Verdana, Georgia, Trebuchet MS, Comic Sans MS, Lucida Sans Unicode, Arial Black, Impact, Palatino Linotype,
  Webdings and Wingdings.
- **Lucida Console** needed **patch 05**: apps/' Notepad rule *preferred* "PANELESS Console". With `<accept>` the real
  lucon.ttf wins, and PANELESS Console / DejaVu Sans Mono only stand in if the file is missing.
- **Rendering in IE** (`compare-web-fonts-r2.png`): pixels were counted on the font test page for every family.

  | Size | Rendering |
  |---|---|
  | 11, 13, 16 px | Pure black, no grey pixels (Win2K's default, smoothing off) |
  | 18, 24 px | Greyscale, per fonts/' 17 px rule |

  An unknown face falls back to Times New Roman, IE's default proportional font, never to a symbol font.
- **Symbol fonts.** Wingdings, Webdings and Symbol draw their own glyphs (Symbol "abc" = αβχ, as on Windows).
  - They are not fallbacks for normal text. In `fc-match -s sans-serif`, Symbol comes 36th/37th and Wingdings 181st,
    after every Latin face.
  - Small item for fonts/: `fc-match Symbol` still returns Wine's `/usr/share/fonts/truetype/wine/symbol.ttf`,
    although the CD file has the higher fontversion (2.5 vs 1.1). Firefox renders Greek either way. Add a rule if
    the CD file must win everywhere.
- Stale comment for fonts/: line 9 of `53-paneless-generic-families.conf` still says the Win2K names map to
  Liberation.

## Findings (round 1)
- **IE and OE are not snaps in the current ISO.** IE is the Mozilla Firefox 162 build in /usr/lib/firefox (logon-browser/).
  OE is the Thunderbird tarball in /opt/thunderbird (apps2/); the thunderbird snap is still seeded but the launcher
  doesn't use it. Both use the system fontconfig, so the snap-confinement theory (fonts/ gap #1) doesn't apply.
- **Real cause of the smooth text: xsettings `Xft/Antialias=1`.** Gecko applies the GTK screen font options
  over fontconfig's per-size answer, so with Antialias=1 every size is greyscale-smoothed. **`-1` (unset)** lets
  fontconfig alone decide for every client; GTK/Pango output is unchanged (Getting Started: 0 differing pixels).
- **Gecko picks fonts by family name.** The chrome CSS names **"PANELESS Tahoma 11"** directly (11 px Win2K strike,
  GDI advances, 22 px doubled strike). "PANELESS Tahoma N" = an N-**pixel** strike: Win2K's Tahoma 8 pt is PANELESS
  Tahoma 11.
- **IE toolbar art** comes from `I386/BROWSEUI.DL_` on the SP4 CD:
  - RT_BITMAP 265/266: 20 px cold/hot.
  - RT_BITMAP 267/268: 16 px cold/hot.
  - RT_BITMAP 290/291: the Go button.
  - RT_BITMAP 306: the flag throbber, 41 frames.
  - 7z writes `bfOffBits` 2 bytes too far for these resources; the tool recomputes it.

## What is in this folder
| Path | What |
|---|---|
| `patches/01-…`, `02-…`, `03-…` | Round 1, merged (fonts/ Antialias -1; logon-browser Tahoma strike, content fonts, art; apps2 OE fonts). |
| `patches/04-logon-browser-ie501-layout-buttons-address-links-statusbar.patch` | **Round 2.** logon-browser `userChrome.css`, `paneless.cfg`, `paneless-version` (→ `paneless-ie5-3`, so existing profiles re-copy the chrome). Everything listed under "Findings (round 2)". |
| `patches/05-apps-notepad-lucida-console-real-face.patch` | **Round 2.** apps/ `60-paneless-notepad.conf`: `<prefer>` → `<accept>`, so the real Lucida Console is used when installed (comment updated). |
| `rootfs/usr/share/paneless/firefox/chrome/ie5/` | 143 files. **Replaces** logon-browser's files of the same name and adds new ones. Round 2 added `sm-<button>-{cold,hot,disabled}`, `ddarrow`, `ddarrow-disabled`, `chevron`, `page`, `zone-internet`, `sizegrip` (each -1x/-2x) and regenerated every `*-disabled`. Every 2x is a nearest-neighbour double. |
| `rootfs/usr/share/icons/Win2K/{16x16,32x32,48x48}{,@2}/apps/main-window.png` | **New.** IE 5.01 window icon (iexplore.exe group 32529, 256 colours) for the title bar and taskbar. |
| `rootfs/usr/share/fonts/truetype/paneless-win2k/` | **New.** 25 Win2K TrueType files + `README.iefonts` (personal build only, do not redistribute). |
| `tools/make-ie5-art.py` | Rebuilds all IE art from the CD: `python3 -I tools/make-ie5-art.py ../whatsthis/src/iso/win2k-full.iso rootfs/usr/share/paneless/firefox/chrome/ie5 shots/ie5-authentic-art-sheet.png rootfs/usr/share/icons/Win2K` (7z, cabextract, Pillow; DLL/EXE/CPL parsed as data only). |
| `tools/double-1x-art.py`, `launch.sh`, `q`, `s`, `g`, `qmp.py`, `compare.py`, `fonttest.html` | 1x art doubler, VM harness (VNC :18, `/var/tmp/paneless-iefonts`, 9p agent) and the compare-sheet maker. |
| `refs/` | Real Win2K IE 5.01 and OE 5 screenshots (guidebookgallery). |
| `compare-ie5-r2-1x.png`, `compare-ie5-r2-2x.png`, `compare-ie5-r2-menus-1x.png`, `compare-web-fonts-r2.png` | Round 2: real vs round 1 vs round 2 (plus x3 zooms), 2x device pixels vs the real screenshot doubled, menus, fonts. |
| `compare-ie5-1x.png`, `compare-ie5-2x.png`, `compare-oe5-*.png`, `compare-web-content-fonts.png` | Round 1. |

## chroot-setup.sh
No new lines are needed.
- The existing `cp -a "$S/iefonts/rootfs/." /` (line ~206, after logon-browser) installs the new art, icons and
  fonts.
- The later `gtk-update-icon-cache -f -t -q /usr/share/icons/Win2K` (lines ~354/508) picks up `main-window.png`.
- `fc-cache -f /usr/share/fonts/truetype/paneless-win2k` (line ~509) indexes the fonts.

Apply patches 04 and 05 with `patch -p1` from the tree root. Both dry-run clean, alone and together, on the
current tree (checked at 10:20 today). 01-03 are already in the tree (reverse dry-run clean).

## How it was tested
- **VM.** The current ISO, read-only, in its own QEMU (VNC :18, `-m 3072`, OVMF vars and 9p share under
  `/var/tmp/paneless-iefonts`). The tree files plus patches 04/05 and iefonts/rootfs were copied into the live session
  as root. The ISO itself is older (paneless-ie5-1), so everything was deployed from the stage. The VM is shut down.
- **1x and 2x.** Both were tested in the same 2400x1600 session with `PANELESS_SCALE=1|2 paneless-hidpi --apply`.
  - IE was opened at exactly the reference's client size (592x385, or 1184x770 at 2x).
  - Each shot was compared pixel by pixel with `refs/gbg-ie5-win2000pro.png`. Remaining differences are in the
    table at the top.
  - At 2x, every 2x2 block was also checked for uniformity.
- **Interaction.**
  - Back/Forward split arrows open the filtered list without navigating.
  - The Mail menu works.
  - The Links chevron lists the links with IE icons.
  - about:blank shows in the Address field.
  - Hovering a link shows the URL in the status bar.
  - The maximized window has no grip.
  - Button order holds after a chrome re-copy (3 runs).
  - Fonts: `fc-match` for all names, the font test page and the symbol-font page at 1x (round 2). Web-font
    rendering at 2x was covered in round 1.

## Not done / notes for the owner of each folder
- **IE's always-visible vertical scrollbar (logon-browser).** IE 5 shows a disabled vertical scrollbar on every page
  (`<body scroll=yes>` default). It accounts for 2456 of the 2556 pixels still different.
  - `html { overflow-y: scroll }` in userContent.css would match top-level pages, but it would also put scrollbars
    into iframes (ads, embeds, captchas). Gecko has no top-level-only selector, so this is left to logon-browser.
  - How the disabled scrollbar looks is the theme's job.
- **Menu accelerator underlines (keys/).** The real IE screenshot shows no underlines. Win2K's default is "Hide
  keyboard navigation indicators until I use the Alt key".
  - keys/ does hide-until-Alt for GTK (`paneless-keys-module.c`). Firefox and Thunderbird are not covered: they
    always underline.
  - The underline comes from `-moz-label-content` on `label[value][accesskey]::before` (toolkit xul.css), which
    CSS can't restyle per element. Hiding it until Alt in Gecko needs a different approach (e.g. a userChrome
    rule keyed on a root attribute that paneless.cfg toggles on Alt). That is left to keys/, as asked.
  - At 2x the underline is 1 device px thick (font metric), the only non-doubled pixels in the chrome.
- **Tools menu (logon-browser / inetcpl).** The Tools menu still holds Firefox's entries (Downloads, Extensions and
  Themes, Sign In, Firefox View, Edit PDF, Browser Tools, Page Info). IE 5.01 has, from memory (check against a
  reference), Mail and News ▸, Synchronize..., Windows Update, Show Related Links, Internet Options.... Not touched
  here: inetcpl/ owns Internet Options.
- **Title bar position (marco).** Relative to the reference, the caption icon and text sit about 1 px right/down
  and the frame edge rows differ. That is marco's theme, not IE.
- **For oexpress/ (Outlook Express).** No OE change was started in iefonts round 2, so there is no OE patch.
  Findings from `refs/gbg-oe5-win2000pro.png` and the IE work:
  - The OE userChrome's `#toolbar-menubar::after` flag probably ends up beside Help. Thunderbird's menubar toolbar
    also contains a flexible `<spacer>` that is laid out after `::after`. The IE fix is
    `#toolbar-menubar > spacer { display: none }` plus `margin-inline-start: auto` on the flag (and see the IE throbber
    rule for the 38x22 band with its etched separator).
  - The real OE flag sits in its own band at the far right of the menu row, like IE's.
  - The real OE folder tree has the "Outlook Express" root item, dotted lines and expanders.
  - In the reference, Find is **not** greyed.
  - The status bar pane structure and the sunken client edge in the IE userChrome (box-shadow insets, the
    bottom/right colour owning the corners) can be reused as they are.
- **OE toolbar art.** OE 5.5's toolbar bitmaps are in `msoeres.dll`, which is not on this CD image.
- **Testers.** The Firefox main process is `firefox`: `pkill -f firefox-bin` leaves it running. Remove
  `sessionstore*` too, or a crashed session comes back with two windows.
