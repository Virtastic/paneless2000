# Round 9, cmdline: everything typed

MAP.tsv has the rows (area `cmdline` = Windows 2000 to us, `xubuntu` = command line abilities of the system to Windows 2000).

| Rows | works | partial | untested | missing | impossible | n/a |
| --- | --- | --- | --- | --- | --- | --- |
| cmdline (122) | 78 | 18 | 16 | 3 | 3 | 4 |
| xubuntu (9) | 3 | 1 | 4 | 1 | 0 | 0 |

A row covers a group of switches; switches that were not tried are named in its note. Tests: trial15.iso with these files copied in,
**live session only**, 1x, a sample at 2x. **Not tested on an installed computer**: there, the password question comes before every
administrator command (net user, net localgroup, runas, route, arp, netsh, ipconfig /displaydns).

## Repaired or built, most useful first

| # | Before | Now |
| --- | --- | --- |
| 1 | cmd was bash with rules that translated commands; no goto, shift or setlocal of its own in its rules | An interpreter of its own (`cmdlang`): goto, call :label, for /d /r /l /f, set /a, %~ modifiers, setlocal, delayed expansion, `&& ||`, doskey macros. A name with `& $( ) %` is never run |
| 2 | Alt+Enter and Options > Full Screen did nothing | Real full-screen text mode, both ways |
| 3 | A USB stick not yet opened in Explorer: "cannot find the drive" | dir, vol, chkdsk, `F:` open it, as My Computer does |
| 4 | 49 command names of the CD had no version of ours: missing, or the system's own tool answered (at, cacls, netsh, nslookup, pathping, ftp, tftp, runas, subst, diskcopy, makecab ...) | They drive the real system; what cannot work gives Windows' own error text |
| 5 | net user and net localgroup only listed | Add, delete, password, members, groups, through the helper of Local Users and Groups |
| 6 | FORMAT /FS:FAT32 wrote FAT16 on small disks (Disk Management uses the same function; there not tested); after a format the drive was not found | Really FAT32; the drive stays. FAT, FAT32 and NTFS checked on the disk |
| 7 | route delete needed the mask; -p routes were never shown or removed | As on Windows |
| 8 | Run: arguments were lost for .exe, .com, .bat; `\` was an error; `bash` or `net` started invisibly | Arguments arrive in one piece, C:\ opens, console programs get a window. 68 more names |
| 9 | vol and dir showed an invented serial number | The number on the disk |
| 10 | `for /?`, `if /?`, `assoc /?`, `ftype /?`, `help /?`, `tracert /?` gave errors (seen in the new interpreter) | Windows' texts; all 104 `/?` called, the first lines read |
| 11 | Copied text ended with a line break, so pasting ran it at once | No line break |
| 12 | edlin and debug missing | Real edlin; debug for looking at and changing files |
| 13 | tlist showed names of the system's own programs | Windows names, `tlist -t` shows the tree |

Safety: format, chkdsk /f, label, diskcopy, diskcomp go through `diskops.guard()`; C: is refused. format, chkdsk /f and diskcopy ask;
N left the test disks as they were. diskcopy asks one Y/N question more than Windows does, on purpose.

## What stays open

| What | Why |
| --- | --- |
| Alt+Space shows a menu without Edit, Defaults, Properties | marco draws it; needs a change there. The click on the icon is right |
| net share, session, file, config server | written against the Samba helper of area shellnet, not tested: Samba is not on the test ISO |
| net use to a real share, then its letter in cmd | new code, **not tested**: no server in the test network. Wrong servers fail at once now |
| `dir` on the Desktop and `tree` show `NAME.desktop` | real names; Windows shows `NAME.lnk`. Needs one rule for Explorer and cmd |
| kill with a wrong number answers with `/usr/bin/kill` | a system path on the screen; needs its own text |
| ftp by hand, rcp, rsh, rexec, print, mode com1, msiexec with a package, setting the clock | untested, no server or device |
| A USB diskette drive is G:, not A: | the letters are given out by branding/ |
| net send, IPX, ATM, SNMP | nothing behind them; the right error text |
| cipher, compact, convert | not possible with this file system; said as Windows says it |
| 16-bit MS-DOS programs, the blue `edit` | no 16-bit system; `edit` opens Notepad |

One draft was stopped: a script that filled this map with "works" before the tests had run. A safety check refused it, rightly. Nothing of
it was saved; every state here comes from a test that ran, the rest says `untested`.

## Direction B: abilities without a Windows way in

| Ability | How a user gets it now |
| --- | --- |
| The system's own shell | `bash` typed in Run or in a Command Prompt; `exit` goes back |
| All other tools (search, pack, copy to other computers, packages) | By name in the Command Prompt. They answer in their own words and show `/` paths: only who types the name sees it |
| Jobs with conditions, filters on the system log | Only through bash. at, Scheduled Tasks and Event Viewer cover the usual cases |
| Writing an image to a USB stick | **No way in.** A small window behind guard() would be safer than a command |

No menu entry is needed. A line in Help ("Commands of the underlying system") would tell people about `bash`, but breaks the illusion.

## Owner decisions

1. MS-DOS programs: DOSBox (package `dosbox`, size not checked) would run them in a window. Not installed, not planned here.
2. QuickEdit is on by default (earlier decision); Windows 2000 has it off.
3. Diskette drives as A: and B:, yes or no.

## For others

| Area | What |
| --- | --- |
| consoles | gpedit, faxserv, ciadv, ntmsmgr, wmimgmt, comexp .msc: Run shows the right error box; nothing behind them |
| programs, controlpanel | Run knows no accwiz, winchat, conf, dialer, progman, packager, syskey, setup, odbccp32.cpl, fax.cpl |
| controlpanel | appwiz.cpl needs several seconds, without a sign that it is starting |
| shellnet | after merging: test `net share x=C:\folder`, `net session`, `net file`, `net use Z: \\server\share` and `Z:` in cmd |
