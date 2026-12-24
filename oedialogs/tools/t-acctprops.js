// drives the account properties like a user and reads the result back from Thunderbird's own objects
const o = []; await closeAll(); const acc = MailServices.accounts.accounts.find(a => a.incomingServer.type == args[0]), s = acc.incomingServer, i = acc.defaultIdentity, smtp = MailServices.outgoingServer.getServerByKey(i.smtpServerKey);
const open = async () => { win.setTimeout(() => OE.run("tools.accounts", win), 0); const w = await dlg(); await sleep(300); const l = w.document.querySelector(".lv"); const row = [...w.document.querySelectorAll(".lv .row, .lv tr, .lv [role=row]")]; void row; press(w, "Properties"); await sleep(900); return dlgs().at(-1); };
let d = await open(); let p = page(d);
chg(p, 2001, "Work"); chg(p, 2030, "Example Ltd"); chg(p, 2032, "reply@example.com"); o.push(["title follows", d.document.title]);
p = await go(d, "Servers"); o.push(["password field holds stand-in only", !/test-password/.test(p.get(2006)), p.get(2006).length]);
p = await go(d, "Advanced"); const ck = p.c[2026].input; d.setTimeout(() => ck.click(), 0); let b = await box(); o.push(boxText(b)); press(b, "No"); await sleep(400); o.push(["after No: still SSL", ck.checked, p.get(2037)]);
d.setTimeout(() => ck.click(), 0); b = await box(); press(b, "Yes"); await sleep(400); o.push(["after Yes", ck.checked, p.get(2037), "defaults button on", !p.c[2038].el.disabled]);
press(d, "Use Defaults"); await sleep(200); o.push(["defaults", ck.checked, p.get(2037), p.get(2036), p.c[2038].el.disabled]);
if (args[0] == "pop3") { chg(p, 1012, true); chg(p, 1013, true); chg(p, 1014, "101"); press(d, "OK"); b = await box(); o.push(boxText(b)); press(b, "OK"); await sleep(300); chg(p, 1014, "9"); }
press(d, "Apply"); await sleep(600);
o.push({ name: s.prettyName, org: i.organization, reply: i.replyTo, sec: s.socketType, port: s.port, smtp: [smtp.socketType, smtp.port], leave: s.getBoolValue("leave_on_server"), days: s.getIntValue("num_days_to_leave_on_server") });
p = await go(d, "Servers"); chg(p, 2006, "another-test-pw"); press(d, "Settings..."); await sleep(600); const lg = dlgs().at(-1), lp = page(lg); o.push([lg.document.title, lp.get(2002), lp.get(2005)]); chg(lp, 2003, true); await sleep(100); chg(lp, 2005, "alex-out"); chg(lp, 2006, "out-test-pw"); press(lg, "OK"); await sleep(400);
press(d, "OK"); await sleep(900); const L = (await Services.logins.getAllLogins()).map(l => [l.origin, l.username, l.password.length]); o.push(["closed", d.closed, smtp.username], L);
await closeAll(); d = await open(); p = await go(d, "Servers"); chg(p, 1065, false); press(d, "OK"); await sleep(900); o.push(["Remember password off", (await Services.logins.getAllLogins()).map(l => [l.origin, l.username])]);
await closeAll(); return o;
