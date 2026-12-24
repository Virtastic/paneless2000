// creates the test account (mock server) and opens its Inbox
const { MailServices } = ChromeUtils.importESModule("resource:///modules/MailServices.sys.mjs");
const am = MailServices.accounts;
if (!am.findServer("alex@example.com", "127.0.0.1", "imap")) {
  const s = am.createIncomingServer("alex@example.com", "127.0.0.1", "imap");
  s.port = 1143; s.socketType = 0; s.authMethod = 3; s.prettyName = args[0] || "imap.example.com"; s.valid = true;
  s.password = "test-password"; s.QueryInterface(Ci.nsIImapIncomingServer); s.loginAtStartUp = true; s.doBiff = true;
  s.usingSubscription = false; s.setBoolValue("allows_specialfolders_usage", true);
  const li = Cc["@mozilla.org/login-manager/loginInfo;1"].createInstance(Ci.nsILoginInfo);
  li.init("imap://127.0.0.1", null, "imap://127.0.0.1", "alex@example.com", "test-password", "", "");
  try { await Services.logins.addLoginAsync(li); } catch (e) {}
  const o = MailServices.outgoingServer.createServer("smtp"); o.QueryInterface(Ci.nsISmtpServer);
  o.hostname = "127.0.0.1"; o.port = 1025; o.socketType = 0; o.authMethod = 1; o.username = ""; o.description = "smtp.example.com";
  MailServices.outgoingServer.defaultServer = o;
  const i = am.createIdentity(); i.fullName = "Alex Morgan"; i.email = "alex@example.com"; i.smtpServerKey = o.key; i.valid = true;
  const a = am.createAccount(); a.incomingServer = s; a.addIdentity(i); am.defaultAccount = a;
  s.performBiff(null);
}
await sleep(2500);
for (let i = 0; i < 40 && !win.gTabmail?.currentAbout3Pane?.folderTree?.rows?.length; i++) await sleep(250);
const a3 = win.gTabmail.currentAbout3Pane, srv = am.findServer("alex@example.com", "127.0.0.1", "imap");
const inbox = srv.rootFolder.getFolderWithFlags(Ci.nsMsgFolderFlags.Inbox);
a3.displayFolder(inbox.URI);
await sleep(1500);
if (args[1] !== "nosel") { a3.threadTree.selectedIndex = Number(args[1] || 2); await sleep(1500); }
return a3.gFolder?.URI + " " + srv.rootFolder.descendants.map(f => f.prettyPath || f.name).join(", ");
