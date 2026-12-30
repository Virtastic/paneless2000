# Outlook Express half of oesweep: how to merge

1. New files: `cp -a oesweep/rootfs/usr/share/paneless/oe/. rootfs/usr/share/paneless/oe/`
2. Patches, from the project root, in this order: `for p in oesweep/patches/1[0-9]-oe-*.patch; do patch -p1 < "$p"; done`
   - `10-oe-loader` changes `apps2/rootfs/usr/share/paneless/oe/install/paneless.cfg` (the copy that ships; the same edit belongs in `oexpress/work/...` if that tree is rebuilt)
   - the others change files in `rootfs/usr/share/paneless/oe/`
3. No new package, service or build step; copy order, `perf`, `updatesafe` stay as they are.

Check after a build: Outlook Express starts with no `ERR` line in its log and "self-check passed: main window"; Tools > Options > Maintenance/Advanced and Tools > Accounts > Properties > More open windows, not tabs.
`PANELESS_OE_PLAIN=1` still gives plain Thunderbird. Tests: `APP=tb oesweep/tools/run.sh start`, then `jsf tools/tb-setup.js`, and `jsf` with `tools/tb-routes.js` (no way leads to the Account Hub), `tools/tb-callbacks.js` (settings are saved), `tools/tb-keywizard.js` (after `tb-signed.js`), `tools/tb-opens.js`.

The edited files as a whole are in `work/`; the patches give exactly these. `tools/mktree.sh` was changed in one line: edited copies in `work/` now win over the merged `rootfs/`.
Thunderbird updates: if the tab redirection or the security line in the message header fails, that part falls back to Thunderbird's own and logs an ERR line; the other parts have no fallback of their own.
