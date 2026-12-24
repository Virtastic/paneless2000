# oesweep: how to merge

Outlook Express half: `INTEGRATION-oe.md` (its patches 10-14 are already in the tree). **One file changed since:** `rootfs/usr/share/ment2k/oe/l10n/en-US/branding/brand.ftl` - copy it again.
The maker's name stays "Mozilla" in texts: they say who receives data and whose rules apply, "Microsoft" there was untrue.

Internet Explorer half, from the project root:
1. `cp -a oesweep/rootfs/usr/share/ment2k/ie5 rootfs/usr/share/ment2k/` and the brand.ftl above
2. `patch -p1 < oesweep/patches/01-ie-loader.patch` (adds section 5 to `logon-browser/firefox/rootfs/usr/lib/firefox/ment2k.cfg`)
3. Needs the Outlook Express files `/usr/share/ment2k/oe/skin/*` and `oe/dialogs/caption.sys.mjs` in the image (they are). No package, service or build step.

Off switch: `MENT2K_IE_PLAIN=1 firefox`. Not loaded for web apps (`MENT2K_APP`) and the settings worker.
Default settings it changes (all can be changed back in Firefox): system print window, ask before each new download type, no open-tab and no search-engine suggestions in the Address bar. Nothing about certificates, TLS, safe browsing, permissions or updates.

Check after a build: https page shows the padlock; Favorites > Add to Favorites saves; `https://expired.badssl.com` shows the warning with "Advanced" and "Go back"; Ctrl+F, Ctrl+O, Help > About; a page with `alert()`; Print; nothing with "ment2k-ie5:" in the browser console.
Firefox updates: menus and windows are ours and call Firefox's commands by name; if a part fails it logs "ment2k-ie5: ..." and Firefox's own stays. The page dress depends on Firefox's element names and may need a look after a big update.

Test tools: `APP=ff RES=1280x1024 tools/sync.sh [2]`, `tools/ff-shots.sh DIR`, `tools/ff-more.sh DIR [names]`, `tools/ff-win.sh DIR TAG`. The test driver turns safe browsing off in the sandbox only.
