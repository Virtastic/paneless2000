# Outlook Express: shared contract for oexpress/ and oedialogs/

oexpress/ owns `paneless.cfg`, `userChrome.css`, the core module and the main, message and compose windows.
oedialogs/ owns every dialog. You never need to edit paneless.cfg: drop files into the folders below.
Status line at the bottom says what has been run.

## 1. Files and URLs
The whole of `/usr/share/paneless/oe/` is one chrome package:

| On disk (`rootfs/usr/share/paneless/oe/...`) | URL | Owner |
|---|---|---|
| `oe.sys.mjs` | `chrome://paneless-oe/content/oe.sys.mjs` | oexpress (core API) |
| `modules/*.sys.mjs` | `chrome://paneless-oe/content/modules/...` | both; **every file here is loaded**, in name order |
| `dialogs/*` | `chrome://paneless-oe/content/dialogs/...` | oedialogs |
| `skin/win2k.css`, `skin/ctl/*.svg` | `chrome://paneless-oe/content/skin/...` | oexpress (shared controls) |
| `chrome/oe/*.png` (`x.png`, `x@2.png`) | `chrome://paneless-oe/content/chrome/oe/...` | oexpress (art) |

Name your modules `50-*.sys.mjs` and up (mine are 10-49), e.g. `modules/50-dialogs.sys.mjs`.

## 2. A module
```js
export function init(OE) {
  // called once at start-up, before the first window. An exception here is logged and the module is skipped;
  // it never stops Thunderbird.
  OE.registerCommand("tools.options", (win, arg) => OE.openDialog(win, "options.xhtml", arg));
  // optional: run code in every chrome window/document with this address (after DOMContentLoaded)
  OE.onDocument("chrome://messenger/content/addressbook/abNewCardDialog.xhtml", (win, doc) => { });
}
```
`OE` also gives you:
- `OE.log(text)` writes to `$PANELESS_OE_DEBUG`.
- `OE.run(id, win, arg)` runs a command.
- `OE.has(id)` tells whether a command exists.
- `OE.openDialog(win, file, arg, {modal: true, resizable: false, name})` opens `dialogs/<file>` centred on `win`. The dialog
  finds its argument in `window.arguments[0]`.
- `OE.messageBox(win, {text, title, icon, buttons, def})` shows a Windows 2000 message box and waits. `icon` is
  `info|warning|question|error`. `buttons` is a list such as `["&Yes", "&No"]`. It returns the button's index, -1 for close.
- `OE.S` is a lazy getter object: `OE.S.MailServices`, `OE.S.MailUtils`, `OE.S.Services`.

## 3. Menus: how items reach your dialogs
My menu bars are built from the original msoeres.dll menus. Each item runs a command id. If nobody registered the id, the
item falls back to Thunderbird's own function (or is greyed), so your dialogs can arrive one at a time. Register these:

| id | OE menu item | `arg` |
|---|---|---|
| `tools.accounts` | Tools > Accounts... (Internet Accounts) | - |
| `account.new` | the Internet Connection Wizard; also when New Mail finds no account | `{type: "mail"}` |
| `tools.options` | Tools > Options... | - |
| `tools.addressbook` | Tools > Address Book..., Addresses button | - |
| `contact.new` | File > New > Contact..., Contacts pane | - |
| `contact.properties` | double-click in the Contacts pane | `{card}` |
| `tools.addsender` | Add Sender to Address Book | `{hdr}` |
| `rules.mail`, `rules.news`, `rules.junk`, `rules.blocked` | Tools > Message Rules > ... | - |
| `rules.frommessage` | Message > Create Rule From Message... | `{hdr}` |
| `message.blocksender` | Message > Block Sender... | `{hdr}` |
| `find.message` | Edit > Find > Message..., Find button | `{folder}` |
| `find.infolder` | Edit > Find > Message in this Folder... | `{folder}` |
| `find.people` | Edit > Find > People... | - |
| `find.text` | Text in this Message... | `{browser}` |
| `view.columns` | View > Columns... | `{about3Pane}` |
| `view.layout` | View > Layout... | - |
| `view.customize`, `view.define` | View > Current View > ... | `{about3Pane}` |
| `folder.new`, `folder.properties` | File > Folder > New..., Properties | `{folder}` |
| `folder.choose` | Move / Copy to Folder...: **return** the chosen nsIMsgFolder or null | `{title, text, folder}` |
| `folder.imap` | Tools > IMAP Folders... (Show/Hide IMAP Folders) | `{server}` |
| `message.properties` | File > Properties (General and Details tabs) | `{hdr}` |
| `compose.recipients` | Select Recipients, the To:/Cc:/Bcc: buttons | `{field}`; call `win.OEaddRecipients({to, cc, bcc})` with arrays of strings |
| `compose.link`, `compose.sound`, `compose.background` | Insert > Hyperlink..., Format > Background | - |
| `identity.switch`, `identity.manage`, `identity.new` | File > Identities | - |
| `file.import.*`, `file.export.*` | `addressbook`, `otheraddressbook`, `messages`, `mailaccount`, `newsaccount` | - |
| `help.about` | Help > About Microsoft Outlook Express | - |

A command handler may return a value. Handlers run in the window that owns the menu (`win` = messenger, message or compose window).
I own: the Send and Receive progress window, message boxes, splash, Save Attachments, blocked-pictures line.

## 4. Look: `skin/win2k.css`
```xml
<?xml version="1.0" encoding="UTF-8"?>
<?xml-stylesheet href="chrome://paneless-oe/content/skin/win2k.css"?>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:xul="http://www.mozilla.org/keymaster/gatekeeper/there.is.only.xul"
      class="w2k" style="width:404px;height:448px"> <head><title>Options</title></head> <body> ... </body> </html>
```
Everything is scoped to `:root.w2k`. Classes:
- Push button: `<button class="default">OK</button>`, 75x23. Mark the default one with `default`. Underlined letter: `<u>A</u>pply`.
- Text field: `<input type="text"/>`, `<textarea>`. Read-only and disabled ones turn grey.
- Check box and radio button: `<label class="w2k-check"><input type="checkbox"/><span>Te<u>x</u>t</span></label>`.
- Group box: `<fieldset><legend>Name</legend>...</fieldset>`.
- Tabs: `<div class="w2k-tabs"><div class="w2k-tab selected" tabindex="0">General</div>...</div><div class="w2k-tabpage">...</div>`.
- List box: `<div class="w2k-list" tabindex="0"><div class="w2k-item selected">...</div></div>`; with columns: `<table class="w2k-report">`.
- Combo box: XUL `<menulist>` (preferred) or `<select>`, 21px high.
- Lines: `<hr class="w2k-line"/>`, `.w2k-vline`. Progress: `<progress>`. Button row: `.w2k-buttons`.
- Colours: `--face --hilite --shadow --dkshadow --window --sel --seltext --gray`. Font: `--font` ("PANELESS Tahoma 11" = Tahoma 8 pt;
  the number is pixels). Bold works. Never set a font size other than 11px for dialog text.
- Dialog units: `left: calc(7 * var(--dx)); top: calc(7 * var(--dy))` (1.5 and 1.625 px). Round to whole pixels: `round(1px * ..., 1px)`.

**Exact layouts and wording:** the real templates are in `whatsthis/src/iso/win2k-full.iso`, `I386/MSOERES.DL_` (dialogs, menus,
strings), `MSOEACCT.DL_`, `WAB32RES.DL_`, `INETRES.DL_`. `oexpress/tools/peres.py` lists them as text
(`oexpress/res/msoeres-dialogs.txt`, `-menus.json`, `-strings.txt`). Never ship the DLLs or these dumps.

## 5. Rules that keep mail safe
- Fail safe: catch errors in handlers and call Thunderbird's own dialog as the fallback.
- No own password box for mail accounts: use Thunderbird's OAuth2 window for Gmail, and its login manager for other servers.
- The core checks each window after start (section "Self-check" in INTEGRATION.md) and drops to Thunderbird's plain look if
  something it needs is missing. Do not depend on `userChrome.css` for a dialog: link `win2k.css` yourself.

## 6. Added since the first version
- **The package handle.** `registerChrome()` returns a handle; when it is garbage-collected, `chrome://paneless-oe/` disappears. `paneless.cfg` hands it to
  `OE.start`, which keeps it. Never register the package a second time.
- `OE.registerCommand(id, fn, enabled, o)`: `enabled(win)` greys the item; `o` = `{checked(win), label(win), hidden(win)}`. A later registration replaces
  an earlier one: `12-fallback` has stand-ins for all of yours. `OE.alias(newName, id)` keeps the old one.
- `OE.enabled(id, win)`, `OE.checked(id, win)`, `OE.state(id, "label"|"hidden"|"checked", win)`.
- `OE.onEarly(uri, fn)` (root element only), `OE.onDocument`, `OE.onLoad`, `OE.sheet(uri, file)`, `OE.check(uri, test)` (self-check), `OE.onPlain(fn)` (undo).
- `OE.input(win, {title, text, value})` returns the text or undefined. `OE.prompt(win, text)` writes in the status bar (null = clear).
- `OE.newAccount(win, type)` runs `account.new`; `OE.accountItems()` = menu items for Send and Receive; `OE.flushOutbox()` sends what is in the Outbox;
  `OE.sendReceive` = the state of the current run.
- `chrome://paneless-oe/content/oe-ui.sys.mjs` has menus and toolbars (`UI.open` = context menu), `oe-ctx.sys.mjs` finds the folder and messages of any window.
- Compose window: `win.OEaddRecipients({to, cc, bcc})`, `win.OEgetRecipients()`. The `address.*` commands get `{name, email}`.
- `win/paths.js`: `toWin(path)` and `toUnix(text)` for "C:\\Documents and Settings\\..." fields.
- Underlined letters are hidden until Alt is pressed (attribute `oe-keys` on the root element). Scroll bars, menus and Thunderbird's own dialogs are styled
  globally (`skin/menus.css`, `skin/tbdialog.css`): do not style them again.
- Pref `paneless.oe.sameFormat` (default true): "Reply to messages using the format in which they were sent". Options > Send can use it.

## Status
Finished on this side. Loader, menus, commands and message boxes run in the harness together with `oedialogs/rootfs`.
