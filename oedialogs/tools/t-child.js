// opens one sub-dialog straight from the main window: args[0] = dialog name, args[1] = json argument
for (const d of dlgs().reverse()) { d.close(); await sleep(150); }
const a = { ...JSON.parse(args[1] || "{}"), dlg: args[0], owner: win }; win.setTimeout(() => OE.openDialog(win, "chrome://paneless-oe/content/dialogs/host.xhtml", a, { modal: true, resizable: false, name: "_blank" }), 0);
for (let i = 0; i < 30 && !dlgs().length && !a.failed; i++) await sleep(100); await sleep(700); return [dlgs().map(d => [d.document.title, d.innerWidth, d.innerHeight].join(" ")), a.failed || ""];
