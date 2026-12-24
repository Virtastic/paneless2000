// what accounts exist, and what is in the password store
const o = [];
for (const a of MailServices.accounts.accounts) { const s = a.incomingServer, i = a.defaultIdentity, sm = i && MailServices.outgoingServer.getServerByKey(i.smtpServerKey); o.push({ key: a.key, type: s.type, host: s.hostname, port: s.port, sec: s.socketType, auth: s.authMethod, user: s.username, name: s.prettyName, id: i?.fullName + " <" + i?.email + ">", smtp: sm && [sm.serverURI.spec, sm.socketType, sm.authMethod, sm.username], def: MailServices.accounts.defaultAccount?.key == a.key }); }
o.push("logins: " + (await Services.logins.getAllLogins()).map(l => l.origin + " | " + l.httpRealm + " | " + l.username + " | " + (l.password ? "***" + l.password.length : "")).join("; "));
return o;
