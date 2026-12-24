// every way to Thunderbird's account pages must end in our wizard (or nothing), never in the blue Account Hub. Each from a clean state.
const hub = () => { const d = win.document; const e = d.querySelector("account-hub-container, .account-hub-dialog, account-hub-email, #accountHubModal"); return !!d.querySelector("dialog[open].account-hub-dialog, #accountHubDialog[open]") || !!(e && e.getClientRects().length && e.getBoundingClientRect().width > 40); };
const tabs = () => win.document.getElementById("tabmail").tabInfo.length;
const tests = {
  "openAccountHub()": () => win.openAccountHub(), 'openAccountHub("MAIL")': () => win.openAccountHub("MAIL"), 'openAccountHub("ADDRESS_BOOK")': () => win.openAccountHub("ADDRESS_BOOK"), 'openAccountHub("CALENDAR")': () => win.openAccountHub("CALENDAR"),
  "openAccountSetup": () => win.openAccountSetup?.(), "openAccountSetupTab": () => win.openAccountSetupTab?.(), "openAccountProvisionerTab": () => win.openAccountProvisionerTab?.(), "openNewsgroupAccountWizard": () => win.openNewsgroupAccountWizard?.(),
  "tab about:accounthub": () => win.openContentTab("about:accounthub"), "tab about:accountsetup": () => win.openContentTab("about:accountsetup"), "tab about:accountprovisioner": () => win.openContentTab("about:accountprovisioner"),
  "tab accountHub.xhtml": () => win.document.getElementById("tabmail").openTab("contentTab", { url: "about:accounthub" }),
  "File > New > account (cmd)": () => win.document.getElementById("menu_newAccount")?.doCommand?.() ?? win.document.getElementById("newMailAccountMenuItem")?.doCommand(),
  "AddMailAccount": () => win.AddMailAccount?.(), "New Mail": () => win.MsgNewMessage(null),
  "Import": () => win.toImport(), "Calendar": () => win.toCalendar?.(), "Chat": () => win.openChatTab?.() ?? win.showChatTab?.(), "Address Book": () => win.toAddressBook(), "Gloda": () => win.document.getElementById("tabmail").openTab("glodaFacet", {}),
  "AddFeedAccount (last: it blocks)": () => win.AddFeedAccount?.(),
};
const out = [];
for (const [n, f] of Object.entries(tests)) {
  await closeAll(); await sleep(250); const before = tabs(); let e = ""; win.setTimeout(() => { try { f(); } catch (x) { e = String(x); } }, 0); await sleep(1300);
  const w = wins().filter(x => x != win).map(x => x.location.href.split("/").slice(-2).join("/") + "|" + x.document.title);
  out.push((hub() || tabs() != before ? "MODERN " : "ok     ") + n + " -> " + (w.join(" ; ") || "nothing") + (e && " " + e));
}
await closeAll(); return out.join("\n");
