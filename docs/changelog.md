# What changed

The number of an update file is the number of its release. From 21 on the screen says "Windows 2000 Service Pack 5" and so on;
before, the name was one lower: `Windows2000-Update-20.deb` is "Update Rollup 19".
Every update contains all earlier ones.

Releases marked "not published" passed the same tests, but are not on the [Releases page](https://github.com/Virtastic/paneless2000/releases).
All tests ran in virtual machines.

## Release 25 (31 December 2026, not published): Windows 2000 Service Pack 9

- **Word:** the style of a saved document is called "Normal" again when you open it, no longer "Normal1". Documents that already have the wrong name are repaired when they are opened.
- **Word and Excel, comments:** Word marks the text yellow and shows comments in a pane at the bottom; Excel's comments begin with your name.
- **Excel, Accept or Reject Changes** has Excel 2000's windows. **Compare and Merge Documents** open Office's own file window.
- **Word, Merge Documents:** text inserted by the other person came in without a mark. It has one now, with name and date, so it can be rejected. The Undo list is emptied by a merge.
- **Internet Explorer:** date and time fields have Windows 2000's drop-down calendar, colour fields the Color box. A page that crashes has a page of its own; no report is sent unless you tick the box.
  The false message that Internet Explorer itself will be closed is gone.
- **Outlook Express:** new reminder window; wizards for importing mail from another program or a backup, and people from a text file. A start that was cut off (a power cut, a quick log off) no longer
  leaves plain Thunderbird behind.
- **Regional Options** accepts every locale; 34 of 318 were refused before, Italian and Hindi among them.
- **Scanners and Cameras** opens the scanner you double-click. **Document Scanner** and **Document Viewer:** smaller repairs; PDF files have a new icon.

## Release 24 (30 December 2026, published): Windows 2000 Service Pack 8

- **Internal name:** the system's own files, settings and packages are called `paneless` now. The screen says Windows 2000, as before. The update carries the settings of the computer and of every
  account over, and back again when it is removed; attributes, backups and shortcuts made with older releases stay readable.
- **Services** lists the services of Windows 2000 only. The others are under View > Show hidden services; one that has failed is always shown.
- **Internet Explorer:** message boxes of web pages, sign-in boxes and permission questions (microphone, location, notifications) look like Windows 2000, and so are the controls of films and sounds.
  What the browser allows or refuses has not changed; closing a question means no.
- **Document Viewer, Archive Manager, Document Scanner and CD Writing** have Windows 2000's toolbars, message boxes and names.
- **Outlook Express:** calendar files open in the Outlook Express Import wizard.
- **Help > About** no longer ends CD Writing and some other programs. Drop-down lists of newer programs open with the first click.
- **Try-out from the stick:** no more false warning that drive C is almost full. Document Scanner has a Help page.

## Release 23 (29 December 2026, published): Windows 2000 Service Pack 7

- **Backup:** the report of a backup could overwrite one of your own files that had been skipped (releases 6 to 22). Don't use Backup in those releases.
- **Drives** show their real file system, EXT4.
- **F8 menu:** Safe Mode and VGA Mode are readable with every graphics card.
- **Date/Time:** setting the clock by hand no longer turns the internet time off without a word; Windows asks.
- **Regional Options:** your own date, time and number formats reach Windows programs too.
- **Fonts** are installed for everyone who uses the computer, with the administrator's password.
- **Log on using VPN connection:** in the logon window while there is a VPN connection for all users; it is made before the logon.
- **Outlook Express:** the daily security update tries again when there was no network.
- **Explorer:** a network share or a drive can no longer be cut, deleted or renamed as if it were a folder; Cancel stops a long delete; encrypting a file of somebody else no longer hangs, it asks.
- **Properties > Summary** can be changed: title, subject, author and more, kept in Office documents, pictures and MP3 files, and beside every other file. Libraries and programs show their version.
- **Search** finds words inside Word, Excel, PDF and rich text files, and files that are newer than the index; "Search slow files" works.
- **File types:** 77 more types have Windows' names; `.ht`, `.nfo`, `.theme`, `.fon`, `.evt`, `.bkf` and `.scf` open with the right program. "Hide protected operating system files" works.
- **MS-DOS programs** start by themselves, as in Windows 2000: typed in the Command Prompt they run in the same window (also with `>`, `|` and in batch files), by double-click or Start > Run in a window of their own. Their Properties have the pages Program, Font, Memory, Screen and Misc. DOSBox-X does the work out of sight. 16-bit Windows programs go to Wine.
- **On-Screen Keyboard** is the original's, with its four menus: typing by click, by resting the pointer on a key, or with one key or a joystick. It opens only when you start it.
- **Narrator** reads every window of Windows' own: buttons, lists, sliders and pictures that are drawn have names now. It never reads a password. **Magnifier** no longer stops at its menu; **Utility Manager** lists the On-Screen Keyboard.
- **Accessibility Wizard** opens too when Windows Standard was deleted from the colour schemes.
- **Wizards:** Enter goes on to the next page everywhere.
- **MS-DOS programs** print to the default printer, and Ctrl+C asks "Terminate batch job (Y/N)?".
- **Windows programs** started from the Command Prompt open in front (until release 22 they opened behind it).
- **Group Policy:** 97 policies from Windows 2000's own templates take effect, for the computer and for its users, also when typed into Registry Editor; startup, shutdown, logon and logoff scripts run.
- **Local Security Policy:** Audit Policy decides what the Security Log shows, and user rights apply: who may log on, use the network, set the clock, shut down or eject disks. An administrator can never be locked out.
- **Backup:** the System State is complete (it asks for an administrator's password); what could not be read is named in the report instead of being left out silently.
- **Event Viewer:** searches, filters and saves the whole log. Clear All Events empties only the log you chose, after the saved copy was read back.
- **Device Manager:** a disabled device stays disabled after a restart. The display, the disk in use and the only keyboard or pointer cannot be disabled.
- **Scheduled Tasks:** a task with a password runs with nobody logged on, at the start too; missed runs are reported; a task can wake the computer.
- **Services and Performance:** Recovery can run a file or restart the computer; counter logs and alerts go on after a restart.
- **Dr. Watson:** the log shows registers, instructions and the stack of every thread, and a memory dump is kept for its owner alone.
- **Printers:** the Security page decides who may print and who may manage documents, also for other computers; "Available from" hours and a document's Schedule are kept to the minute.
- **Network:** TCP/IP filtering works, Configure opens the network card's own Properties (speed, power saving, wake), a VPN can leave the default gateway alone, and newer Windows computers find this one in their network folder while it shares folders.
- **Internet Explorer:** security zones work (Restricted sites run no scripts, set no cookies, download nothing), Text Size stays, Send Page sends the page, Content Advisor blocks or allows sites with a supervisor password.
- **Outlook Express:** meeting invitations can be accepted or declined; an answer that cannot be sent waits in the Outbox. A mail server that hangs up no longer leaves "Sending" on the screen for ever; "default Mail handler" is asked of the system, Unsubscribe and ROT13 work, logs are written.
- **Command Prompt:** `assoc` and `ftype` change file types; `reg`, `net use /persistent`, `net user /times` and `/scriptpath`, `net time /setsntp`, `net config server`,
  `sfc /scanonce`, `netsh interface` and the priorities of `start` do what they say. The files in `C:\WINNT\system32\drivers\etc` can be saved from Notepad and `edit` with the password.

## Release 22 (28 December 2026, not published): Windows 2000 Service Pack 6

- **Hibernate** in a virtual machine: where the virtual USB controller would stop the computer at "Hibernating..." for good, Windows now says that it cannot hibernate and stays on.
- **Active Desktop** (Display > Web, off by default): web pages and pictures on the desktop, a page as wallpaper, updates by a schedule. A page is a picture with working links; nothing runs behind the icons.
- **Security:** the Deny column works.
- **Toolbars:** Customize in Explorer and Internet Explorer.
- **Internet Connection Sharing > Settings:** services and applications, with the administrator's password each time.
- **Unlock Computer:** an administrator who unlocks somebody else's computer logs that user off, after the original's question.
- **IExpress** makes self-extracting packages (`iexpress`). They ran in Wine; not tried on a real Windows.
- **Files:** `.xcf` pictures open in Imaging, `.msg` messages in Outlook Express, `.mdb` databases in Excel, all read-only.
- **Desktop:** the names under the icons are whole with large fonts, at once.
- **Word 2000's own windows** for everything that still had LibreOffice's layout: Symbol, Borders and Shading, Columns, Style, Bullets and Numbering, Drop Cap, Table Properties, Footnote and Endnote,
  Bookmark, Caption, Index and Tables, Cross-reference, Envelopes and Labels, Change Case, Background. What LibreOffice cannot do is greyed (text around tables, Table of Authorities, AutoCaption, art borders).
- **PowerPoint 2000's own windows** of the Format menu: Font, Bullets and Numbering, Line Spacing, Change Case, Replace Fonts, Slide Layout, Slide Color Scheme, Background with Fill Effects and Colors,
  Apply Design Template, Format AutoShape/Picture/Text Box/Table; and Insert > Symbol. Designs and textures are LibreOffice's; saving as `.ppt` changes line spacing given in lines (points are kept).
- **Excel 2000's own windows:** Format Cells (six pages), Page Setup with custom headers and footers, Style, AutoFormat, Row Height, Column Width, Standard Width. Cell patterns, Center Across Selection
  and the accounting underlines are greyed: LibreOffice has none.
- **Excel's other windows**, now Excel 2000's: Paste Function, Paste Special, Go To, Find and Replace, Conditional Formatting, Validation, Subtotal, Goal Seek, Consolidate, Text to Columns, Protect Sheet,
  Move or Copy and more; the Chart Wizard, Chart Type, Source Data and the format windows of charts.
- **Help** in Word, Excel and PowerPoint opens "Microsoft Word Help" (Excel, PowerPoint) with Contents, Answer Wizard and Index; it works without internet.
- **Clip Art** in Word, Excel and charts opens Insert ClipArt. LibreOffice's side panel can no longer appear in any Office program; Document Map is a pane at the left.
- **Security, PowerPoint:** a presentation chosen in the start-up window ran its macros without a question (releases 18 to 21; every other way of opening asked or refused). It follows Tools > Macro > Security now.
- **Security, small things:** one user of the computer cannot stop the Messenger service or keep another user's locked laptop awake; Edit > Links > Open Source opens addresses only.
- **Excel:** the sheet tabs stay slanted, and a sheet is renamed in its tab, after a worksheet was inserted as an object (before, they became LibreOffice's flat ones until Excel was started again).
- **Clipboard:** what you copied stays when its program is closed. In every release before, this could stop working for the rest of the session (Xfce's keeper of the clipboard got stuck),
  and Event Viewer, Registry Editor, Performance, Imaging, Quota Entries and NetMeeting never asked for it.
- **Tools > Customize** in Word, Excel and PowerPoint: commands can be added again after a toolbar was put away; Office goes on at once when the window is closed after Copy Button Image.
- **What's This?** (Shift+F1) in Word, Excel and PowerPoint is greyed: LibreOffice's own carried out the command you clicked, Print really printed.
- **Print Preview** of Word and Excel is Office 2000's: Word's preview toolbar with Magnifier, Multiple Pages and Shrink to Fit, Excel's row of buttons with margins to drag.
- **Word** no longer jumps back to the cursor when you scroll with the scroll bar.
- **PowerPoint's own windows**, now PowerPoint 2000's: Slide Transition, Custom Animation, Action Settings, Set Up Show, Custom Shows, Rehearse Timings, Header and Footer, Page Setup, Print, Slide Finder,
  Insert ClipArt, Write-Up and more; the running show with its keys, right-click menu, Slide Navigator and Speaker Notes. LibreOffice's side panel can no longer appear.
- **PowerPoint** no longer crashes on saving after a chosen custom show was removed (the presentation was lost).
- **Windows that Word, Excel and PowerPoint share**, now Office 2000's own: Zoom, Spelling, Language, AutoCorrect and AutoText, Hyperlink, Object, Properties, Macros, Paste Special, Links, Highlight Changes,
  Accept or Reject Changes, Protect Document. Compare, Merge and comments still look like LibreOffice.
- **Office:** a read-only file opens with "(Read-Only)" in the title and can be typed in, Save asks for another name; saving on a full disk says that the disk is full; High Contrast Black is readable.
- **Control Panel:** settings that were greyed work now.
  - Mouse: pointer shadow (on for new users, as in Windows 2000) and Snap To. Display > Effects: Change Icon, 16-colour icons, hidden keyboard letters until Alt is pressed.
  - Accessibility Options: extra keyboard help, ShowSounds (captions in Media Player), settings for the logon screen and for new users (with the password).
  - Color schemes such as High Contrast Black also in Internet Explorer, Outlook Express, Word, Excel, Help and the consoles.
  - Sounds: "Use only preferred devices". Users and Passwords: Certificates. Gaming Options: Calibrate (tried with a simulated controller only).
  - `control desk.cpl,,3` and its relatives open the right page.
- **Closing the lid** means standby unless you chose something else (before, the laptop only locked and stayed on). With Hibernate chosen and two users logged on it goes on standby too.
- **Administrative Tools** (all off until you turn them on, with the password each time):
  - Data Sources (ODBC) with drivers for SQL Server, Access (reading only) and SQLite.
  - Auditing of files and folders, with events in the Security Log. A full log never stops the computer.
  - Messenger: `net send`, `net name`, Send Console Message. It has no passwords, as in Windows 2000, so only the local network can reach it.
  - The right "Force shutdown from a remote system" can be given; the user at the screen sees System Shutdown with the time left.
  - `secedit`, `sfc /scannow`, Removable Storage (Mount and Eject), WMI Control (General page).
- **Locked computer:** an open laptop that is locked goes on standby after the minutes of Power Options; before, it stayed on until the battery was empty.
- **Read-only fields** with an edge are grey, as in Windows; on the Security page every line of the permissions is whole; a new user's mouse acceleration says Low, at the same speed as before.
- **Repaired after a week of ordinary use in a test machine** (older releases have these faults):
  - Internet Explorer: in pages without a document type, as most old sites are, each check box became as tall as the window. Pages on a stick show `E:\...` in the address bar, and `E:\page.htm` can be typed.
  - Sticks: `E:` is there for every program as soon as the stick is plugged in, times of files on it are right, a stick left in the computer works for the next user, windows of a removed stick close.
  - Word: Undo and the ruler follow at once, the status bar no longer asks for its state all the time. Save As and Open begin in My Documents. PowerPoint ends when it is closed (it kept 180 to 310 MB); Ctrl+M makes a new slide.
  - Explorer: long names in List end in "...", the selection stays near a deleted file, Up and Down in the rename box, letter of File > New. WordPad's Bold, Italic and Underline buttons follow the keys.

## Release 21 (27 December 2026, published): Windows 2000 Service Pack 5

- **Office:** a document that is not there any more gets Word's and Excel's own message, with the Windows path. The right-click menu of the Font and Size boxes no longer offers "Insert Emoji".
- **Tools > Customize** in Word, Excel and PowerPoint is Office 2000's own window: toolbars, commands to drag, Modify Selection with the Button Editor, options, Word's Customize Keyboard. Menus of the three programs no longer fade in, as in Office 2000.
- **Word 2000's own boxes:** Word Count, Break, Insert Table, Page Numbers, Date and Time, Find, Replace and Go To, Font, Paragraph, Tabs and Page Setup; Excel's Sort; right-click menus
  of links, lists and charts, Chart Options and Chart Location. Other boxes, such as Format Cells and all of PowerPoint's, still have LibreOffice's layout.
- **Repaired:** in releases 18 to 20 a click on "Use the INS key for paste" (Tools > Options > Edit in Word) changed what the Delete key does. The update puts Delete right again.
- **Word:** no blue "Header" tag any more after a click near the top of a page.
- **Command Prompt:** `edit` is the MS-DOS Editor, key for key as the original (it opened Notepad before). `debug` has its missing commands, except those that would run 16-bit code. `edlin` and `nbtstat` work, `mode con cols= lines=` really changes the window.
- **Administrative Tools:** `regedt32` has its own window. Device Manager shows Non-Plug and Play Drivers and can stop and start some of them. Security Templates with Security Configuration and Analysis. "Connect to another computer" in Computer Management and Event Viewer.
- **Files:** "Encrypt contents to secure data" and `cipher`, with a recovery certificate that is made and saved before the first file is touched. Disk quotas: the Quota page of a drive, Quota Entries, events.
- **Power:** Hibernate (off until "Enable hibernate support" is ticked) with "Hibernating..." and "Resuming Windows..."; "System hibernates" in Power Schemes; the UPS page with a real UPS service.
- **Files on two computers:** Briefcase, Offline Files with the wizard, its icon near the clock and Synchronization Manager.
- **Security settings:** Configure Computer Now applies a whole template with one password question, all or nothing; Import and Export Policy; way back: import "setup security".
- **Telephone:** Fax (Send Fax Wizard, Fax printer, Fax Service Management, Cover Page Editor), Phone Dialer, dialing rules, dial-up connections and calls in HyperTerminal. Tried with simulated modems only.
- **Download in one line** for Linux and Windows, in the README.
- **Hibernate** works without a password for whoever sits at the screen, as in Windows 2000, once an administrator has ticked "Enable hibernate
  support". Waking up shows the plain blue of the logon screen, no text of Linux.
- **Known fault:** in a virtual machine with a USB controller that uses MSI-X interrupts (the usual one of QEMU and UTM), Hibernate stops at "Hibernating..." every time and has to be turned off by hand.
  Unsaved work is lost, the disk is not harmed. With MSI interrupts or USB 2 it came back in 16 of 16 tries. Not tried on a real Pixelbook.
- **Incoming Connections:** other computers can call in over the Internet (VPN by L2TP/IPSec), as in Windows 2000 Professional one at a time. Off until
  you make the icon; a key of at least 20 characters, and only the users you tick.
- **VPN by WireGuard** in the Network Connection Wizard, with the file from the server. Dialling out by L2TP is left out: Ubuntu's part for it has a security hole.
- **Internet Connection Sharing:** its page appears again, and the laptop can be a wireless hotspot.
- **Windows domains:** join one with Network Identification or its wizard, log on with a domain account (also when the controller is not reachable), use its shares and
  printers without another password, give permissions to its users. Leaving puts everything back. Tried with a Samba controller, not with a real Windows server.
- **NetMeeting:** calls with sound and picture, Chat, Whiteboard, File Transfer, Sharing with control, Remote Desktop Sharing. It listens only while it is open, and every call,
  file and request for control is a question first. Sound and picture are not encrypted, as in the original; a meeting with a password is, and carries data only.
- **Camera:** a window for the built-in camera, opened from Control Panel > Scanners and Cameras: Take Picture, Record Clip.
- **Service packs:** a release is now called a service pack, this one Windows 2000 Service Pack 5, in the update wizard, `winver`, System Properties, Add/Remove Programs
  and Windows Update. Windows Update can find and install later ones by itself once the project is public and its owner signs them.
- **Security check of the whole project:** a shortcut from outside (a download, a USB stick, an archive) shows its real command and asks before it
  starts for the first time. Installing a program never copies anything the user could not read, and refuses a file that was changed after
  Setup had shown it. The recovery key of encrypted files is made where only the system gets in. The folder of a deleted account is closed, and
  a new account with the same name gets a folder of its own.
- **Safe Mode** (F8) asks for the name and password of an administrator before it opens a text screen. Until release 20 anybody at the computer got full rights there.
  It works even when the logon settings are damaged or the account is locked out. The installation stick still opens without a question.
- **Update:** the file is 119 MB this time, because it brings the new programs with it. It can be taken off again; it says so and stops while something is still
  encrypted or files changed offline have not been sent.
- **Encryption:** a power cut in the first second of switching it on no longer blocks it for good.
- **Logon:** Ctrl+Alt+Del before logging on (Control Panel > Users and Passwords > Advanced), a logon message, password rules and account lockout (Local Security Policy, `net accounts`), expiry reminder, failed logons in the Security Log. All of it is off in a fresh system, as in Windows 2000.
- **Languages:** typing in Japanese, Chinese (simplified and traditional) and Korean with the EN/JP/CH/KO indicator beside the clock and Windows 2000's own bars and lists. Add one under Control Panel > Regional Options > Input Locales; with English only nothing is started. "Set default..." chooses the language of old Windows programs.

## Release 20 (27 December 2026, not published)

- **System:** Virtual Memory changes the real paging file, Performance Options gives programs or services more of the processor, Startup and Recovery chooses which system starts.
- **Administrative Tools:** Local Security Policy, Registry Editor (new, rename, delete, import, export) and the Indexing Service do real work. F1 opens help in every console.
- **Programs:** Object Packager and Program Manager are there. WordPad documents hold objects, Sound Recorder puts sounds into documents.
- **Explorer:** Owner page, File Types with New, Delete, Change and Advanced, sorting of the desktop that stays, History bar.
- **Internet Explorer:** files of this computer show as `C:\...` in the title bar and in Internet Options too, with "My Computer" in the status bar. The address is black throughout.
- **Desktop Themes** and colour schemes that Internet Explorer and Outlook Express follow too.
- **Word, Excel and PowerPoint:** menus with the rows, ticks and pictures of Office 2000, right-click menus included. A right click on a toolbar or the menu bar shows the list of toolbars. AutoFit to Contents fits the columns.

## Release 19 (26 December 2026, not published)

- **Word, Excel and PowerPoint** have the status bars of Office 2000: section, page, position, REC/TRK/EXT/OVR, spelling, and Excel's right-click list with Average, Count and Sum.
- **Excel's sheet tabs** are slanted, with the four arrow buttons. A double-click renames a sheet in its tab.
- **Taskbar** buttons have the right width and stay pressed while a box of their window is open.

## Release 18 (26 December 2026, not published)

- **Office:** Tools > Options and File > New are laid out as in Office 2000. PowerPoint opens with its start-up window.
- **Internet Explorer:** check boxes, sliders, progress bars, number and colour fields on web pages have the classic look.

## Release 17 (26 December 2026, not published)

- Desktop icons and Control Panel items show their original descriptions.
- Boxes that ask Yes or No have a greyed X, as in the original.
- Office: right tooltips, and an empty window instead of LibreOffice's Start Center.

## Release 16 (25 December 2026, not published)

- **Wireless networks** use the windows of Service Pack 4, company networks (802.1X) included.
- **VPN:** PPTP offers 128-bit encryption. Before, most servers refused the connection.
- Printer Properties and Printing Preferences open again. They did not in releases 8 to 15.
- Passwords on web pages show as `*`.
- Files without a program have the plain icon, and Windows asks before it opens a system file.

## Release 15 (25 December 2026, not published)

- Message boxes follow Windows' own rule for width, line breaks and the place of the text.
- Renaming a file under its icon wraps and grows as on the desktop.
- `install-games` waits while an update is being installed.

## Release 14 (25 December 2026, not published)

- Your folder is `C:\home\user` everywhere. The old name still works when you type it.
- User, group and service windows are rebuilt from the original layouts.
- Balloons wait while a full-screen game or film is in front.

## Release 13 (25 December 2026)

- Older programs written in Visual Basic 5 and 6 or with MFC find the files they need.
- Internet Options opens again. It did not in releases 8 to 12.
- Many windows are rebuilt from the original layouts: network status, Create Shortcut, Disk Cleanup, Services, Event Viewer.

## Releases 10 to 12 (25 December 2026, not published)

- `.vbs` and `.js` scripts run by double-click.
- .NET programs have the right menu colours. A missing library is reported in Windows' own words.

## Release 9 (25 December 2026)

- Windows programs can be downloaded, installed, used and removed as on Windows 2000. 7-Zip, Notepad++, PuTTY, IrfanView and VLC were tried from the link to the removal.
- New programs are in Start > Programs at once.

## Release 8 (24 December 2026)

- The ISO shrank from 6.04 GB to 2.75 GB.
- System Properties, file Properties, Open With and Change Icon are rebuilt from the original layouts.
