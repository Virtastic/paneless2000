# Round 7: everything that can put a window on screen (scan-programs)

Method: complete list from the image (592 .desktop files, 423 programs linked to or scripted against GTK/Qt/X11/curses, 46 D-Bus services, 596 file types, 5 portal files), then each reachable one opened in a VM of `vm/final3.iso`. Menus, tabs and buttons of our own programs were walked one by one through the accessibility tree, so the list does not depend on clicking around.
"Dressed" = a third-party program that already has our frame, colours and names.

## 1. Findings

Tested = opened in the VM after installing the patch, unless the row says otherwise.

| Item | How reached | Like Windows 2000? | What was wrong | Sev. | State |
|---|---|---|---|---|---|
| gcr-viewer | double-click .cer .crt .p7b .pem .pfx .p12 | no | GNOME window; a .pfx only gave "Could not parse" | A | fixed 02 + 03: Certificate window (certview.py) |
| nm-connection-editor | connection Properties > Internet Protocol > Properties | no | GNOME network editor | A | fixed 02: TCP/IP Properties + Advanced (tcpip.py) |
| nm-connection-editor | Internet Options > Connections > Add, Settings | no | same | A | Add opens our wizard; the same change is already in the tree from `printnet`, my patch was dropped |
| nm-connection-editor | Wireless > Advanced | no | same | A | 08, NOT TESTED (no Wi-Fi in the VM); 802.1X profiles still use the old editor |
| GTK colour chooser | Display > Appearance > Color; Internet Options > Colors | no | modern GTK palette | A | fixed 01 |
| Error "Failed to open URI" | Explorer > View > Go To > Home Page | no | `about:home` opened as a file | A | fixed 05 |
| "Open With Other Application" | Imaging > Edit | no | stock chooser with AbiWord, Window Manager Tweaks | A | fixed 04: removed, Explorer's Open With does it |
| "Choose set wallpaper method" | Imaging > View > Set as Wallpaper | no | box naming Ristretto and Xfce | A | fixed 04; the box after it: see open |
| Xfce web manual | Imaging > Help > Contents | no | opened docs.xfce.org | A | fixed 04: removed |
| Yelp (GNOME Help) | Help > Contents in Document Viewer, zip window | no | grey GNOME window titled Help | A | fixed 13 + 03: all help: links open Windows Help |
| Registry Editor Help, About | its Help menu | no | "real Linux configuration stores" | A | fixed 06 |
| Windows Update | five messages | no | named Ubuntu | A | fixed 06; page opens, the five messages themselves not triggered |
| Parole | .xspf .wpl .smil .ram and about 30 more types | no | Xfce player instead of Media Player | A | fixed 03; .wpl and .xspf played |
| .url shortcut | double-click | no | raw text in Notepad | A | fixed 03: opens the browser |
| Audio CD | insert / open | no | Parole or Xfburn | A | fixed 03 + thunar-volman.xml; NOT TESTED with a disc |
| "Close Thunderbird" | start Outlook Express again while it still loads | no | the program's own "already running" box | A | fixed 11: second start waits (40 s at most, then as before) |
| Blueman manager | Bluetooth Devices > Options > Advanced | no | Linux manager | A | fixed 10: button removed, "Send a File..." on the device menu; tested in mock mode only (no radio) |
| Remove Shortcuts/Folders | Taskbar Properties > Advanced > Remove | no | BleachBit (as root), Bluetooth Manager, Gigolo, Hardinfo2, picom, doubles | A | fixed 09: lists what the Start menu shows |
| About Microsoft Word / Excel / PowerPoint | Help > About | no | LibreOffice logo and picture, "OS: Linux", "Ubuntu package version" | A | fixed 17: small About box with the program's name and icon; the text says that LibreOffice (real version) is behind it |
| InPrivate page | Internet Explorer > File > New > InPrivate Window | no | dark violet page with mask logo and fox picture | A | fixed 14: Firefox's own words on a plain white page; the page's second search field is hidden (the Address bar searches) |
| Import and Export | Internet Explorer > File | no | opened Firefox's whole settings page with the import box on top | A | fixed 15: the import box as a window of its own |
| Icon added to the taskbar | opening a .desktop or .theme file with its default program | no | Xfce "create launcher on the panel" | B | fixed 03: Notepad (Explorer still runs a shortcut itself) |
| Account "installer", full name Ubuntu | Users and Passwords; Computer Management > Users, Groups | no | Setup's own account on the CD; group hardinfo2 | B | fixed 12 |
| Open With list | right-click a file | partly | Fonts, Help and Search offered; stock namesakes instead of ours | B | fixed 09 |
| Theme, Mail Merge, Templates and Add-Ins | Word > Format, Tools; Add-Ins in Excel and PowerPoint | no | themes called "LibreOffice"; Mail Merge only says "Microsoft Office Base component is absent"; Add-Ins = LibreOffice's Extensions box with a link to its web site | B | fixed 16: greyed, with Excel > Help > Office on the Web (LibreOffice's web site). An .oxt file still opens the Extensions box |
| Task Manager About, Backup Help | their Help menus | no | plain box | B | fixed 06 |
| Volume Control list | Options > Properties | no | "speech-dispatcher-dummy", "espeak-ng" | B | fixed 06: "Speech" |
| Paint View Bitmap | View menu | yes | window name "paneless-mspaint" in Alt+Tab | C | fixed 07 |
| Scheduled Tasks wizard text | old paneless-cpl | no | named systemd timers | C | fixed 06, not opened |

### Open

| Item | How reached | What is wrong | Sev. | What it needs |
|---|---|---|---|---|
| nm-connection-editor for 802.1X Wi-Fi | Wireless > Advanced on a company network | GNOME editor | A | an "Authentication" page (EAP type, identity, CA certificate, password through the existing secret agent); about 300 lines; needs a real access point to test |
| "Set as wallpaper" box | Imaging > View | drawing of a flat modern monitor, "Apply to all workspaces" | B | drawn in Ristretto's code; hide the item and give Imaging our own "Set As Wallpaper" command |
| "Close Firefox" / "Close Thunderbird" | only if the program really hangs | names the program | B | text is in omni.ja; needs a rebuilt language file at image build |
| Parole | DVD or Video CD | Xfce player with our title | B | our Media Player cannot play DVD menus |
| Xfburn | open a blank CD | Linux program | B | Windows 2000 had no CD writing; not opened (no writer in the VM) |
| gcr-viewer | .crl files | GNOME window | B | a "Certificate Revocation List" window (.csr and key files now open in Notepad, not tested) |
| Toolbar Editor, Preferences | Document Viewer > Edit; Imaging > Edit | stock GTK boxes, dressed | B | a Customize Toolbar box |
| "Save as Web Page" | Word, Excel, PowerPoint > File | the box offers "Writer Indexing Export XML" (Word), "Excel 2003 XML" (Excel) or a WEBP picture (PowerPoint) first, so a normal user saves the wrong kind of file | B | I tried `.uno:SaveAs` with the HTML filter: it works but LibreOffice then labels the item "Save As..." again, so I withdrew the patch. Needs its own label in the command registry |
| Word, Excel, PowerPoint dialogs | Font, Paragraph, Page Setup, AutoCorrect, Chart, Macros, Options, Customize ... | LibreOffice layouts with side tabs, in Windows 2000 colours and controls. (The Motif-like list buttons are already fixed in the tree by `apps` 03) | B | LibreOffice's own layouts; one dialog file each |
| New... | Word, Excel, PowerPoint > File | LibreOffice's template manager with its modern design pictures, titled Templates | B | a New box with tabs like Office 2000's |
| Slide Color Scheme | PowerPoint > Format | a list of schemes, two called "LibreOffice" | B | names are in LibreOffice's code; not greyed because the function works |
| Properties side bar | PowerPoint > Slide Show > Slide Transition, Custom Animation | opens LibreOffice's side bar; it then also stays in new windows. With a fresh profile New Window has none | B | PowerPoint 2000 had boxes for these |
| Insert > Object | Excel, PowerPoint | the list says "Microsoft Office 26.2 Drawing, Formula, Chart ..." | C | names from LibreOffice's registry |
| .mif .aw .kwd | double-click | AbiWord | C | from the type list, not opened |
| Volume and network tray icons, right-click | mouse | my clicks missed them, so these two menus were not opened | - | check by hand |
| Xfce log-off box | only if a program sends the desktop window a close message (`wmctrl -c`) | stock Xfce buttons | C | no key or menu leads there: Alt+F4 opens our Shut Down box |
| LibreOffice Draw, Math | .wmf .emf .odg .vsd .pub .mml | dressed as "Microsoft Office Draw / Math", programs Office 2000 did not have | C | .wmf and .emf could open in Imaging |
| system-config-printer | Print > Find Printer | not opened | B | belongs to `printnet` |
| apt: and snap: links | a web page | AptURL / App Center; not opened | C | drop the two handlers |
| Disk Cleanup > View Files | button | opens C:\var\cache\apt\archives | C | copy of the list instead of the folder |
| HyperTerminal > Capture Text | menu | path starts with /home | C | show it through the drive names |
| .pcx | double-click | "no program associated" | C | no PCX reader in the image |

## 2. Coverage

Opened and looks like Windows 2000 (or dressed), nothing else found:

| Group | What was opened | How |
|---|---|---|
| Start menu and Run | all 31 programs | each started, screenshot |
| Menus, item by item | Notepad, Paint, WordPad, Media Player, Explorer, Document Viewer, Imaging, Sound Recorder, Volume Control, CD Player, Calculator, Solitaire, FreeCell, Minesweeper, Registry Editor, Task Manager, Backup, HyperTerminal, Computer Management, zip window (Help only) | accessibility walk |
| Tabs and buttons | Display, Internet Options, System, Keyboard, Mouse, Accessibility, Power, Regional, Date/Time, Users, Add/Remove, Sounds, Game Controllers, Scanners, Automatic Updates, Folder Options, Taskbar, Disk Cleanup, Bluetooth, Wireless, Phone and Modem, Add Hardware, Defragmenter, drive Properties, Getting Started, Search, Utility Manager | accessibility walk |
| Right-click menus | desktop, taskbar, clock, Start, Quick Launch, My Computer, My Network Places, My Documents, Recycle Bin, Internet Explorer | mouse |
| File types | txt rtf htm pdf ps ico tif svg png bmp url desktop theme sh ini inf reg py css js xml csv eml ics vcf mid mp4 wpl xspf ttf tgz cer crt p7b pem pfx mml odg emf torrent vfd img | default program |

Not reachable for a normal user (no menu, button, key or file type leads there; only a typed command): xterm, uxterm, the X11 demo programs (xeyes, xclock, xcalc, glxgears ...), 40 sgt-* games, GParted, Synaptic, BleachBit, Gigolo, Hardinfo2, menulibre, qt5ct/qt6ct, LightDM settings, Mugshot, Xfce settings dialogs, Clipman, App Finder, Baobab, GNOME Disks, Onboard Settings, HP tools, pavucontrol, Orca, WebKit MiniBrowser. All are NoDisplay or kept out of the Start menu; I checked this against the Start menu dump, the Open With list and the default file types.

Office, Internet Explorer and Outlook Express, menu item by menu item (greyed items cannot open anything):

| Program | Opened | Not opened |
|---|---|---|
| Word | all menus, about 45 windows | Web Page Preview, Send To, Print Preview |
| Excel | all menus, about 32 windows | same, and Office on the Web |
| PowerPoint | all menus, about 40 windows; needed three runs because an inserted comment stopped the walk | same, and playing a show from the Slide Show menu |
| Internet Explorer | all menus, 16 windows | Windows Update and Online Support from this menu |
| Outlook Express | main window menus, 19 windows | the message and compose windows (covered in `oesweep/SCREENS-oe.md`, not repeated); no account in the VM |

Buttons and tabs inside the Office dialogs were not walked one by one.

## 3. How the fixes were tested

| Patch | Tested in the VM | Fallback |
|---|---|---|
| 01 colours | box opens from both places, a colour picked with the mouse arrives in the preview | without our Color box the GTK one opens: tested |
| 02 TCP/IP | static address, gateway, two DNS, extra address, metric, route, DNS suffixes, back to DHCP, change of the live connection; wrong input refused with the original messages | unknown connection opens the old editor: tested |
| 02 certificate | 121 trusted roots read; good, untrusted, expired, altered, wrong-issuer, .p7b, .pfx with right, wrong and no password, junk file | file that cannot be read opens the old viewer: tested |
| 03 file types | .cer .p7b .pem .pfx .p12 .url .wpl .xspf .desktop .theme help: opened; the other types only by reading the list | n/a |
| 04 Imaging | starts, menus listed, Set as Wallpaper goes straight to the box | n/a |
| 05, 06, 07 | each window opened | n/a |
| 08 Wireless | not tested | n/a |
| 09 lists | both windows opened | if the Start menu cannot be asked, everything is listed as before: read, not run |
| 10 Bluetooth | menu and file box in mock mode; blueman-sendto accepts the arguments but had no adapter | n/a |
| 11 Outlook Express | three starts in two seconds, and a restart right after closing: one window, no box | after 40 s starts as before: read, not run |
| 12 accounts | Users window; the lists behind Computer Management | n/a |
| 13 Help | from Document Viewer, zip window and Calculator link | no such topic: start page, tested |
| 14 InPrivate page | opened from the menu and with --private-window | only a style sheet; without it Firefox's own page |
| 15 Import window | opened, list, both file boxes; a bookmarks file really imported (entry found in the browser's database). Password import and import from another browser not run | if the window cannot be opened the old command runs: tested |
| 16 greyed items | seen greyed in all three programs | n/a |
| 17 About box | all three programs, OK and Esc close it; save question still right (No closes) | module switched off: box with general text, tested |

Installation notes: `usr/lib/libreoffice/.../aboutdialog.ui` and `libpaneless-officedlg.so` in `rootfs/` belong into `officedlg/rootfs/` (the .so replaces the one there and is built from the source as patched by 17). No real screenshot of an Office 2000 About box was found, so 17 follows the About box of Internet Explorer here, not a reference.
None of 14-17 was looked at at 2x.

The layout of the white panel in the Certificate window follows the CD's dialog template and pictures; I found no screenshot of the real one to compare with.
All 17 patches apply in order to the tree of 23 December 02:05 (printnet 01-04, apps 01-03, logoff 01-04 merged). Checked again in a fresh VM with that patched tree: Display, TCP/IP, Certificate, Users, Internet Options, Help open.
