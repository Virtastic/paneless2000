#!/bin/bash
# rebuild patches/01 (the ment2k.cfg branch) and 02 (build.sh, chroot-setup.sh) against the current tree, before they are merged
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; W=/tmp/ment2k-scratch/dcw/pw; F=logon-browser/firefox/rootfs/usr/lib/firefox/ment2k.cfg
rm -rf $W; mkdir -p $W/a/$(dirname $F) $W/b/$(dirname $F); cp $F $W/a/$F
python3 - $F $W/b/$F <<'E'
import sys
t=open(sys.argv[1]).read(); head,rest=t.split("try {\n",1)
open(sys.argv[2],'w').write(head+'''// Another MENT2K program that runs in its own Firefox window and profile (discordwin/) has its own set-up file.
const MENT2K_APP = (globalThis.Services && Services.env.get("MENT2K_APP")) || "";
if (MENT2K_APP === "discord") {
  try {
    const f = Components.classes["@mozilla.org/file/local;1"].createInstance(Components.interfaces.nsIFile);
    f.initWithPath("/usr/lib/ment2k/discord/chrome.manifest");
    Components.manager.QueryInterface(Components.interfaces.nsIComponentRegistrar).autoRegister(f);
    Services.scriptloader.loadSubScript("chrome://ment2k-discord/content/discord-window.js", { pref: defaultPref, lock: lockPref });
  } catch (e) { Services.console.logStringMessage("discord-window.js: " + e + "\\n" + e.stack); }
} else try {
'''+rest)
E
(cd $W && diff -u a/$F b/$F | sed 's/\t20..-.*//') > discordwin/patches/01-ment2k-cfg-discord-branch.patch
patch -p1 --dry-run < discordwin/patches/01-ment2k-cfg-discord-branch.patch
python3 discordwin/tools/mkpatch02.py && patch -p1 --dry-run < discordwin/patches/02-build-stage-discordwin.patch
