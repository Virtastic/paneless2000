/* The box about errors in the scripts of a page. It shows what Firefox's own console got from the page; the list goes on filling while it is open. */
const $ = id => document.getElementById(id), list = window.arguments[0], KEY = "paneless.ie.script_errors"; let at = 0, more = true;
function show() { const e = list[at]; $("list").textContent = `Line:\t${e.line}\nChar:\t${e.char}\nError:\t${e.text}\nCode:\t0\nURL:\t${e.url}`; $("prev").disabled = at == 0; $("next").disabled = at >= list.length - 1; }
function details() { more = !more; for (const i of ["list", "prev", "next"]) $(i).hidden = !more; $("more").innerHTML = more ? "Hide&#160;<u>D</u>etails &lt;&lt;" : "Show&#160;<u>D</u>etails &gt;&gt;"; const h = more ? 291 : 136; document.documentElement.style.height = h + "px"; window.resizeTo(window.outerWidth, window.outerHeight - window.innerHeight + h); }
window.addEventListener("load", () => {
  $("always").checked = Services.prefs.getBoolPref(KEY, false); $("always").addEventListener("change", () => Services.prefs.setBoolPref(KEY, $("always").checked));
  $("ok").addEventListener("click", () => window.close()); $("more").addEventListener("click", details); $("prev").addEventListener("click", () => { at--; show(); }); $("next").addEventListener("click", () => { at++; show(); });
  window.addEventListener("keydown", e => { if (e.key == "Escape") window.close(); else if (e.key == "Enter" && document.activeElement.localName != "button") window.close(); }); window.setInterval(() => { $("next").disabled = at >= list.length - 1; }, 500);
  show(); $("ok").focus();
});
