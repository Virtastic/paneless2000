area('programs', '''
Start menu: names, order and folders of a fresh Windows 2000 Professional | Start > Programs | syssetup.inf ProfileItems | paneless-startmenu | works | H: --dump against the INF; screen in round 7 | r9: "Freecell" as on the CD, original info tips, Imaging and Internet Connection Wizard added; extra on purpose: Document Viewer, Word, Excel, PowerPoint, Discord
Start menu: Set Program Access and Defaults | Start (top) | SP3 and later | none | missing | H: --dump | needs a page in Add/Remove Programs; belongs to controlpanel
Start menu: Accessibility Wizard | Accessories > Accessibility | accwiz.exe | none | missing | H: --dump | controlpanel area builds it
Start menu: Fax, NetMeeting, Phone Dialer | Accessories > Communications | fxsocm.inf, conf, dialer.exe | none | missing | H: --dump | see their own rows
Start menu: Pinball | Accessories > Games | pinball.exe | games installer (3D Pinball decompilation needs the owner's file) | partial | H: --dump | shown after installation only
Run: names of the CD's windowed programs | Start > Run | 342 .exe on the CD | programs.txt | works | H: table compared with inv/programs.tsv | r9: added clipbrd, icwconn1, inetwiz, wscript, cscript, mshta, hh, winhlp32, fontview, mobsync, wab
Notepad: edit, find, replace, go to, wrap, font | Notepad | notepad.chm | GTK replica | works | A | 
Notepad: page setup, header and footer, print | File | notepad.chm | CUPS | works | A | 
Notepad: ANSI, Unicode, big endian, UTF-8 | Save As | notepad.chm | replica | works | A | 
Notepad: .LOG, Time/Date | Edit | notepad.chm | replica | works | A | 
Notepad: all menus as on the CD | menu bar | notepad.exe | replica | works | H: menu dump = CD resource | 
WordPad: create, open, save (RTF, text, Word) | File | wordpad.chm | replica, LibreOffice for .doc | works | A | 
WordPad: font, paragraph, tabs, bullets, date | Format, Insert | wordpad.chm | replica | works | A | no superscript or subscript
WordPad: print, preview, page setup | File | wordpad.chm | CUPS | works | A | 
WordPad: embed or link an object | Insert > Object | wordpad.chm | picture objects only | partial | A | other kinds of objects: no OLE outside Wine
WordPad: Links, Object Properties | Edit | wordpad.exe | none | greyed | A | 
WordPad: all menus as on the CD | menu bar | wordpad.exe | replica | works | H: menu dump = CD resource | 
Paint: 16 tools, colours, flip, stretch, attributes, zoom, grid | Paint | mspaint.chm | replica | works | A | 
Paint: open and save .bmp 1/4/8/24, .gif, .jpg, .png | File | mspaint.chm | replica | works | A | 
Paint: use as desktop background | File > Set As Wallpaper | mspaint.chm | xfconf | works | A | 
Paint: From Scanner or Camera | File | mspaint.exe, twain | none | n/a | H: the item is not in the CD's menu resource | Imaging scans
Paint: print, preview | File | mspaint.chm | CUPS | works | A | 
Calculator: standard, scientific, number systems, memory, digit grouping | Calculator | calc.chm | replica | works | A: 76 checks | 
Calculator: statistics box | Sta | calc.chm | replica | works | A | 
Character Map: select, copy, advanced view, search by name | Character Map | charmap.chm | replica | works | A | 
Character Map: group by, CJK by sound | Advanced view | charmap.chm | - | works | H: Arrows and Currency filter the table; search by sound not tried | 
Private Character Editor: draw characters, link to a font | Run: eudcedit | eudcedit.chm | none | missing | H: name typed in Run | possible: own font file in ~/.fonts written by a small TrueType writer; low use, mostly for Chinese and Japanese
Imaging: open, zoom, fit, pan, full screen | Imaging | imgtasks.chm | own program (Pillow), was Ristretto | works | H | r9: new program
Imaging: documents of several pages, thumbnails, go to, insert, append, delete, rotate | Page, View | imgtasks.chm | own program | works | H: multi.tif read back with Pillow | r9
Imaging: annotations (line, freehand, highlighter, rectangles, text, note, stamps) | Annotation | imgtasks.chm | own program, original TIFF tag 32932 | works | H: 8 kinds drawn, saved, read back | r9; files marked by a real Imaging were not at hand
Imaging: image stamps, text from file | Annotation | imgtasks.chm | own program | works | H: both placed, merged into a JPG and read back | r9
Imaging: new document, page size, colour, compression, resolution | File > New | imgtasks.chm | Pillow, libtiff | works | H: every colour with every compression read back | r9
Imaging: scan, preview, area, reacquire, scan options | File > Acquire Image | imgtasks.chm | SANE | works | H: with SANE's test device | r9; no real scanner; document feeder not tried
Imaging: print with its annotations, Image Options | File > Print | imgtasks.chm | GTK print, CUPS | works | r9 own machine at 2x: three pages reached a PostScript printer | r9; the box has the GTK layout
Imaging: color management | File | imgtasks.chm | none | greyed | H | r9
Imaging: send | File > Send | kodakimg.exe | xdg-email | untested | not clicked | r9
Imaging: preview by double click | Explorer | kodakprv.exe | the same program | works | H: default program asked for 30 picture types | r9: tif jpg png gif bmp pcx psd webp svg wmf emf ico and camera raw
Sound Recorder: record, play, insert, mix, delete, undo | Sound Recorder | soundrec.chm | GStreamer, PipeWire | works | A: 21 checks | 
Sound Recorder: volume, speed, echo, reverse, format | Effects, Properties | soundrec.chm | replica | works | A | 
Sound Recorder: put a sound into a document | Edit > Copy | soundrec.chm | none | partial | A | no OLE package
Volume Control: play, record, voice, mute, balance, devices | Volume Control | sndvol32.chm | PipeWire | works | AN: 27 checks | 
Volume Control: bass and treble | Advanced Controls | sndvol32.chm | none | greyed | AN | 
CD Player: play, tracks, random, intro, playlists, titles | CD Player | deluxcd.chm | GStreamer cdda | partial | AN: 30 checks with a pretend disc | no real disc tried; the Pixelbook has no drive
CD Player: download track information | Internet | deluxcd.chm | the service is gone | greyed | AN | 
DVD Player: play, chapters, menus, languages, subtitles | dvdplay | dvdplay.chm | Parole (Xfce player) | partial | R7: listed, no disc | Windows shows it only with a DVD drive; protected discs need libdvdcss, which is not in Ubuntu's archive
DVD Player: ratings password | Options | dvdplay.chm | none | missing | R7 | 
Media Player 6.4: sound and video files, playlists | Windows Media Player | mplayer2.chm | GStreamer | works | A | 
Media Player 6.4: menus as on the CD | menu bar | mplayer2.exe | replica | works | H: menu dump | 
Media Player: MIDI | open .mid | mplayer2.chm | fluidsynth (in the image) | works | H: sound measured at the sound server | 
mplay32 | Run: mplay32 | mplay32.exe | opens Media Player | partial | H: Run table | the small MCI window with its own scale is not made
Address Book: contacts, groups, folders, find, import, export, print | Address Book | wab.chm | Thunderbird address book | works | proven in oedialogs (its test scripts) | 
Address Book: open it alone | Accessories > Address Book | wab.exe | thunderbird -addressbook | partial | H | the main window of Outlook Express and its account wizard open too
Address Book: identities, directory services | Tools, File | wab.chm | LDAP books; one identity | partial | proven in oedialogs | 
Search For People | Start > Search | wab.chm | opens the Address Book | partial | H: --dump | Windows opens the Find People box
Outlook Express: menus and 19 windows | Outlook Express | msoe.chm | Thunderbird | works | R7 | no real mail account was used
Outlook Express: mail account wizard | first start | icwconn, inetcfg.dll | Thunderbird | works | H: opened | 
Internet Explorer: menus | Internet Explorer | iexplore.chm | Firefox | works | R7 | 
Internet Explorer: File > Page Setup | File | shdoclc.dll | none | missing | H: the item is not in the menu | Firefox keeps margins, header and footer in its own Print box
Internet Explorer: Source | View | shdoclc.dll | Notepad | works | H | 
Internet Explorer: Work Offline | File | shdoclc.dll | Firefox | works | H: ticked and unticked | 
Internet Explorer: Synchronize, Show Related Links, Tip of the Day | Tools, View | shdoclc.dll | none | greyed | H | 
Internet Explorer: Organize Favorites, Import and Export | Favorites, File | shdoclc.dll | Firefox | works | R7 and R7A | 
Internet Explorer: Content Advisor, Profile Assistant | Internet Options > Content | inetcpl.cpl | none | greyed | proven in inetcpl/INTEGRATION.md | says that it is not available
Internet Explorer: proxy, security zones, cache, AutoComplete | Internet Options | inetcpl.cpl | Firefox settings | works | proven in inetcpl/INTEGRATION.md | 
HyperTerminal: serial line, TCP/IP, files both ways, capture | HyperTerminal | hypertrm.chm | own program | works | AN: 32 checks | 
HyperTerminal: phone calls, wait for a call | Call | hypertrm.chm | needs a modem | impossible | AN | the Pixelbook has none
Phone Dialer: phone and Internet calls, speed dial, log | dialer | dialer.chm | none | missing | r9: Ubuntu 26.04 package index searched | could only be real with an Internet phone account (baresip, or twinkle 1.6 MB): owner decision
Fax: send, receive, queue, status, cover pages | Printers > Fax; Fax folder | fax.chm, faxcover.chm, faxqueue.chm | none | missing | r9: Ubuntu 26.04 package index searched | needs a fax modem on USB; efax (0.1 MB) or hylafax (1.1 MB): owner decision
NetMeeting: calls, video, chat, whiteboard, sharing | conf | conf.chm | none | impossible | r9: Ubuntu 26.04 package index searched | no H.323 calling program in the archive (only a module for the Asterisk exchange), Microsoft's directory servers are closed
Internet Connection Wizard: proxy, script, automatic discovery, exceptions | Communications > Internet Connection Wizard | icwconn1.exe, inetcfg.dll | Firefox settings | works | H: gone through; Firefox started and its own prefs.js read | r9: new
Internet Connection Wizard: mail account | last pages | inetcfg.dll 1200 on | Outlook Express's own wizard | partial | H: page; the wizard behind it opened by hand | r9
Internet Connection Wizard: sign up, transfer an account | first page | icwconn1.exe 103 | Microsoft's referral service is closed; modem | greyed | H | r9
Internet Connection Wizard: phone line | second page | icwconn1.exe 100 | Network Connection Wizard, only with a mobile modem | greyed | H | r9
Network and Dial-up Connections and its wizard | Communications | netshell.dll | NetworkManager | works | proven in qa/round7/printnet and shellnet | 
ClipBook Viewer: show, clear, save, open the Clipboard | Run: clipbrd | clipbrd.chm | desktop clipboard | works | H: text and picture, .clp of both kinds read back | r9: new
ClipBook Viewer: Local ClipBook, contents, thumbnails, full page | Run: clipbrd | clipbrd.chm | own pages in the user's folder | works | H | r9: new
ClipBook Viewer: share, connect, permissions, auditing, owner | File, Security | clipbrd.chm | NetDDE | greyed | H | r9
Chat | Run: winchat | winchat.chm | NetDDE | impossible | r9: Ubuntu 26.04 package index searched | nothing in Windows 2000's own protocol exists
Object Packager | Run: packager | packager.chm | OLE | missing | H: Run | a real one would need OLE in WordPad
Scraps: drag text to the desktop | drag | shscrap.dll | none | missing | not in explorer/ or deskmenu/ | 
My Briefcase: create, update files | New > Briefcase | brief.chm | none | greyed | H: New menu | possible: folder pairs and a compare list; owner decision
Synchronize | Accessories > Synchronize | mobsync.chm | Offline Files are not there | partial | H: opens, empty list | Synchronize and Setup greyed
Windows Update: scan, choose, install, history | Start > Windows Update | - | apt | works | proven in winupdate/REPORT and toolsreal | r9: opened
Help: Contents, Index, Search, Favorites, Options, Print | Start > Help | windows.chm | own viewer, own texts | works | H: index, search, options menu used | r9: topics for Imaging, ClipBook Viewer and the Connection Wizard; 45 own topics instead of the CD's 2000
Help: files of old programs (.chm, .hlp) | double click | hh.exe, winhlp32.exe | Wine | works | H and r9 own machine: calc.chm opened | r9; .hlp not tried with a real file
Solitaire: deal, options, scoring | Games | sol.chm | replica | works | A | 
FreeCell: deals, statistics, undo, options | Games | freecell.chm | replica | works | A | 
FreeCell: Ctrl+Shift+F10 | hidden key | freecell.exe strings | replica | works | H: Abort wins, counted in Statistics | r9
FreeCell: games -1 and -2 | Select Game | freecell.exe | deals game 1 | partial | H | 
Minesweeper: levels, custom, marks, times | Games | winmine.chm | replica | works | A | 
Minesweeper: xyzzy | hidden | winmine.exe | replica | works | H: exactly 10 mines found | r9
Games: menus as on the CD | menu bars | sol, freecell, winmine | replicas | works | H: menu dump = CD resources | 
Screen savers: 3D FlowerBox, Flying Objects, Maze, Pipes, Text | Display > Screen Saver | ss*.scr | own OpenGL programs | works | H: each one drawn, settings boxes of four opened | 
Screen savers: Beziers, Blank, Logon, Marquee, Mystify, Starfield | Display > Screen Saver | ss*.scr | own programs | works | H: each one drawn | 
Screen saver: Channel | Display > Screen Saver | actsaver.scr | Active Channels are gone | impossible | - | 
Windows Script Host: wscript, cscript | Run, Open With | wscript.chm | Wine | works | H: script ran, box shown, file written | r9; double click opens Notepad on purpose, as a protection against scripts from mail; wscript without a file shows nothing, Windows shows its settings
HTML applications (.hta) | Run: mshta | mshta.exe | Wine | partial | H: starts | r9; double click opens Notepad on purpose
Registry files (.reg) | double click | regedit.exe | registry of the Windows programs (Wine) | partial | H: question, import, read with reg query | r9; our Registry Editor shows the system's settings, not that registry
IExpress | Run: iexpress | iexpress.exe | none | missing | H | cabarc and extrac32 of Wine work in cmd
Program Manager | Run: progman | progman.exe | Wine's | partial | H: opens with empty groups | 
winver | Run: winver | winver.exe | own | works | A | 
System Configuration Editor | Run: sysedit | sysedit.exe | none | missing | H | shows AUTOEXEC.BAT and so on, which do nothing here
Message boxes: Y, N, R, A, I answer | every question | user32.dll | common.py | works | H: Y in the ClipBook question | r9: the accessories' boxes had no letters; still never for delete questions (keys/)
Word: menus, about 45 windows | Microsoft Word | - | LibreOffice Writer | works | R7 | New box and Save as Web Page are LibreOffice's
Excel: menus, about 32 windows | Microsoft Excel | - | LibreOffice Calc | works | R7 | 
PowerPoint: menus, about 40 windows | Microsoft PowerPoint | - | LibreOffice Impress | works | R7 | 
Office: Print, Options | File, Tools | - | LibreOffice | partial | R7A | Options has a tree instead of tabs
Office: Mail Merge, Add-Ins, Theme | Tools, Format | - | LibreOffice without Base | greyed | R7 | 
''')
V = 'r9 own machine at 2x (trial15 plus these files)'
T = 'r9 default program asked for the type'
D = 'proven by double click: ' + V
area('xubuntu', f'''
Text: txt log md json | double click | Notepad | paneless-notepad (was Mousepad) | works | {D} | 
Text: ini inf | double click | Notepad | paneless-notepad | works | {D} | 
Scripts: vbs js cmd bat | double click | wscript, cmd | Notepad for vbs and js, Wine for bat and cmd | works | {D} for vbs and js | vbs and js open for reading on purpose
Tables: csv xls xlsx ods | double click | Excel | LibreOffice Calc | works | {D} | 
Documents: rtf doc docx dot odt | double click | Word | LibreOffice Writer | works | {D}; dot: {T} | 
Slides: ppt pptx pps odp | double click | PowerPoint | LibreOffice Impress | works | {D}; pps: {T} | 
Documents: pdf ps epub djvu | double click | none in Windows 2000 | Document Viewer (Atril) | works | {D} for pdf and ps; epub from LibreOffice opened; djvu: {T} | an odd hand-made epub made Atril crash
Web pages: htm html url | double click | Internet Explorer | Firefox | works | {D} | 
XML files | double click | Internet Explorer | Firefox | works | {V}: opened as a tree | r9: was called "Web Browser"; a page without a title says about:blank in the title bar
Web archives: mht mhtml | double click | Internet Explorer | none | missing | {D}: the Open With box comes | Firefox cannot open them
Pictures: jpg png gif tif ico webp svg | double click | Imaging | Imaging | works | {D} | r9: was "Image Viewer"
Pictures: bmp | double click | Paint | Paint | works | {D} | 
Pictures: psd wmf emf pcx heic, camera raw | double click | Imaging | Imaging | works | {D} for pcx; psd wmf emf opened in the r9 harness; heic and raw: {T} | r9
Pictures: xcf | double click | - | none | missing | {T} | GIMP is not in the image
Sound: wav mp3 mid | double click | Media Player | GStreamer | works | {D}; MIDI measured at the sound server | 
Sound: wma ogg flac m4a aif, m3u pls | double click | Media Player | GStreamer | works | {D}; m3u opened; pls: {T} | 
Video: mkv mp4 | double click | Media Player | GStreamer | works | {D} | 
Video: avi mpg mov wmv webm | double click | Media Player | GStreamer | works | {D} | 
Archives: zip tgz | double click | (later: Compressed Folders) | Engrampa | works | {D} | its window says "Archive Manager"
Archives: rar 7z tar gz cab iso | double click | - | Engrampa | works | {D} for 7z tar gz; rar cab iso: {T}, proven in qa/round7/apps | 
Programs: exe msi lnk | double click | Windows | Wine | works | proven in wine/ and pkginstall/ | the first start takes about a minute and shows the "Please wait" box
Packages: deb appimage | double click | setup | paneless-pkgsetup | works | proven in pkginstall/ | 
Fonts: ttf | double click | Windows Font Viewer | paneless-fontview | works | {D} | 
Fonts: otf | double click | Windows Font Viewer | paneless-fontview | works | {D} | 
Mail: eml | double click | Outlook Express | Thunderbird | works | {D} | 
Business cards: vcf | double click | Address Book, Properties | Address Book | partial | {D}: the book opens without the card | Windows shows the card and offers Add to Address Book
Calendars: ics | double click | - | Outlook Express, import page | partial | {D} | opens Thunderbird's own import page and the account wizard
Certificates: cer crt p7b pfx | double click | Crypto Shell Extensions | paneless-cpl2 certificate | works | {D} for cer and crt; p7b pfx: {T}, proven in shellfolders | 
Certificate revocation lists: crl | double click | Crypto Shell Extensions | gcr-viewer | partial | {T} | GNOME window
Help files: chm hlp | double click | hh, winhlp32 | Wine | works | {D} for chm | r9
Registry files: reg | double click | Registry Editor | Wine's registry | partial | {D} | see programs: Registry files
Clipboard files: clp | double click | ClipBook Viewer | own program | works | {D} | r9
Torrent, mdb, accdb, msg | double click | - | none | missing | {T} | the Open With box comes up
Screenshots | Print Screen, Alt+Print Screen | Clipboard, Paint | own key handler | works | H: both keys, pasted | 
PDF: read, search, print | - | - | Atril | works | R7A | 
Scanning | Imaging | Imaging | Imaging with SANE; Simple Scan hidden | works | H: with SANE's test device | r9
Print | every File > Print | printer spooler | CUPS | works | {V}: Imaging sent three pages to a PostScript printer, ink on each | r9
Camera (built in) | - | none in Windows 2000 | none | missing | r9 package list | web pages can use it; guvcview (0.1 MB) or gnome-snapshot (1.4 MB): owner decision
Camera or phone over USB: copy pictures | My Computer | Scanners and Cameras (WIA) | gvfs (MTP, PTP) in Explorer | untested | parts are in the image, no device tried | 
Calendar | - | none (Outlook only) | Thunderbird's is hidden | n/a | - | 
Notes | - | Notepad | Notepad | works | A | 
Burning a disc | - | none in Windows 2000 | Xfburn, hidden | n/a | - | the Pixelbook has no drive
Saved passwords | - | Protected Storage | gnome-keyring, unseen | n/a | - | Seahorse is not shipped by Xubuntu either
Installing programs | Add/Remove Programs, Windows Update | the same | apt | works | proven in pkginstall/ and winupdate/ | the snap store is hidden
Clipboard history (Clipman) | clipbrd | ClipBook Viewer | own program | works | H | r9: pages instead of a history
Mousepad, Ristretto, Parole, Atril's look | their Windows counterparts | Notepad, Imaging, Media Player, - | replaced or hidden | works | {V} | 
mate-calc, gucharmap, onboard | Calculator, Character Map, On-Screen Keyboard | the same | own programs, Onboard | works | H: --dump | 
Thunar, bulk rename, Catfish, Appfinder | Explorer, Search, Run | the same | own programs | works | proven in explorer/ and toolsreal | bulk rename has no Windows counterpart
Xfce settings (display, keyboard, mouse, appearance, power, session, accessibility) | Control Panel | the same | own pages | works | proven in cplreal/REALITY.md | 
Xfce Terminal, xterm | Command Prompt | cmd | paneless-cmd | works | A | 
Task manager, disks, baobab, users-admin, time-admin, printers | Task Manager, Disk Management, Control Panel | the same | own programs | works | proven in toolsreal/REALITY.md | 
GNOME Mines, Sudoku, puzzles | Minesweeper | - | Mines replaced, the others hidden | n/a | H: --dump | 
Gigolo (network places) | My Network Places | the same | own | works | proven in qa/round7/printnet | 
Blueman | - | Bluetooth came later | own page | works | proven in cplreal/REALITY.md | 
firmware-updater, snap-store, software-properties, update-manager, synaptic | Windows Update | the same | hidden | works | proven in winupdate/ | firmware updates have no Windows counterpart
''')
