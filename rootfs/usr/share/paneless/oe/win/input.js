"use strict";
const a = window.arguments[0], $ = id => document.getElementById(id), k = a.text.indexOf("&");
document.title = a.title; $("v").value = a.value || "";
if (k < 0) $("l").textContent = a.text; else { const u = document.createElement("u"); u.textContent = a.text[k + 1]; $("l").append(a.text.slice(0, k), u, a.text.slice(k + 2)); }
const ok = () => { if ($("ok").disabled) return; a.result = $("v").value; window.close(); }, state = () => { $("ok").disabled = !$("v").value.trim(); };
$("v").oninput = state; $("ok").onclick = ok; $("no").onclick = () => window.close(); state();
addEventListener("keydown", e => { if (e.key == "Escape") window.close(); else if (e.key == "Enter" && document.activeElement != $("no")) { e.preventDefault(); ok(); } });
addEventListener("load", () => {
  try { ChromeUtils.importESModule("chrome://paneless-oe/content/dialogs/caption.sys.mjs").caption(window); } catch (e) {}
  resizeTo(339 + outerWidth - innerWidth, 92 + outerHeight - innerHeight); $("v").select(); $("v").focus();
});
