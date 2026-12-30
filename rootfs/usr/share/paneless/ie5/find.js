/* Find of Internet Explorer 5 over Firefox's own page search */
const w = window.arguments[0], $ = id => document.getElementById(id);
let last = "";
const l = { onFindResult(r) { if (r.result == Ci.nsITypeAheadFind.FIND_NOTFOUND) Services.prompt.alert(window, "Microsoft Internet Explorer", "Finished searching the document."); }, onMatchesCountResult() {}, onCurrentSelection() {}, onHighlightFinished() {} };
let f;
function go() {
  const t = $("t").value; if (!t) return; const b = w.gBrowser.selectedBrowser;
  if (f != b.finder) { try { f?.removeResultListener(l); } catch (e) {} f = b.finder; f.addResultListener(l); last = ""; }
  f.caseSensitive = $("c").checked; f.entireWord = $("w").checked; const key = [t, $("c").checked, $("w").checked].join("\n");
  if (key != last && !$("up").checked) f.fastFind(t, false, true); else f.findAgain(t, $("up").checked, false, true); last = key; w.gFindBar && (w.gFindBar._findField.value = t);
}
window.addEventListener("load", () => { const s = w.gFindBarInitialized && w.gFindBar._findField.value; if (s) $("t").value = s; $("go").disabled = !$("t").value; $("t").select(); $("t").focus();
  $("t").addEventListener("input", () => { $("go").disabled = !$("t").value; }); $("go").addEventListener("click", go); $("no").addEventListener("click", () => window.close());
  window.addEventListener("keydown", e => { if (e.key == "Escape") window.close(); else if (e.key == "Enter" && document.activeElement != $("no")) { e.preventDefault(); go(); } }); });
window.addEventListener("unload", () => { try { f?.removeResultListener(l); } catch (e) {} });
