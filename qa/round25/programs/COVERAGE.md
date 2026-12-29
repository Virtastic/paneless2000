# Round 25, programs: what was covered (release 22)

**Compared with the original.** Menus and dialogs of 77 program files from the original CD (Notepad, WordPad, Paint, Imaging, NetMeeting, HyperTerminal, IE's browselc/shdoclc, Outlook Express' msoeres, osk, winhlp32 and others) against our code and the running programs. The functions were not counted one by one. Menus were compared fully by list for Outlook Express, IE's main menus and the On-Screen Keyboard; the others by looking for grey and missing entries.

**Findings.** One line per open item in FINDINGS.tsv; several lines group settings of one dialog. "seen in the machine", "read in the code", "map only" and "not tested" say how each is known. A few "map only" lines were not looked at again.

**First pass: effect was real (17)**
Volume slider and Mute (pactl) · Utility Manager autostart (file in autostart) · Paint: Set As Wallpaper (xfconf and picture), Invert and Save · Magnifier: Invert colors · Sound Recorder: speed, reverse, save · Imaging: rotate and save · Character Map: copy · Notepad: Time/Date, Save As ANSI · Calculator: 12*12 and Copy · Minesweeper: level kept after Exit · WordPad: bold in the saved RTF · Internet Options: home page reaches Firefox · Outlook Express: shows a local message, adds an identity (new profile) · IE: Text Size changes the page.

**First pass: hollow or wrong (7)**
Restricted sites (script and cookie still ran) · Send Page (only the link) · Internet Options > Advanced (six boxes changed, only our own file changed) · Text Size (lost on refresh and link) · title after Refresh · folder menu Open in Outlook Express · Narrator on drawn programs (no names in the accessibility tree; not listened to).

**Settings stored, effect not followed:** Synchronize at logon (settings file written; the run at logon not tried) · Work Offline (tick set, page came again; that nothing went out was not checked).

That is 26 checks; 24 with a clear result. Three hollow ones (Restricted sites, Advanced, zones) are announced as "only saved" in the window or its help text.

**Second pass: effect was real**
Outlook Express against an own POP3, SMTP and news server: receive, message rule (Delete), subscribe, read and reply in a newsgroup, about 20 settings of Tools > Options · Fax between two simulated modems: sent by the service and by the Send Fax Wizard with cover page, both received · Imaging: delete page, filled rectangle, rotate, save; the annotation is kept apart in the TIFF · CD Player with a pretend disc: play, next, pause, eject, all menus but Internet · Word, Excel and PowerPoint: every top-level menu opened; Symbol, Format Cells, Page Setup and Chart Wizard are Office's.

**Second pass: hollow or wrong**
Folder menu Open · three dial choices, HTML editor, FTP box (each applied, only our own file changed) · What's This? in three Office programs · DVD does not play · Internet button of CD Player · "NOT the default Mail handler" · Troubleshooting log.

**Second pass: alternatives tried**
undbx on a hand-made .dbx: 3 of 3 messages right · PipeWire bass/treble into a null sink: works, changing it while running did not in one attempt · gstreamer1.0-plugins-bad: the test DVD opens with its menu.

**Only opened:** Media Player, mplay32, ClipBook, Private Character Editor, Object Packager, Sysedit, FreeCell, Solitaire, HyperTerminal, NetMeeting, Phone Dialer, Fax Cover Page Editor, Fax Service Management, Windows Help, Synchronize.

**Not reached**
- Calls, conferences, NetMeeting between two machines; printing to the Fax printer; a real modem, scanner, audio CD or bought DVD.
- A .dbx of a real Outlook Express; .hlp and .accdb files; IMAP; Address Book menus one by one.
- Office: menus inside a chart, Assign Macro, High Contrast Black, the windows behind most commands.
- Help > Search and Favorites; Program Access and Defaults; games.

**Alternatives.** Packages were checked with apt-cache in the machine, commands and settings of Firefox, Thunderbird and LibreOffice in the shipped files. Only the three above were tried.

**Rows of the map to correct:** Address Book identities · WordPad objects · On-Screen Keyboard (works, no menus) · Symbol, Format Cells, Page Setup.

Machine r25programs and the served files are deleted. Nothing outside this folder was changed.
