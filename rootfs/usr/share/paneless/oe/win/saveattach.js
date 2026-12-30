"use strict";
/* Save Attachments. The files are written by Thunderbird (AttachmentInfo.saveToFile); names from a message never choose the folder. */
const { list, OE } = window.arguments[0], $ = id => document.getElementById(id), box = $("list");
const { DownloadPaths } = ChromeUtils.importESModule("resource://gre/modules/DownloadPaths.sys.mjs");
const PREF = "paneless.oe.attachdir", home = Services.dirsvc.get("Home", Ci.nsIFile).path;
let start = Services.prefs.getStringPref(PREF, "");
if (!start) { try { start = Services.dirsvc.get("Docs", Ci.nsIFile).path; } catch (e) { start = home; } }
$("to").value = toWin(start);
let cur = 0;
const rows = list.map((a, i) => {
  const r = document.createElement("div"), img = document.createElement("img"), s = document.createElement("span");
  img.src = OE.attachIcon(a); s.textContent = OE.attachLabel(a); r.append(img, s); r.className = "selected"; box.append(r);
  r.addEventListener("mousedown", e => {
    if (e.shiftKey) rows.forEach((x, j) => x.classList.toggle("selected", j >= Math.min(cur, i) && j <= Math.max(cur, i)));
    else if (e.ctrlKey) r.classList.toggle("selected");
    else rows.forEach(x => x.classList.toggle("selected", x == r));
    if (!e.shiftKey) cur = i;
    paint();
  });
  return r;
});
const picked = () => list.filter((a, i) => rows[i].classList.contains("selected"));
function paint() { rows.forEach((r, i) => r.classList.toggle("cur", i == cur)); $("save").disabled = !picked().length; }
const all = () => { rows.forEach(r => r.classList.add("selected")); paint(); };
box.addEventListener("keydown", e => {
  const d = { ArrowDown: 1, ArrowUp: -1 }[e.key];
  if (d) { e.preventDefault(); cur = Math.max(0, Math.min(rows.length - 1, cur + d)); rows.forEach((x, j) => x.classList.toggle("selected", j == cur)); rows[cur].scrollIntoView({ block: "nearest" }); paint(); }
  else if (e.key == " ") { e.preventDefault(); rows[cur].classList.toggle("selected"); paint(); }
});
async function browse() {
  const fp = Cc["@mozilla.org/filepicker;1"].createInstance(Ci.nsIFilePicker);
  fp.init(window.browsingContext, "Browse for Folder", Ci.nsIFilePicker.modeGetFolder);
  try { if (await IOUtils.exists(toUnix($("to").value))) fp.displayDirectory = await IOUtils.getDirectory(toUnix($("to").value)); } catch (e) {}
  if (await new Promise(r => fp.open(r)) == Ci.nsIFilePicker.returnOK) $("to").value = toWin(fp.file.path);
}
async function save() {
  let dir = toUnix($("to").value);
  try {
    if (!dir.startsWith("/")) throw new Error("no full path");
    if (dir != "/") dir = dir.replace(/\/+$/, "");
    if ((await IOUtils.stat(dir)).type != "directory") throw new Error("not a folder");
  } catch (e) { OE.messageBox(window, { text: `The folder '${$("to").value}' does not exist or cannot be opened.`, icon: "error" }); $("to").focus(); return; }
  for (const a of picked()) {
    const name = DownloadPaths.sanitize(a.name || "") || "attachment", path = PathUtils.join(dir, name);
    if (await IOUtils.exists(path)) {
      const r = OE.messageBox(window, { text: `The file '${name}' already exists in this folder.\nDo you want to replace it?`, icon: "warning", buttons: ["&Yes", "&No", "Cancel"], def: 1 });
      if (r == 2 || r == -1) return;
      if (r == 1) continue;
    }
    try { await a.saveToFile(path); } catch (e) {
      OE.err("save attachment", e);
      OE.messageBox(window, { text: `The attachment '${name}' could not be saved.`, icon: "error" }); return;
    }
  }
  Services.prefs.setStringPref(PREF, dir);
  window.close();
}
$("save").onclick = save; $("cancel").onclick = () => window.close(); $("all").onclick = () => { all(); box.focus(); }; $("browse").onclick = browse;
addEventListener("keydown", e => {
  if (e.key == "Escape") window.close();
  else if (e.key == "Enter" && document.activeElement?.localName != "button") { e.preventDefault(); if (!$("save").disabled) save(); }
  else if (e.altKey) { const f = { h: () => box.focus(), s: () => $("save").click(), a: () => $("all").click(), t: () => $("to").select(), b: () => $("browse").click() }[e.key.toLowerCase()]; if (f) { e.preventDefault(); f(); } }
});
addEventListener("load", () => {
  try { ChromeUtils.importESModule("chrome://paneless-oe/content/dialogs/caption.sys.mjs").caption(window); } catch (e) {}
  resizeTo(444 + outerWidth - innerWidth, 276 + outerHeight - innerHeight); paint(); box.focus();
});
