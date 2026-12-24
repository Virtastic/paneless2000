// invented messages that make Thunderbird show its notices: remote pictures, a deceiving link, receipt request, invitation, junk, draft, broken signature
const root = MailServices.accounts.localFoldersServer.rootFolder; let f = root.subFolders.find(x => x.name == "Notices");
if (!f) { root.createSubfolder("Notices", null); await sleep(600); f = root.subFolders.find(x => x.name == "Notices"); }
f.QueryInterface(Ci.nsIMsgLocalMailFolder);
const head = (s, extra = "") => `From: Pat Winters <pat@example.com>\nTo: Alex Morgan <alex@example.com>\nSubject: ${s}\nDate: Tue, 19 Dec 2000 10:41:00 +0000\nMessage-ID: <${encodeURIComponent(s)}@example.com>\nMIME-Version: 1.0\n${extra}`;
const html = (s, b, x = "") => head(s, x + "Content-Type: text/html; charset=UTF-8\n") + `\n<html><body>${b}</body></html>\n`;
const all = [
  html("Remote pictures", '<p>Our new catalog</p><img src="http://pictures.example.org/a.png" width="80" height="40">'),
  html("Deceiving link", '<p>Please sign in at <a href="http://192.0.2.7/login">http://www.bank.example.com/</a></p><form action="http://192.0.2.7/x"><input name="a"><input type="submit"></form>'),
  head("Please confirm receipt", "Disposition-Notification-To: pat@example.com\nContent-Type: text/plain\n") + "\nDid you get this?\n",
  head("Invitation: Team lunch", 'Content-Type: multipart/alternative; boundary="b1"\n') + '\n--b1\nContent-Type: text/plain\n\nTeam lunch\n--b1\nContent-Type: text/calendar; method=REQUEST; charset=UTF-8\n\nBEGIN:VCALENDAR\nVERSION:2.0\nPRODID:-//Example//EN\nMETHOD:REQUEST\nBEGIN:VEVENT\nUID:lunch-1@example.com\nDTSTAMP:20001219T100000Z\nDTSTART:20301222T120000Z\nDTEND:20301222T130000Z\nSUMMARY:Team lunch\nLOCATION:Room 4\nORGANIZER;CN=Pat Winters:mailto:pat@example.com\nATTENDEE;CN=Alex;PARTSTAT=NEEDS-ACTION;RSVP=TRUE:mailto:alex@example.com\nEND:VEVENT\nEND:VCALENDAR\n--b1--\n',
  head("Signed message", 'Content-Type: multipart/signed; protocol="application/pkcs7-signature"; micalg=sha-256; boundary="b2"\n') + '\n--b2\nContent-Type: text/plain\n\nThis message has a signature.\n--b2\nContent-Type: application/pkcs7-signature; name=smime.p7s\nContent-Transfer-Encoding: base64\nContent-Disposition: attachment; filename=smime.p7s\n\nMIIBAgYJKoZIhvcNAQcCoIH0\n--b2--\n',
  head("OpenPGP message", 'Content-Type: multipart/encrypted; protocol="application/pgp-encrypted"; boundary="b3"\n') + '\n--b3\nContent-Type: application/pgp-encrypted\n\nVersion: 1\n--b3\nContent-Type: application/octet-stream; name=encrypted.asc\n\n-----BEGIN PGP MESSAGE-----\n\nhQEMAw==\n=aaaa\n-----END PGP MESSAGE-----\n--b3--\n',
  html("You have won", "<p>Click now</p>", "X-Mozilla-Status2: 00000000\n"),
];
if (!f.getTotalMessages(false)) for (const m of all) f.addMessage(m.replace(/\n/g, "\r\n"));
await sleep(500);
const three = win.document.getElementById("tabmail").currentAbout3Pane; three.displayFolder(f.URI); await sleep(1500);
for (const h of f.messages) if (h.subject == "You have won") h.setStringProperty("junkscore", "100");
return [...f.messages].map(h => h.subject).join(" | ");
