# oexpress/: Outlook Express main, message and compose windows

Thunderbird ESR 153.9 does the mail; this package replaces its windows by those of Outlook Express 5 on Windows 2000. The dialogs are in `oedialogs/`.
Texts, menus and layouts come from the DLLs on the Windows 2000 CD (`msoeres.dll`, `inetres.dll`). No DLL is shipped.

## Merge
1. `cp -a oexpress/rootfs/. rootfs/` (new files only: `/usr/share/paneless/oe/`, `/usr/lib/paneless/oe-tray`).
2. `cp -a oedialogs/rootfs/. rootfs/` (no file in common with this folder).
3. Apply `oexpress/patches/` in order, from the project root, with `patch -p1`:
   - `01` `updatesafe/.../paneless-oe-update`: an update no longer leaves old text files behind.
   - `02` `apps2/.../install/paneless.cfg`: the loader. It also fixes a **fault in the current image**: the start page and folder names vanish as soon as
     Thunderbird cleans its memory, because the package handle was dropped.
   - `03` `apps2/.../oe-folder-names.sh`: Outlook Express names for folders and messages, made from the Thunderbird that is installed.
4. `chroot-setup.sh`: after `setup-outlook-express.sh`, add `chmod 755 /usr/lib/paneless/oe-tray /usr/share/paneless/oe/oe-folder-names.sh`.
5. Order: before `perf/` and `updatesafe/`. `perf/` may change the first line of `oe-tray` to its own Python start; that was not tried. `rootfs/` must be in place before `setup-outlook-express.sh` runs (it is today), because that script copies
   `/usr/share/paneless/oe/install/` into `/opt/thunderbird`.
6. The setup script takes the newest ESR. All tests here used **153.9.0esr**. If the build log shows another version, set `TB_VERSION=153.9.0esr` or run
   `tools/run.sh` with the new one first.

`apps2/rootfs/usr/share/paneless/oe/start/start.xhtml` is no longer used. The iefonts/ round 2 notes are included: flag at the far right, status panes with size
grip, sunken page edge, root item with dotted lines, Find not greyed.

### Look at first in the VM
1. Start Outlook Express with a new user: splash, main window, account wizard.
2. `Tools > Send and Receive`, New Mail, Reply, double-click on a message, an attachment, the envelope beside the clock, the new-mail sound.
3. `PANELESS_OE_PLAIN=1 thunderbird` must show plain Thunderbird.

## Safety
- Not touched: Thunderbird's own files (`omni.ja`), its password store, certificate checks, TLS, OAuth2. Checked in the last run: remote pictures blocked,
  scripts in mail off, phishing detection on.
- A picture inserted from the web stays a link and is not fetched. Insert > Hyperlink refuses `javascript:`, `data:`,
  `vbscript:`, `chrome:`, `resource:` and `about:`.
- Every message goes to the Outbox first and is sent from there, so a failed send stays in the Outbox (pref `paneless.oe.sendNow`).

### If a Thunderbird update breaks something
The skin depends on Thunderbird's internals: element ids (`mail-menubar`, `folderTree`, `threadTree`, `folderPaneSplitter`, the ids of the compose window),
functions (`commandController`, `currentAbout3Pane`, `mailContextMenu`, `paneLayout`, `MessageSendReport`, `stateListener`) and the row layout of the message list.
- **Self-check:** after each start every window is tested. If something is missing, all windows go back to plain Thunderbird while running; mail works on.
  The core watches too: a main window that is not declared healthy one minute after loading goes back as well (the module with the check may be the broken one).
- **Start guard** (`paneless.cfg` section 1, `oe.sys.mjs`; preferences `paneless.oe.guard.*`). A start is *unfinished* if it neither passed the self-check nor ended in order.
  Two unfinished starts in a row, or one failed self-check, are a *strike*. Strike 1: plain Thunderbird for one start, then ours is tried again.
  Strike 2 and more, without a healthy start in between: plain for a day or ten starts, whichever ends first, then ours is tried again. Never for good. A healthy start clears everything.
  The time is only believed if it lies after the strike: with the clock set back ours is tried at once; with a clock that stands still the ten starts end it.
- **What is no fault:** the window closed before the check (the start is taken back). An unfinished start without a crash dump, if its logon is over (power cut, restart, log off; `boot_id` and
  `XDG_SESSION_ID`) or if the next start came within 20 seconds (End Task, SIGTERM). SIGTERM ends Thunderbird without a word, so it can only be told that way: ended by SIGTERM during the start and
  opened again later, it counts as one unfinished start. At most four such excuses in a row, so a skin that takes the whole session down is still found.
- **Before release 25** two killed starts set `plainFor` = Thunderbird's build + `version`, and `version` had never changed: such an account stayed plain. The old preferences are deleted at the next start
  and `version` is `oe-4`. A new `version` or a new Thunderbird also clears the guard.
- A module or dialog that fails alone is skipped: Thunderbird's own window appears.
- Not caught: a change that leaves everything in place but moves or recolours it. Look at the windows after a new ESR *series* (next: about one year);
  updates within 153 seldom change the interface.
- Reason and state: prefs `paneless.oe.plainReason` and `paneless.oe.guard.open`, `cut`, `session`, `began`, `strikes`, `since`, `rest`, `build`. Tests: `tools/guard-tests.sh` (in a test machine).

## Tested, in the harness only
`tools/run.sh` runs the image's own files in a sandbox without network, with Xvfb, marco, and a mock IMAP/SMTP server on 127.0.0.1 (invented mail and account).
Never in a VM, never in a built ISO, never with a real account.

`PANELESS_OE_PLAIN=1` gave plain Thunderbird.

Run again at the end, on files that then changed only in which menu items are hidden, and in the check box picture of the start page: start and self-check; delete, move; reply with "----- Original Message -----"; send; save draft; sent copy arrives; all five main
menus; message window; Send and Receive window; Open Attachment Warning; Picture, Hyperlink and Paragraph Format; no error in the log.

Run during the work, on earlier builds of today:
- **Mail safety:** empty Deleted Items asks; `kill -9` with an unsent message and a draft (both kept); failed send stays in the Outbox and can be sent again;
  exit with unsent mail asks; closing an unsaved message asks.
- **Fallback:** a missing element at start (plain after two starts) and while running (plain after about 44 s, mail still worked).
- **No account:** the wizard opens; New Mail opens it too. Links of the start page.
- **Main window:** right-click menus, sort, columns, group by conversation, rename and delete a folder, preview with blocked pictures and "Click here to
  download pictures".
- **Compose:** formatting, lists, attachments, priority, spelling check, From row with two accounts, Find, plain-text reply, forward.
- **Around it:** Print and Insert Attachment open the Windows 2000 dialogs of `filedlg/`; refused password; the envelope in the image's own taskbar.
- **2x (2400x1600):** main, message, compose, and the dialogs in `shots/2x-*.png`.

## Not tested
New-mail sound (never played on this machine); the certificate warning; newsgroups; POP3 in these windows (oedialogs/ tested POP3 accounts); printing on paper;
a real Gmail account; whether "Save it to disk" in the attachment warning wrote the file (Save Attachments did); start page Alt texts.

## Pictures
| File | Compared with |
|---|---|
| `compare-start.png` | OE 5 on Windows 2000, same size: frame, bars and titles are pixel-identical; the contents differ |
| `compare-main-native.png`, `compare-main.png` | OE 5 on Windows 2000 (Japanese, same size); OE 5 in a book |
| `compare-compose.png` | OE 5 on Windows 2000 (small book picture) |
| `compare-menu-message.png`, `compare-menu-tools.png` | OE **6**. Items, order and grouping agree, without its Messenger items. From these two: items for newsgroups or IMAP are left out when no account can use them. I assume OE 5 did the same |
| `shots/window-*.png`, `shots/sheet-menus.png` | **no real picture found** for the message window, Send and Receive, attachment warning, spelling, Paragraph Format: made from the original templates |

**Picture** and **Hyperlink** come from `mshtmled.dll`, which is not on our CD copy, and I found no picture. Fields and names are written from general knowledge;
size and positions are a guess. Treat them as not verified.

## Differences that remain
- **Greyed, nothing real behind it:** stationery, Font... dialog, background sound, Combine and Decode, digital signature receipts and labels, Download
  Conversation Later, Customize Toolbar, Customize/Define Views, Junk Mail rules, Hang up when finished, Hotmail sign-up, Undo Last in Spelling, Readme.
- MSN Messenger items are left out. The Source Edit tab is not available. A plain-text message cannot be switched to HTML.
- Headers Only and New Messages Only are limited; Download Message Later downloads at once; View > Encoding is limited.
- Insert Attachment has " - <subject>" in its title (added by the engine). A missing picture shows Firefox's symbol, not the red X.
- Stop during Send and Receive closes the IMAP connection. The Outbox is tried again at start, at Send, at Send/Recv and when leaving, not by a timer.
- The font list shows the names of the Linux fonts too. The message list has no horizontal scroll bar. The X of Yes/No boxes is not greyed.
- Text typed less than one autosave interval before a crash is lost, as with any mail program.
- Windows of functions neither package covers appear as Thunderbird's own, in Windows 2000 colours.

## For others
- Hiding underlined letters until Alt is pressed works in Thunderbird with a label attribute (`UI.cues` in `oe-ui.sys.mjs`); Firefox could use the same.
- `oedialogs/tools/run.sh`, `stop`: `desc()` needs `local c`, otherwise inner processes stay behind. The old leftovers are gone.
- Rebuild the patches with `tools/mkpatches.sh` (edited copies are in `work/` and `work-other/`).
