# inventory: what was compared (release 22, 29 December 2026)
Source: the CD (TXTSETUP.SIF, SYSOC.INF, all INFs, SUPPORT.CAB, DEPLOY.CAB, strings of CONTROL.EXE and SHELL32.DLL) and the running machine.

| list | entries | result |
|---|---|---|
| names of programs, .cpl, .msc, .scr | 507, each through Run and `cmd /c NAME /?` | most user programs resolve; gaps are in FINDINGS.tsv |
| windowed names opened, window title noted | 127 | all start; mshta, mnmsrvc, cscript have no window of their own, appwiz.cpl was already open |
| services | 202 shown, against 66 names of Windows 2000 | about 30 missing, about 150 not from Windows 2000 |
| Windows components | 6 groups, against SYSOC.INF | IIS and SNMP ticked, installed and looked at; the others read only |
| file types | 101 extensions of the INFs; 88 names compared | 58 other names |
| verbs | 170 commands of the INFs against type-actions.list | read only, not clicked |
| Start menu, Control Panel | all entries | complete except known ones |
| Support Tools, deployment tools | about 45 | only kill and tlist |
| rundll32 lines, odd Run words, full paths | 60 | see FINDINGS.tsv |

The list of 66 service names comes from the INFs for 48; the rest is from memory of Professional.

## "Works" rows tested
| rows | result |
|---|---|
| assoc, ftype | **untrue**: setting is refused, list is fixed |
| Add/Remove Windows Components | **half true**: installs, but SNMP brings no agent and IIS no console or Inetpub |
| control words | 14 work, **5 open an empty window with an error** |
| rundll32 with .cpl and page | works; most other DLL entry points give the RUNDLL error |
| Services, net start | works; names see above |
| Run: names of the CD's windowed programs | works |
| attrib, cacls, fc, comp, find, findstr, sort, tree, xcopy, replace, makecab, expand, extrac32, subst | work (14, real files) |
| ipconfig, route, arp, nbtstat, netstat, hostname, netsh, pathping | work (8, plausible output) |
| net accounts, config, statistics, share, user, localgroup, view, session, file, helpmsg | work (10); net time finds no server |
| chkdsk, chkntfs, diskperf, mode con, gpresult, tlist, runas, sfc (help) | work (8) |

Map rows that are out of date (they work now): gpedit faxserv ciadv ntmsmgr wmimgmt; fax.cpl odbccp32.cpl; accwiz conf dialer progman packager syskey; Fax, NetMeeting, Phone Dialer in the Start menu; dcomcnfg opens.

## Not reached
Uninstalling a component, the CD's own start window (SETUP.EXE), each verb by right-click, file types with real files of the original programs, inner pages of dcomcnfg.
