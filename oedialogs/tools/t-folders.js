// opens one of the folder dialogs for a picture: args[0] = command, args[1] = json argument, args[2] = tab
await closeAll(); const A = MailServices.accounts; const a = JSON.parse(args[1] || "{}"); const f = A.accounts.find(x => x.incomingServer.type == (a.type || "imap"))?.incomingServer.rootFolder;
if (a.inbox && f) a.folder = f.getFolderWithFlags(Ci.nsMsgFolderFlags.Inbox); if (a.first) a.folder = f.subFolders[0];
if (a.hdr) { const db = a.folder.msgDatabase; a.hdr = [...db.enumerateMessages()][0]; }
run(args[0], a); const w = await dlg(); await sleep(+(args[3] || 1200)); if (args[2]) { await go(w, args[2]); await sleep(300); }
return [w.document.title, w.innerWidth, w.innerHeight, w.document.body.innerText.replace(/\s+/g, " ").slice(0, 400)];
