"use strict";
/* Everything is done by the dialog underneath: this page only shows its state and passes the choice on. */
const W = window.parent, D = W.document, $ = id => document.getElementById(id), d = id => D.getElementById(id), dlg = d("unknownContentType");
const accept = dlg.getButton("accept"), only = d("normalBox").collapsed, noApp = d("defaultHandler").hidden;
$("name").textContent = d("location").getAttribute("value") || d("location").value || D.title;
const canOpen = !only && !d("open").disabled;
$("open").disabled = !canOpen;
$(canOpen && !d("save").selected ? "open" : "save").checked = true;
$("ask").disabled = only || d("rememberChoice").hidden; $("ask").checked = only || !d("rememberChoice").checked;
const state = () => { $("ok").disabled = accept.disabled; };     // Thunderbird keeps OK off for a moment, against a surprise click
new W.MutationObserver(state).observe(accept, { attributes: true }); setInterval(state, 200); state();
function pick() {
  if (only) return;
  const m = d("mode"); m.selectedItem = d($("open").checked ? "open" : "save");
  m.dispatchEvent(new W.CustomEvent("select", { bubbles: true })); m.doCommand?.(); state();
  if ($("open").checked && noApp && accept.disabled) d("chooseButton").click();
}
$("open").onchange = $("save").onchange = pick;
$("ask").onchange = () => { const c = d("rememberChoice"); if (c.checked == $("ask").checked) c.click(); };
for (const k of ["keydown", "keyup"]) addEventListener(k, e => W.dispatchEvent(new W.KeyboardEvent(k, { key: e.key })), true);     // a held key renews the wait
const ok = () => { if (!accept.disabled) { if (!only) d("mode").selectedItem = d($("open").checked ? "open" : "save"); accept.click(); } }, no = () => dlg.getButton("cancel").click();
$("ok").onclick = ok; $("no").onclick = no;
addEventListener("keydown", e => {
  const k = e.key.toLowerCase();
  if (e.key == "Escape") no(); else if (e.key == "Enter") { e.preventDefault(); document.activeElement == $("no") ? no() : ok(); }
  else if (!e.ctrlKey && "psw".includes(k) && k.length == 1) { const c = { p: "open", s: "save", w: "ask" }[k]; if (!$(c).disabled) { e.preventDefault(); $(c).focus(); $(c).click(); } }
});
addEventListener("load", () => $($("open").checked ? "open" : "save").focus());
