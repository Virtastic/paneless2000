"use strict";
const a = window.arguments[0]?.wrappedJSObject || window.arguments[0];
const sounds = { error: "dialog-error", warning: "dialog-warning", question: "dialog-question", info: "dialog-information" };
document.title = a.title;
const $ = id => document.getElementById(id);
if (a.icon) $("icon").src = `chrome://paneless-oe/content/skin/art/mb-${a.icon}.png`; else $("icon").remove();
if (a.icon && devicePixelRatio > 1) $("icon").src = `chrome://paneless-oe/content/skin/art/mb-${a.icon}@2.png`;
$("text").textContent = a.text;
if (a.check) { $("chk").hidden = false; const m = a.check.replace("&", ""); $("chk").querySelector("span").textContent = m; $("chk").firstElementChild.onchange = e => { a.checked = e.target.checked; }; }
const keys = {};
a.buttons.forEach((b, i) => {
  const e = document.createElement("button"), k = b.indexOf("&");
  if (k >= 0) { const u = document.createElement("u"); u.textContent = b[k + 1]; e.append(b.slice(0, k), u, b.slice(k + 2)); keys[b[k + 1].toLowerCase()] = i; } else e.textContent = b;
  if (i == a.def) e.className = "default";
  e.onclick = () => done(i);
  $("buttons").append(e);
});
function done(i) { a.result = i; window.close(); }
const btns = [...$("buttons").children];
addEventListener("keydown", e => {
  const i = btns.indexOf(document.activeElement);
  if (e.key == "Escape") {
    const c = a.buttons.findIndex(b => /^&?Cancel$/.test(b));
    if (c >= 0) done(c); else if (a.buttons.length == 1) done(0);
  } else if (e.key == "Enter") { e.preventDefault(); done(i >= 0 ? i : a.def); }
  else if (["ArrowLeft", "ArrowUp"].includes(e.key)) btns[(i + btns.length - 1) % btns.length].focus();
  else if (["ArrowRight", "ArrowDown"].includes(e.key)) btns[(i + 1) % btns.length].focus();
  else if (!e.ctrlKey && e.key.toLowerCase() in keys) done(keys[e.key.toLowerCase()]);
});
addEventListener("load", () => {
  try { ChromeUtils.importESModule("chrome://paneless-oe/content/dialogs/caption.sys.mjs").caption(window); } catch (e) {}     // only the X in the title bar
  const r = document.body.getBoundingClientRect();
  window.resizeTo(Math.ceil(r.width) + outerWidth - innerWidth, Math.ceil(r.height) + outerHeight - innerHeight);
  btns[a.def]?.focus();
});
