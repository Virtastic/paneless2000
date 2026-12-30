"use strict";
const SR = window.arguments[0].wrappedJSObject || window.arguments[0], $ = id => document.getElementById(id);
const STATE = { wait: [0, ""], run: [6, "Executing"], ok: [4, "Completed"], bad: [3, "Failed"], stop: [3, "Canceled"] };
const el = (t, a = {}, ...k) => { const e = document.createElement(t); for (const [n, v] of Object.entries(a)) e.setAttribute(n, v); e.append(...k); return e; };
function open(on) {
  document.body.classList.toggle("open", on);
  $("more").replaceChildren(...(on ? ["<<\u00a0", el("u", {}, "D"), "etails"] : [el("u", {}, "D"), "etails\u00a0>>"]));
  const h = on ? 367 : 125; window.resizeTo(482 + outerWidth - innerWidth, h + outerHeight - innerHeight);
}
function tab(p) { for (const t of document.querySelectorAll(".w2k-tab")) { const on = t.dataset.p == p; t.classList.toggle("selected", on); t.tabIndex = on ? 0 : -1; $(t.dataset.p).hidden = !on; } }
SR.update = () => {
  if (window.closed) return;
  const run = SR.tasks.find(t => t.state == "run");
  $("t1").textContent = SR.line1 || ""; $("t2").textContent = SR.line2 || "";
  $("avi").className = SR.running ? "run" + (SR.kind == "send" ? " send" : "") : "idle";
  $("bar").value = Math.max(0, SR.pct);                 // unknown amount = empty: a Windows 2000 progress bar has no "busy" state
  $("stop").disabled = !SR.running; void run;
  $("rows").replaceChildren(...SR.tasks.map(t => el("div", { class: "row" }, el("div", { class: "c1" }, el("i", { class: "s", style: "--n:" + STATE[t.state][0] }), el("span", {}, t.text)), el("div", { class: "c2" }, STATE[t.state][1]))));
  const sel = [...$("errs").children].findIndex(e => e.classList.contains("selected"));
  $("errs").replaceChildren(...SR.errors.map((x, i) => el("div", i == sel ? { class: "selected" } : {}, el("i", { class: "s", style: "--n:5" }), el("span", {}, x))));
  $("sum").textContent = `${SR.tasks.filter(t => t.state == "ok").length} of ${SR.tasks.length} tasks have completed successfully`;
};
SR.showErrors = () => { open(true); tab("errs"); };
$("errs").addEventListener("mousedown", e => { const r = e.target.closest("#errs > div"); for (const x of $("errs").children) x.classList.toggle("selected", x == r); });
$("hide").onclick = () => { SR.hidden = true; window.close(); }; $("stop").onclick = () => SR.stop(); $("more").onclick = () => open(!document.body.classList.contains("open"));
for (const t of document.querySelectorAll(".w2k-tab")) t.addEventListener("mousedown", () => tab(t.dataset.p));
addEventListener("keydown", e => {
  if (e.key == "Escape") { SR.running ? SR.stop() : window.close(); return; }
  const k = e.key.toLowerCase(), b = { h: "hide", s: "stop", d: "more" }[k];
  if (b && !e.ctrlKey && !$(b).disabled) { e.preventDefault(); $(b).click(); }
  if (e.target.classList?.contains("w2k-tab") && ["ArrowLeft", "ArrowRight"].includes(e.key)) { tab(e.target.dataset.p == "tasks" ? "errs" : "tasks"); document.querySelector(".w2k-tab.selected").focus(); }
});
addEventListener("load", () => {
  try { ChromeUtils.importESModule("chrome://paneless-oe/content/dialogs/caption.sys.mjs").caption(window); } catch (e) {}     // only the X in the title bar
  open(!!SR.details); SR.update(); $("hide").focus(); });
addEventListener("unload", () => { SR.details = document.body.classList.contains("open"); if (SR.win == window) { SR.win = null; SR.update = SR.showErrors = null; } });
