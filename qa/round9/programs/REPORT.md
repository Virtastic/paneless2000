# Round 9, programs: what Windows 2000's programs do here, and what Xubuntu's programs became

MAP.tsv has the rows (area `programs` = Windows 2000 to us, area `xubuntu` = Xubuntu and laptop tasks to Windows 2000).

| Rows | works | partial | missing | greyed | impossible | n/a | untested |
| --- | --- | --- | --- | --- | --- | --- | --- |
| programs (108) | 63 | 16 | 12 | 11 | 4 | 1 | 1 |
| xubuntu (55) | 42 | 4 | 4 | 0 | 0 | 4 | 1 |

## Repaired, most useful first

| # | Before | Now |
| --- | --- | --- |
| 1 | Pictures opened in Ristretto under the name "Image Viewer" | **Imaging**, the real program's window and menus: several pages, thumbnails, marks, rubber stamps, scanning, printing |
| 2 | Internet Connection Wizard missing; a network wizard came instead | The wizard with the CD's pages. The proxy it asks for arrives in Internet Explorer; it leads to the mail account |
| 3 | Run: clipbrd gave "cannot find" | **ClipBook Viewer** with its Local ClipBook; reads and writes .clp of Windows 3.1 and NT |
| 4 | .chm .hlp .reg opened nothing useful; wscript, mshta, hh missing in Run | They work, through Wine. The first start shows the "Please wait" box, a failure shows a box |
| 5 | Y and N did nothing in the accessories' questions | They answer. Deletions still need a click or Enter |
| 6 | Accessories named files `C:\home\...` | `C:\Documents and Settings\...`, as Explorer does |
| 7 | Info tips in Accessories missing or invented | The CD's own texts; "Freecell" as on the CD |
| 8 | Minesweeper and FreeCell without their hidden keys | xyzzy, Ctrl+Shift+F10 |
| 9 | Help knew neither Imaging nor the proxy | Two new topics, one longer |

Real windows next to ours: `shots/compare-imaging.png`, `shots/compare-clipbook.png` (a Japanese Windows 2000; it corrected the inner
windows' icon, the scroll bars and the status bar). At 2x: `shots/2x-imaging-icw-clipbook.png` (taken before that correction). For the
Internet Connection Wizard **no real picture was found**; it is built from the CD's dialog templates, so its look is not verified.

## What stays open

| What | Why |
| --- | --- |
| Address Book also opens Outlook Express and, the first time, its account wizard | Both are one program underneath. A repair belongs into `oedialogs/` |
| Double click on .vcf opens the Address Book without the card; .ics opens Thunderbird's own import page | Same place |
| Registry files go to the Windows programs' registry, our Registry Editor shows the system's | Two registries; a third root in the editor could show Wine's |
| Internet Explorer: File > Page Setup missing | Can be built on Firefox's print settings; its files exist twice |
| Search > For People opens the Address Book, not the Find People box | The box exists in `oedialogs/`, it needs an entry from outside |
| WordPad: Insert Object only takes pictures; scraps, Object Packager | There is no OLE outside Wine |
| Private Character Editor | Possible with an own font writer; little use |
| FreeCell games -1 and -2 deal game 1 | Small |
| .crl opens a GNOME window; .mht, .xcf open nothing | `certview.py` would have to learn revocation lists; no program for the others |

65 kinds of files were double-clicked in a 2x machine; all but .mht reached the right program.

Not tested: a real scanner, a real printer, a phone or camera over USB, a real CD or DVD, a real mail account, a mobile modem, files
marked by the original Imaging, and any of this on a Pixelbook.

## Left out earlier, looked at again (Ubuntu 26.04 package index, 2026-12-24)

| Program | Can it be real? |
| --- | --- |
| Fax (service, queue, cover pages) | Only with a USB fax modem. `efax` (0.1 MB) or `hylafax-server` and `-client` (1.1 MB) would send. `efax-gtk` is gone from the archive |
| Phone Dialer | Only with an Internet phone account: `baresip` (small) or `twinkle` (1.6 MB) could be behind it. The Pixelbook has no phone line |
| NetMeeting | No. There is no H.323 calling program in the archive, and Microsoft's directory servers are closed |
| Chat (winchat), ClipBook sharing | No. Both need NetDDE |
| DVD Player | Only for unprotected discs. `libdvdcss2` is not in the archive; `libdvd-pkg` fetches it from outside |

## Owner decisions

1. **Camera.** Windows 2000 had no program for it, and there is none here. `guvcview` (0.1 MB) or `gnome-snapshot` (1.4 MB) would add one. Suggestion: leave it; web pages can use the camera.
2. **Fax and Phone Dialer.** Suggestion: leave both out until someone has the modem or the account.
3. **My Briefcase** (greyed under New). It could be real: pairs of folders and a list of what changed. Worth it only if you carry files on a stick.
4. **.vbs and .js** open in Notepad on a double click, where Windows ran them. This is on purpose: such files in mail were the usual way to get a virus. Suggestion: keep.

## For others

- **controlpanel**: Set Program Access and Defaults is not in the Start menu; Accessibility Wizard still missing there; your `common.py` needs patch 04.
- **consoles**: our Registry Editor and Wine's registry (above).
- **shellnet**: New > Briefcase is greyed; scraps (text dragged to the desktop) do not exist.
- **cmdline**: `iexpress`, `sysedit`, `packager` and `winchat` typed in Run still give "cannot find".
