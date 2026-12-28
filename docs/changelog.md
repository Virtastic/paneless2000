# What changed

The number of an update file is the number of its release. From 21 on the screen says "Windows 2000 Service Pack 5" and so on;
before, the name was one lower: `Windows2000-Update-20.deb` is "Update Rollup 19".
Every update contains all earlier ones.

Releases marked "not published" passed the same tests, but are not on the [Releases page](https://github.com/Virtastic/paneless2000/releases).
All tests ran in virtual machines.

## Release 22 (not finished)

- **Hibernate** in a virtual machine: where the virtual USB controller would stop the computer at "Hibernating..." for good, Windows now says that it cannot hibernate and stays on.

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
