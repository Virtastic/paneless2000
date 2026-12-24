// opens Options on page args[0] for a picture
await closeAll(); run("tools.options", { page: +(args[0] || 0) }); const w = await dlg(); await sleep(500);
return [w.innerWidth, w.innerHeight, w.document.title, [...w.document.querySelectorAll(".tabs .tab")].map(t => t.textContent).join("|")];
