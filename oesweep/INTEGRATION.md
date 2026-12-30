# oesweep: how to merge

Outlook Express half: `INTEGRATION-oe.md` (its patches 10-14 are already in the tree). **One file changed since:** `rootfs/usr/share/paneless/oe/l10n/en-US/branding/brand.ftl` - copy it again.
The maker's name stays "Mozilla" in texts: they say who receives data and whose rules apply, "Microsoft" there was untrue.

Internet Explorer half, from the project root:
1. `cp -a oesweep/rootfs/usr/share/paneless/ie5 rootfs/usr/share/paneless/` and the brand.ftl above
2. `patch -p1 < oesweep/patches/01-ie-loader.patch` (adds section 5 to `logon-browser/firefox/rootfs/usr/lib/firefox/paneless.cfg`)
3. Needs the Outlook Express files `/usr/share/paneless/oe/skin/*` and `oe/dialogs/caption.sys.mjs` in the image (they are). No package, service or build step.

Off switch: `PANELESS_IE_PLAIN=1 firefox`. Not loaded for web apps (`PANELESS_APP`) and the settings worker.
Default settings it changes (all can be changed back in Firefox): system print window, ask before each new download type, no open-tab and no search-engine suggestions in the Address bar. Nothing about certificates, TLS, safe browsing, permissions or updates.

Check after a build: https page shows the padlock; Favorites > Add to Favorites saves; `https://expired.badssl.com` shows the warning with "Advanced" and "Go back"; Ctrl+F, Ctrl+O, Help > About; a page with `alert()`; Print; nothing with "paneless-ie5:" in the browser console.
Firefox updates: menus and windows are ours and call Firefox's commands by name; if a part fails it logs "paneless-ie5: ..." and Firefox's own stays. The page dress depends on Firefox's element names and may need a look after a big update.

Test tools: `APP=ff RES=1280x1024 tools/sync.sh [2]`, `tools/ff-shots.sh DIR`, `tools/ff-more.sh DIR [names]`, `tools/ff-win.sh DIR TAG`. The test driver turns safe browsing off in the sandbox only.

## Check boxes, radio buttons, sliders on web pages (2026-12-26)
`boxes.sys.mjs` (window actor, all frames) looks at each box's computed `appearance`. "none" = the page draws it itself: the selectors that say so (nested ones resolved) are left out.
For all others a user sheet of that one document wins over the page, just as Firefox's own drawing ignores a page's border and background. Boxes in web components are never reached (`:root input`).
Tried: `tests/boxes.html` (every state, page that paints all inputs, own boxes, nested rule, frame, component, boxes added later), mouse, Space, arrows, 1x and 2x, Bootstrap's own boxes, a plain form.
`tests/load.html`: 15,000 spans, 200 boxes added one per frame: mean 16.3 ms a frame with it, 15.1 without, slowest 53 against 27. Not on paper (`@media screen`): Firefox prints its own boxes there.
Left: date and time fields keep Firefox's calendar picture and pop-up; Internet Explorer 5 had no such field.
