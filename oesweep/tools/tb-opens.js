// three windows opened by their own buttons: advanced server settings, remove account, new filter rule
const out = [], find = re => wins().find(w => re.test(w.location.href)), until = async (f, n = 40) => { for (let i = 0; i < n; i++) { const v = f(); if (v) return v; await sleep(150); } return null; };
win.MsgAccountManager(null); const ac = await until(() => wins().find(w => w.oePage)); await until(() => ac.document.getElementById("page").contentDocument?.querySelector("#accounttree .name")); await sleep(1500);
const a = ac.document.getElementById("page").contentWindow, row = t => [...a.document.querySelectorAll("#accounttree .name")].find(e => t.test(e.textContent)).click();
row(/^Server Settings/); await sleep(1500); const f = a.document.getElementById("contentFrame").contentDocument; [...f.querySelectorAll("button")].find(b => /Advanced/.test(b.label || b.textContent)).click();
let w = await until(() => find(/am-server-advanced/)); out.push((w ? "PASS" : "FAIL") + " advanced server settings"); await sleep(500); w?.document.querySelector("dialog").getButton("cancel").click(); await sleep(500);
row(/^Example Mail/); await sleep(1200); a.document.getElementById("contentFrame").contentDocument.getElementById("deleteAccount").click();
w = await until(() => find(/removeAccount/)); out.push((w ? "PASS" : "FAIL") + " remove account"); await sleep(500); w?.document.querySelector("dialog").getButton("cancel").click(); await sleep(400); ac.close();
win.MsgFilters(); w = await until(() => find(/FilterListDialog/)); await sleep(1000); w.setTimeout(() => w.document.getElementById("newButton").click(), 0); const e = await until(() => find(/FilterEditor/)); out.push((e ? "PASS" : "FAIL") + " new filter rule"); await sleep(600); e?.close(); await sleep(300); w.close();
return out.join("\n");
