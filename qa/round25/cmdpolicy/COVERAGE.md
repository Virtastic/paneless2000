# Coverage: Command Prompt, policies, Wine's view (round 25)

Machine: fork of base22 (release 22), 1x, 2026-12-29. "Seen" = in that machine; "read" = in the project's code only.

## Compared with
- CD: `ntcmds` help book (661 pages), all program names in LAYOUT.INF, `/?` texts, netsh DLLs.
- CD: system.adm, inetres.adm, conf.adm, wuau.adm, wmp.adm, about 480 policies parsed; 18 exist here.
- CD: sceregvl.inf, security templates, wsecedit, gpedit, gptext, fde, ipsecsnp, ieak DLLs.
- Map: all rows of `cmdline`, policy rows of `consoles`.
- Wine: about 35 registry keys, services, tasks, printers, drives, adapters, shell folders, wmic.

## Listed
About 220 command lines, 34 user rights, 38 security options, 9 audit categories, about 480 policies (as groups, not one line each).
84 open lines in FINDINGS.tsv: 17 hollow, 40 missing, 17 partial, 9 greyed, 1 untested.

## "Works" rows tested today (more than 60)
True, seen: ver, vol, chcp, net accounts (/minpwlen read back in pwquality), net user add and /expires (read back with chage),
net localgroup add (read back with id), net view, share, session, file, statistics, helpmsg, help; at (real systemd timer), route -p add
(read back in the kernel and NetworkManager), netsh add dns (read back), netsh show address, config, dns, interface, dump;
ipconfig, netstat, arp, tracert, pathping; attrib, xcopy, cacls, replace, comp, fc, find, findstr, sort, tree, more, dir, copy, del,
subst, mountvol, label, mode, cscript, secedit export and validate, runas errors, doskey, for, if, set /a, pushd, call, title, color;
policies: Start menu entries, Command Prompt, Task Manager, Registry Editor, Display, Taskbar Properties, mmc author mode, Windows Security box.

False or only half true:
- `assoc, ftype`: setting is always refused.
- `ping ... -r`: no route lines. `start`: priority classes up do nothing. `chkntfs`: /t refused.
- `help, /? of every command`: debug, makecab, diantz wrong.
- `net use ... error texts`: /persistent and /home crash. `secedit, gpresult, sfc`: gpresult leaves out local policy, sfc only /scannow.
- `Audit Policy`, `User Rights Assignment`: marked works, but 8 of 9 and 33 of 34 cannot be changed.
- `Public Key Policies, IP Security Policies`: "empty, as on a new Windows" is wrong for IP Security, by the text of the CD's own DLL.

## Not reached
- Effect of the four Scheduled Tasks policies, Personalized Menus and Log Off policy; Alt+F4 with NoClose set.
- EFS recovery with a second account; Security Configuration and Analysis window; 2x display.
- Windows programs: tray icons, file types opened from a program, real printing, 16-bit Windows programs.
- rsh, rcp, mode com1, DCOM pages, domain policy (no server); switches that need a second computer.
- Policies marked "read" were not tried one by one; package candidates were looked up, not installed.
