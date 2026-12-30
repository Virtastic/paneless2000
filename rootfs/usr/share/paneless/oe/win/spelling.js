"use strict";
/* The state of Thunderbird's window in the layout of Outlook Express; every button presses the button underneath. */
const { OE } = ChromeUtils.importESModule("chrome://paneless-oe/content/oe.sys.mjs");
const W = window.parent, D = W.document, $ = id => document.getElementById(id), d = id => D.getElementById(id), box = $("list");
const ACT = ["Ignore", "IgnoreAll", "Replace", "ReplaceAll", "AddToDictionary", "CheckWord"];
let word = null, over = false, sig = "";
const items = () => [...d("SuggestedList").children].filter(c => c.localName == "richlistitem");
function select(i, tell = true) {
  [...box.children].forEach((c, j) => c.classList.toggle("selected", j == i)); box.children[i]?.scrollIntoView({ block: "nearest" });
  if (tell && items()[i] && !items()[i].disabled) { d("SuggestedList").selectedItem = items()[i]; W.SelectSuggestedWord(); $("to").value = d("ReplaceWordInput").value; }
}
function show() {
  const w = d("MisspelledWord").getAttribute("value") || "", l = items(), s = w + "|" + l.map(i => i.label).join("|");
  if (s != sig) {
    sig = s; $("word").value = w; $("to").value = d("ReplaceWordInput").value;
    box.replaceChildren(...l.map((it, i) => { const r = document.createElement("div"); r.textContent = it.label || it.textContent; if (it.disabled) r.className = "note"; else { r.onmousedown = () => select(i); r.ondblclick = () => press("Replace"); } return r; }));
    const cur = l.indexOf(d("SuggestedList").selectedItem); if (cur >= 0) select(cur, false);
    if (w && w != word) { $("to").focus(); $("to").select(); }
  }
  word = w;
  for (const id of ACT) $(id).disabled = d(id).disabled || (!w && id != "CheckWord");
}
// Thunderbird looks for the first word when the window opens, and for the next after each button
function done() {
  if (over) return; over = true;
  setTimeout(() => {
    OE.messageBox(window.browsingContext.topChromeWindow, { text: "The spelling check is complete.", icon: "info" });
    const send = d("Send"); (send && !send.hidden ? send : d("Close")).click();
  }, 0);
}
function press(id) { if ($(id).disabled) return; d("ReplaceWordInput").value = $("to").value; W.ChangeReplaceWord(); d(id).click(); setTimeout(after, 60); }
function after() { show(); if (!word) done(); }
for (const id of ACT) $(id).onclick = () => press(id);
$("to").oninput = () => { d("ReplaceWordInput").value = $("to").value; W.ChangeReplaceWord(); show(); };
$("cancel").onclick = () => {
  const send = d("Send");
  if (send && !send.hidden) {                                    // checking before sending was stopped
    const r = OE.messageBox(window.browsingContext.topChromeWindow, { text: "The spell check on this document was halted.  Do you want to send anyway?", icon: "question", buttons: ["&Yes", "&No"] });
    if (r != 0) { W.CancelSpellCheck(); W.close(); return; }
    send.click(); return;
  }
  d("Close").click();
};
$("options").onclick = () => OE.run("tools.options", OE.mainWindow?.() || Services.wm.getMostRecentWindow("mail:3pane"), { tab: "spelling" });
addEventListener("keydown", e => {
  const cur = [...box.children].findIndex(c => c.classList.contains("selected"));
  if (e.key == "Escape") $("cancel").click();
  else if (e.key == "Enter" && document.activeElement?.localName != "button") { e.preventDefault(); press("Replace"); }
  else if (document.activeElement == box && ["ArrowDown", "ArrowUp"].includes(e.key)) { e.preventDefault(); select(Math.max(0, Math.min(box.children.length - 1, cur + (e.key == "ArrowDown" ? 1 : -1)))); }
  else if (e.altKey) {
    const k = e.key.toLowerCase(), b = { i: "Ignore", g: "IgnoreAll", c: "Replace", l: "ReplaceAll", a: "AddToDictionary", s: "CheckWord", o: "options" }[k], f = { y: "word", t: "to", n: "list" }[k];
    if (b) { e.preventDefault(); $(b).click(); } else if (f) { e.preventDefault(); $(f).focus(); }
  }
});
let n = 0; const wait = setInterval(() => { if (W.gSpellChecker && d("Close") && (d("MisspelledWord").hasAttribute("value") || ++n > 40)) { clearInterval(wait); after(); setInterval(show, 300); } }, 50);
