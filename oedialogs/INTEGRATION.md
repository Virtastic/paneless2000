# oedialogs/: the Outlook Express dialogs

Every dialog around the main, message and compose windows of oexpress/. Thunderbird does the work; these are its windows.
Texts, sizes and positions come from the templates in the Windows 2000 CD's own DLLs. No DLL is shipped.

## Merge
1. Merge oexpress/ first (it owns `paneless.cfg`, the loader and the message box).
2. `cp -a oedialogs/rootfs/. rootfs/` (only new files, all under `/usr/share/paneless/oe/`). No patches, nothing in chroot-setup.sh.
3. Keep it before `perf/` and `updatesafe/`, like every step that adds files.

### Pieces: to leave one out, do not copy its one module file
| `modules/` file | What it brings | Without it |
|---|---|---|
| `50-dialogs.sys.mjs` | account wizard (mail, news, directory), Internet Accounts, account Properties, sign-in window frame, all routes to a new account | **required by the others** |
| `52-folders.sys.mjs` | New Folder, Move/Copy, folder and message Properties, IMAP folders, newsgroups | Thunderbird's windows |
| `54-rules.sys.mjs` | Message Rules, Blocked Senders, Create Rule From Message | Thunderbird's filter list |
| `55-options.sys.mjs` | Tools > Options and its sub-dialogs | Thunderbird's settings tab |
| `60-addressbook.sys.mjs` | Address Book window, contacts, groups, Find People, Select Recipients, import/export, provider contacts | Thunderbird's address book tab; the wizard hides its contacts check box |
| `65-more.sys.mjs` | Find Message, Find text, Columns, Layout, About | Thunderbird's windows; Columns and Layout greyed |
| `70-identities.sys.mjs` | Switch, Add and Manage Identities | the three commands stay greyed |
| `72-messages.sys.mjs` | Import Messages wizard, Export Messages | Thunderbird's Import and Export tabs |

Leave `dialogs/` complete: the pieces share code. Tested: only 50 present, and each optional piece left out on its own (`tools/run-pieces.sh`; 72 by hand).

## Gmail and other sign-ins
- gmail.com, googlemail.com: Thunderbird's own settings (imap.gmail.com 993, smtp.gmail.com 465, OAuth2). The server page fills itself in, the
  password page is skipped. We never ask for, see or store a Google password; client details and scopes are untouched.
- The sign-in opens in the default browser (Firefox as IE5), which is Thunderbird's default. The in-window route still works and is framed as an IE
  window with address and padlock visible.
- Accounts without OAuth2: encrypted by default, a plain warning before an unencrypted connection, the password goes only to Thunderbird's store.
- If the wizard does not load, Thunderbird's own account setup opens; if the account cannot be created, the wizard offers it.
- "Also use my Google contacts" is off until ticked; Tools > Synchronize Now in the Address Book offers it later.

## Tested, in the harness only (`tools/run.sh`: Xvfb, marco, the image's userland, mock servers on 127.0.0.1)
Never in a VM, never in a built ISO.
- **Wizard:** IMAP and POP3 against mock servers, OAuth2 against a mock provider, wrong password, unencrypted warning, unreachable server, Cancel
  while it works, first start then Cancel. News wizard. Every route to a new account opens it.
- **Google:** a made-up gmail.com address gets the right servers, and Google's page opens in both routes. Nothing was typed there.
- **Browser route:** the local return address is accepted by the image's Firefox; closing the browser and pressing Cancel gives a usable wizard.
- **Address Book:** 20 + 17 checks: contacts, duplicates, groups, find, CSV round trip, To/Cc/Bcc into a real message. Provider contacts with a mock CardDAV server.
- **Options:** ten tabs write and read back the real settings; 10 checks on sub-dialogs. **Rules:** made with the mouse and applied; Create Rule From
  Message, Block Sender (menu, and the menu of a name); on newly delivered IMAP mail a rule moved, a rule marked as read, blocked mail went to Deleted Items.
- **Find Message, Columns, Layout, Find text**; folder and message dialogs, IMAP and newsgroup lists.
- **Address Book import/export** through its dialogs: CSV, LDIF and vCard written and read back unchanged (file dialogs replaced by a stand-in).
- **Message import/export:** 27 checks: mbox (also 5.6 MB messages, 8-bit text, "From " lines, read/flagged/answered marks, subfolders), *.eml, empty and *.dbx
  folders, Cancel, a read-only target; 22 messages exported and read back. Nothing is overwritten; nothing imported lands in the Outbox (it would be sent).
- **Wizard failure:** both cases above end in Thunderbird's own setup.
- **Identities:** 15 checks, and one full switch with the mouse: an unsaved message asks first, Cancel keeps everything, No starts the other identity.
- **Scale 2:** wizard, Accounts, Options, Rules, Address Book, contact, Find People, Find Message, Move, About, Manage Identities, Import and
  Export are crisp. The rest was not looked at.

## Not tested
- **A real Gmail sign-in**, real Google contacts, and any real mail provider.
- Google Workspace domains (found through Thunderbird's lookup), Outlook.com and Yahoo beyond choosing their settings.
- Body search against a real server (the mock answers every search with all messages).
- Directory service wizard and search, bad certificates, drag and drop, News rules on real articles, Local File Clean Up actions, "Go to" in Newsgroups.
- The real file and folder dialogs (filedlg/) behind Browse, Import and Export: the harness has no portal.
- Files from a real Eudora, Netscape or another Thunderbird: only files made for the test. Eudora keeps attachments outside its mail files; they are not imported.

## Not done
- Import of mail and news account settings opens Thunderbird's own Import tab. *.dbx files of a real Outlook Express cannot be read; the wizard says how to
  bring the mail over as *.eml.
- The print dialog is not ours: printing uses what oexpress/ and filedlg/ provide. The password prompt ("Logon") is oexpress/ `18-tbdialogs`.
- Customize Toolbar, Current View > Customize and Define Views stay greyed.

## Cannot match, or differs on purpose
- marco draws a 4 px frame on dialogs (real: 3 px). Options, Layout and account Properties lack the small caption icon.
- An extra "Advanced..." or "More..." button in Options, Rules and account Properties opens Thunderbird's full settings, so nothing is lost.
- Greyed because Thunderbird has no equivalent: Dial, Internet Call, Profile, WAB export, Outlook Bar, Views Bar, Info Pane, sending as plain text per
  contact, some rule conditions, address fields of a group, Address Book printing, passwords for identities.
- Advanced Security Settings shows what Thunderbird always does; the choices are greyed.
- "Remove" for an identity takes it off the list and leaves its folder on disk. "Use this identity when starting" is always on.
- The import wizard has no picture in its header: none was found on the CD. Its list names what can really be read, plus Thunderbird's own import.
- "Shared Contacts" is per identity, not shared.
- Date fields in Find Message have no drop-down calendar, and the dates are inclusive.
- About shows Outlook Express 5.00.3700.1000; the list below it shows the real Thunderbird, Gecko and NSS versions.
- After a browser sign-in the browser shows Thunderbird's own "all set" page.
- For oexpress/: File > Exit with an unsent message was not checked; when a script (not a click) starts the switch, the save question opens behind the main window.
- `rules.junk` (Tools > Message Rules > Junk Mail) stays greyed: no dialog was made for it.
- The dialogs show no underlined letters until Alt is pressed (Windows 2000 default); many reference pictures show them.

## Pictures
`compare-*.png` (31): ours beside the real one; rebuild with `tools/compare-all.sh`. Sources, and the dialogs without any picture, are in
`refs/SOURCES.txt`. Several references are OE 4 or OE 6, or drawn smaller than real size; the labels say so.
