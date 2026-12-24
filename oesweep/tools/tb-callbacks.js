// the settings dialogs still do their work as windows: what is set in them arrives, Cancel leaves things alone, the page behind waits
const out = [], ok = (n, v, x = "") => out.push((v ? "PASS " : "FAIL ") + n + " " + x), pref = Services.prefs;
const find = re => wins().find(w => re.test(w.location.href)), until = async (f, n = 40) => { for (let i = 0; i < n; i++) { const v = f(); if (v) return v; await sleep(150); } return null; };
await closeAll(); win.openPreferencesTab("paneGeneral"); await sleep(1800);
const pg = find(/win\/page/), c = () => pg.document.getElementById("page").contentWindow;
ok("one window, no new tab", pg && win.document.getElementById("tabmail").tabInfo.length == 1);
// receipts: change and OK
let closed = 0; c().gSubDialog.open("chrome://messenger/content/preferences/receipts.xhtml", { closedCallback: () => closed++ }); let d = await until(() => find(/receipts/)); await sleep(700);
ok("page behind waits", pg.document.documentElement.hasAttribute("inert"));
const old = pref.getBoolPref("mail.receipt.request_return_receipt_on", false); d.document.getElementById("alwaysRequest").click(); await sleep(150); d.document.querySelector("dialog").getButton("accept").click(); await sleep(700);
ok("OK stores the setting", pref.getBoolPref("mail.receipt.request_return_receipt_on", false) == !old); ok("close call-back ran once", closed == 1, String(closed)); ok("page usable again", !pg.document.documentElement.hasAttribute("inert")); pref.setBoolPref("mail.receipt.request_return_receipt_on", old);
// attachment reminder: Cancel
closed = 0; let detail = ""; c().gSubDialog.open("chrome://messenger/content/preferences/offline.xhtml", { closingCallback: e => { closed++; detail = e.detail.button; } }); d = await until(() => find(/offline\.xhtml/)); await sleep(600); d.document.querySelector("dialog").getButton("cancel").click(); await sleep(600); ok("Cancel reported as cancel", closed == 1 && detail == "cancel", detail);
// outgoing server
win.MsgAccountManager(null); const ac = await until(() => wins().find(w => w.oePage?.key == "about:accountsettings")); await sleep(1500); const a = ac.document.getElementById("page").contentWindow;
[...a.document.querySelectorAll("#accounttree .name")].at(-1).click(); await sleep(1000); const f = a.document.getElementById("contentFrame").contentDocument; f.querySelector("#editButton").click(); d = await until(() => find(/SmtpServerEdit/)); await sleep(900);
const inp = d.document.getElementById("smtp.description") || d.document.querySelector("input[id*=escription]"); inp.value = "Changed by test"; inp.dispatchEvent(new d.Event("input", { bubbles: true })); d.document.querySelector("dialog").getButton("accept").click(); await sleep(900);
ok("outgoing server saved", MailServices.outgoingServer.servers.some(s => s.description == "Changed by test")); ok("list on the page shows it", /Changed by test/.test(f.body.textContent) || [...f.querySelectorAll("*")].some(e => /Changed by test/.test(e.getAttribute?.("value") || e.getAttribute?.("label") || "")));
// Esc, Close, reopen
pg.close(); ac.close(); await sleep(500); ok("windows close", !find(/win\/page/));
win.openPreferencesTab("panePrivacy"); await sleep(1800); const p2 = find(/win\/page/); ok("opens at the asked page", /panePrivacy/.test(p2.document.getElementById("page").contentWindow.location.hash + p2.document.getElementById("page").contentDocument.querySelector("#categories [selected=true]")?.id + p2.document.getElementById("page").contentWindow.gLastCategory?.category)); await closeAll();
return out.join("\n");
