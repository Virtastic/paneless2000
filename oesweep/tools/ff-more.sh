#!/bin/bash
# dialogs, questions, panels and pages of Internet Explorer: ff-more.sh <outdir> [only these names...]
FD="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; O=$1; shift; ONLY=" $* "; mkdir -p "$O"; export APP=ff; R="$FD/tools/run.sh"
want() { [ "$ONLY" = "  " ] || [[ "$ONLY" == *" $1 "* ]]; }
js() { timeout 12 "$R" js "$1" 2>&1 | head -4; }
key() { "$R" x xdotool key --clearmodifiers "$@"; }
reset() { js 'const all = [...Services.wm.getEnumerator("navigator:browser")]; for (const w of wins()) if (w != all[0] && !/hiddenWindow/.test(w.location.href)) try { w.close(); } catch (e) {} const m = all[0]; try { m.gBrowser.getTabDialogBox(m.gBrowser.selectedBrowser).abortAllDialogs(); m.gDialogBox?.dialog?.close?.(); } catch (e) {} for (const n of m.document.querySelectorAll("panel, menupopup")) try { n.hidePopup?.(); } catch (e) {} m.focus(); m.moveTo(20,10); m.resizeTo(800,600); await nav("about:blank", m);'; }
# one surface: name, code that opens it, seconds to wait
one() { want $1 || return; reset; js "$2"; sleep ${3:-1}; "$R" shot "$O/$1.png"; [ -n "$STAY" ] || key Escape; sleep 0.2; }
L() { echo "win.setTimeout(() => nav('$1'), 0)"; }
[ -n "$TRUST" ] || js 'const t = await IOUtils.readUTF8("/media/certs/ca.pem"); Cc["@mozilla.org/security/x509certdb;1"].getService(Ci.nsIX509CertDB).addCertFromBase64(t.replace(/-----[^-]+-----|\s/g, ""), "C,,");'
one q-alert "$(L 'http://example.com/js?alert')" 1.6; one q-confirm "$(L 'http://example.com/js?confirm')" 1.6; one q-prompt "$(L 'http://example.com/js?prompt')" 1.6
one q-long "$(L 'http://example.com/js?long')" 1.6; one q-auth "$(L 'http://example.com/auth')" 1.6
one q-geo "$(L 'https://example.com/perm?geo')" 2; one q-cam "$(L 'https://example.com/perm?cam')" 2; one q-note "$(L 'https://example.com/perm?note')" 2
one q-popup "$(L 'http://example.com/js?pop')" 1.8
one q-download "$(L 'http://example.com/file.zip')" 1.8; one q-exe "$(L 'http://example.com/setup.exe')" 1.8
one p-addfav 'await nav("http://example.com/two"); win.setTimeout(() => win.document.getElementById("Browser:AddBookmarkAs").doCommand(), 0)' 1.2
one w-organize 'win.PlacesCommandHook.showPlacesOrganizer("BookmarksMenu")' 1.8
one w-pageinfo 'await nav("http://example.com/two"); win.setTimeout(() => win.document.getElementById("View:PageInfo").doCommand(), 0)' 1.6
one w-about 'win.setTimeout(() => win.openAboutDialog(), 0)' 1.6
one w-source 'await nav("http://example.com/two"); win.setTimeout(() => win.document.getElementById("View:PageSource").doCommand(), 0)' 1.8
one w-print 'await nav("http://example.com/two"); win.setTimeout(() => win.document.getElementById("cmd_print").doCommand(), 0)' 2.5
one w-find 'await nav("http://example.com/"); win.dispatchEvent(new win.KeyboardEvent("keydown", { key: "f", ctrlKey: true, bubbles: true }))' 1.2
one w-open 'win.dispatchEvent(new win.KeyboardEvent("keydown", { key: "o", ctrlKey: true, bubbles: true }))' 1.2
for u in preferences addons support config logins downloads certificate license; do one a-$u "$(L about:$u)" 1.8; done
one a-pdf "$(L http://example.com/doc.pdf)" 2.5
one q-password 'Services.prefs.setBoolPref("signon.rememberSignons", true); await nav("https://example.com/login"); const b = win.gBrowser.selectedBrowser; b.messageManager.loadFrameScript("data:,(" + encodeURIComponent("function(){ const d = content.document; d.getElementById(\"u\").setUserInput(\"me\"); d.getElementById(\"p\").setUserInput(\"abc123x\"); content.setTimeout(() => d.getElementById(\"s\").click(), 300); }") + ")()", false)' 2.5
one q-unload 'await nav("http://example.com/unload"); const b = win.gBrowser.selectedBrowser; b.messageManager.loadFrameScript("data:,(" + encodeURIComponent("function(){ content.document.getElementById(\"i\").setUserInput(\"x\"); }") + ")()", false); await sleep(300); '"$(L 'http://example.com/two')" 1.8
one p-urlbar 'win.gURLBar.focus(); win.gURLBar.search("exam")' 1.2
one p-lock-secure 'await nav("https://example.com/two"); win.setTimeout(() => win.document.getElementById("paneless-padlock").doCommand(), 0)' 1.5
one p-lock-idle 'await nav("https://example.com/two"); await sleep(300)' 0.6
one p-lock-http 'await nav("http://example.com/two"); win.setTimeout(() => win.document.getElementById("paneless-padlock").doCommand(), 0)' 1.5
one b-favorites 'await nav("http://example.com/"); (win.SidebarController || win.SidebarUI).show("viewBookmarksSidebar")' 1.5; js '(win.SidebarController || win.SidebarUI).hide()'
one b-history 'await nav("http://example.com/"); (win.SidebarController || win.SidebarUI).show("viewHistorySidebar")' 1.5; js '(win.SidebarController || win.SidebarUI).hide()'
one e-dns "$(L http://nosuch.invalid/)" 1.8; one e-refused "$(L http://127.0.0.1:81/)" 1.8; one e-cert "$(L https://mail.badcert.example/)" 1.8; one e-file "$(L file:///nothing/here)" 1.5
