# Round 25: what is still not connected, and what could be used instead

Written by make-gaps.py from the six FINDINGS.tsv; evidence and risk are there. Some items appear in two areas.
S = under a day of one helper, M = more, L = large. "hollow" = looks alive and does nothing.

## To build (335)

### Command Prompt, policies, Windows programs (62)

| Function | Today | Alternative | Effort | Value |
|---|---|---|---|---|
| assoc .ext=type | hollow | write into the same store as Folder Options > File Types (already real) | S | high |
| ftype type=command | hollow | same File Types store | S | high |
| net use /persistent:yes and no | hollow | remember the default and use it for "Reconnect at logon" | S | high |
| net time /setsntp:server | hollow | fixed word in a helper that writes a chrony sources file (chrony, in the image) | S | high |
| net user /scriptpath and Logon script on the Profile page | hollow | the domain part already runs logon scripts in the session (paneless-domain-session); same way for local accounts | S | high |
| grpconv | hollow | entry in the program table: Windows' grpconv converts groups silently, so rebuild the menu and end | S | high |
| Policies: Start menu, 12 more (NoFind, NoSetFolders, NoWindowsUpdate, NoCommonGroups, NoChangeStartMenu, ... | missing | same reader in paneless-startmenu and the panel | S | high |
| C:\WINNT\system32, C:\boot.ini, win.ini, hosts, inf | missing | hosts: link to /etc/hosts (editing with the password question); boot.ini: generated from GRUB, look only; system32: entries for our commands | M | high |
| Policies with text, number or list | missing | extend policies.json and the helper with checked strings and lists; needed by wallpaper, RestrictRun, DisallowCpl, home page | M | high |
| Policies: Control Panel (NoControlPanel, DisallowCpl, RestrictCpl, Add/Remove Programs, screen saver, display pages) | missing | our control and .cpl windows are own programs, one check at start each | M | high |
| Policies: Explorer (NoDrives, NoViewOnDrive, NoFolderOptions, NoFileMenu, NoViewContextMenu, NoNetConnectDisconnect ...) | missing | own explorer reads the policy; hiding is no protection, as in Windows | M | high |
| Policies: RestrictRun, DisallowRun, NoDriveTypeAutoRun, DisableLockWorkstation, DisableChangePassword, NoLogoff | missing | same places as DisableTaskMgr; RestrictRun in the program starter | M | high |
| Scripts (Logon/Logoff) | missing | session autostart at logon; at logoff before the session ends; same runner as the domain's logon scripts | M | high |
| Audit policy: 8 of 9 categories fixed | partial | switch per category in our security log writer (logon, account management, privilege use, system); process tracking: kernel audit rule for execve | M | high |
| Right: Log on locally, Deny logon locally | greyed | pam_access with /etc/security/access.conf for the logon box, console and su | M | high |
| Right: Change the system time, Shut down the system, Load drivers | greyed | polkit rules for timedate1.set-time and login1.power-off; load drivers has our own helper | M | high |
| Group Policy: 18 of about 480 administrative templates | partial | the groups in the next rows; each policy is shown only with a reader behind it | L | high |
| Group Policy: Computer Configuration > Administrative Templates | missing | 107 entries of system.adm: scheduled tasks, disk quotas, offline files, logon messages, Windows File Protection scan, printers; all have programs here | L | high |
| User rights: 33 of 34 look only | greyed | see the next four rows | L | high |
| net config server /srvcomment /autodisconnect /hidden | hollow | Samba "server string", "deadtime", "server services"/browse options through paneless-share-helper | S | medium |
| netsh interface ip show joins, tcpstats, udpstats, ipstats, icmp, ipnet, ipaddress, offload | missing | the data already exist in our netstat, arp and route; joins: /proc/net/igmp; offload: ethtool -k | S | medium |
| net user NAME as a normal user: password dates | partial | read-only word in the helper that gives the dates (never the hash) | S | medium |
| Create Shared Folder wizard (shrpubw.exe) | missing | start the same wizard from the name shrpubw | S | medium |
| PATH in a Command Prompt | partial | show %SystemRoot% entries first and keep the real search inside | S | medium |
| Computer policy also for programs under Wine | partial | check in paneless-wine for cmd.exe; mirror policies.json into HKCU Policies\Explorer and Policies\System (today only NoDrives and Comdlg32) | S | medium |
| Policies: TaskPropertyPages, TaskExecution, TaskCreation, TaskDeletion, Intellimenus, StartMenuLogOff | untested | test | S | medium |
| gpresult with local policies set | partial | print the Local Group Policy part from policies.json | S | medium |
| Right: Access this computer from the network, Deny access | greyed | Samba "valid users" and "invalid users" in the global part | S | medium |
| Security Options: LAN Manager level, anonymous connections, secure channel | greyed | Samba "ntlm auth", "client ntlmv2 auth", "restrict anonymous", "client schannel" | S | medium |
| EFS recovery agent | partial | test with a second account | S | medium |
| Wine: home page and search page of Internet Explorer | hollow | write both from inetcpl at logon and at change | S | medium |
| Wine: ODBC drivers | missing | mirror odbcinst.ini and odbc.ini into the registry; Wine's odbc32 uses unixODBC | S | medium |
| Wine: Favorites, Recent, SendTo, Start Menu, Startup folders | partial | links to the real folders; the start menu is mirrored by wine-shortcuts.py (READ) | S | medium |
| sfc /scanonce /scanboot /cancel /enable /quiet /purgecache /cachesize | hollow | /scanonce and /scanboot: systemd oneshot at the next start through paneless-sfc-helper; /cancel removes it; /purgecache: apt-get clean; /cachesize: stored limit | M | medium |
| net user /times | hollow | pam_time.so (present in the machine) with a file written by paneless-lusrmgr-helper, message of msgina at the logon box | M | medium |
| IP Security Monitor (ipsecmon.exe) | missing | swanctl --list-sas and /proc/net/xfrm_stat (strongswan-swanctl in the image) | M | medium |
| Policies: Desktop (hide icons, NoSaveSettings, Active Desktop wallpaper, no properties) | missing | our desktop settings; xfconf lock for wallpaper | M | medium |
| Policies: Network connections (19 NC_*), Offline Files (29) | missing | our ncpa windows and Offline Files; polkit rule for NetworkManager as real protection | M | medium |
| Policies: Internet Explorer (inetres.adm, 93) | missing | Firefox policies (Homepage locked, Proxy, BlockAboutConfig, DisablePrivateBrowsing ...) plus greying in inetcpl | M | medium |
| Security Options: Allowed to eject removable NTFS media, printer drivers, CD-ROM and floppy only for the local user | greyed | polkit rules for udisks2 and cups-pk-helper; udev uaccess for the drives | M | medium |
| Wine: scheduled tasks | missing | bridge from Wine's task files to our task folder at change, as wine-startup.py does for Run keys | M | medium |
| Wine: network adapter | partial | patch in our Wine: name "Local Area Connection" and DHCP flag from NetworkManager | M | medium |
| net use X: /home | hollow | map the home folder from the account's profile page, or Windows' error text if there is none | S | low |
| diskperf -y, -n | hollow | /proc/diskstats always counts; answer as Windows does when counters are already on, or iostats switch in /sys/block/*/queue/iostats by udev rule | S | low |
| start /high /realtime /abovenormal | hollow | rtkit (in the image) or a polkit word for nice -5/-10; realtime better held at high | S | low |
| netsh show helper, show mode, show alias, alias, online, offline, commit, abort, -r | missing | own tables in the program; offline mode: collect and run at commit | S | low |
| debug /? | partial | print the usage | S | low |
| makecab /?, diantz /? | partial | print the usage | S | low |
| pax, posix, os2 | missing | package pax (1:20240817) for pax; os2 has nothing | S | low |
| sysocmgr | missing | open the existing Windows Components Wizard | S | low |
| Policies: MMC permitted snap-ins (about 70) | missing | a check in our mmc by snap-in name | S | low |
| Software Settings (empty node), Folder Redirection | missing | empty node Software Settings | S | low |
| Security Options: Rename administrator and guest account | greyed | the account rename that Local Users and Groups already does | S | low |
| Wine: serial ports | partial | list only ports with a known UART, by HKLM\Software\Wine\Ports | S | low |
| Wine: printers | partial | load the print part once at logon or after a printer change | S | low |
| Wine: drives | partial | same serial number by .windows-serial in drive_c | S | low |
| netsh ras (show user, registeredserver, tracing) | missing | our Incoming Connections (paneless-ras-helper) holds the same users and settings | M | low |
| SQL Server Client Network Utility (cliconfg.exe) | missing | freetds.conf (server aliases, port), which our SQL Server data source needs too | M | low |
| rsm (Removable Storage command line) | missing | our Removable Storage already mounts, ejects and lists drives; same functions by command | M | low |
| Policies: NetMeeting (36), Media Player (5), Windows Update (4), Installer | missing | own NetMeeting and Windows Update read them; Installer ones over wine msiexec NOT TESTED | M | low |
| Internet Explorer Maintenance | missing | title, home page, favorites, proxy through Firefox policies (Homepage, Bookmarks, Proxy) | M | low |
| Right: batch job, increase priority, lock pages, back up files | greyed | cron.deny, limits.d (nice, memlock, rtprio), group backup (Backup Operators already maps to it, SEEN) | M | low |

### Administrative Tools (50)

| Function | Today | Alternative | Effort | Value |
|---|---|---|---|---|
| Backup report overwrites a file of the user | hollow | give the loop variable another name; a test with one skipped file | S | high |
| Backup with System State: the window at the end | hollow | the same one-line repair; then the report lists the skipped files | S | high |
| Clear all Events > "Do you want to save it?" > Yes | hollow | write all events (journalctl -o export or the own evt format, unlimited) before clearing; refuse to clear if the file is not complete | S | high |
| Disable a device: lasts over a restart | hollow | keep the list in /etc and apply it by an udev rule or a boot service that writes driver_override/unbind through the present helper; no package | S | high |
| Task while nobody is logged on | hollow | loginctl enable-linger for the owner of a task, or a system timer with User=; missed run noted in SchedLgU.Txt ("missed"), systemd is there already | S | high |
| System State: what is in the backup | hollow | read System State through a root helper with password; say in the window how many files were skipped | M | high |
| Safe Mode with Command Prompt, Enable VGA Mode: unreadable screen | hollow | cause not found: gfxpayload=1280x800 and gfxmode=1280x800 changed in grub.cfg of the test machine did not help. Try on the Pixelbook first; else leave out nomodeset | M | high |
| Event Viewer: Filter, Find, Save Log File As over the whole log | hollow | read the journal by cursor in pages; hand date, source, type and text of the filter to journalctl (--since, --until, -p, -t, --grep), as systemd is there already | M | high |
| Indexing Service: search in contents, New Directory, Pause | partial | localsearch 3.11.2 with tinysparql (main) or recoll 1.43 (universe) for contents; directories by PRUNEPATHS | M | high |
| Emergency Repair Disk | greyed | stick or folder with /etc, package list, partition table (sfdisk -d), EFI files, own accounts; restore script for the set-up stick; tools are installed (dosfstools) | M | high |
| "When my computer starts" | hollow | system unit WantedBy=multi-user.target with User=, through the helper | S | medium |
| Registry Editor > Print | greyed | mmcprint.py prints already in Device Manager and System Information: print the .reg text of the key | S | medium |
| System Information: Printing | hollow | lpstat/cups through the present printer list | S | medium |
| Counter logs and alerts after logoff or restart | hollow | system units with User=, enabled when the log is started | S | medium |
| Schedule: start at, stop at, new file when full | greyed | systemd timers with RuntimeMaxSec, as in Scheduled Tasks | S | medium |
| Statistics over days in System Monitor | missing | sadf -d turns these files into tables: offer them as log file source | S | medium |
| "Allow the computer to turn off this device to save power" | greyed | power/control=auto by an udev rule through the helper that already writes the wake rule | S | medium |
| Recovery: Run a File, Restart the Computer, first/second/subsequent failure, Append fail count | partial | OnFailure= with an own unit for the file, StartLimitAction=reboot, counter in /run; in the drop-in that exists | S | medium |
| Properties of a disk (right click on the grey box) | missing | menu with Properties, Write Signature for an empty disk; the page exists in Device Manager | S | medium |
| Profile path, logon script, home folder on a server | greyed | logon script: run at the logon by the session (own autostart); path to a server not | S | medium |
| Wake the computer to run this task | greyed | WakeSystem=true in a system timer (rtcwake alarm), helper | S | medium |
| Registry: policies written by hand (NoRun, DisableTaskMgr, LegalNoticeCaption ...) | hollow | show and write the values of policies.json and of the logon message as real keys (as Control Panel\Desktop does: there a change is live), HKLM through the helper | M | medium |
| Uninstall a device | greyed | unbind the driver and a line in /etc/modprobe.d or udev "remove"; Scan for hardware changes brings it back, exactly as Plug and Play in Windows | M | medium |
| Assign a folder as mount point; Remove a drive letter | greyed | systemd mount unit or fstab line with nofail for an additional disk; udisks is there | M | medium |
| Create Partition: extended partition, logical drive; wizard | partial | sfdisk type 5 and logical drives through udisks (partition type parameter); pages of the original wizard | M | medium |
| Certificates: more stores, Find, import into Trusted Root | partial | own store folders; update-ca-certificates through the helper; libnss3-tools (main) for the browser's store | M | medium |
| Groups Guests, Power Users, Replicator; user Guest | missing | real groups with the rights the system can give; Guest as disabled account | M | medium |
| Dr. Watson: crash dump, stack, registers, modules, tasks | greyed | systemd-coredump 259.9 (universe) with coredumpctl and gdb 17.1 (main); or gdb called by the present crash-note; wave file by paplay | M | medium |
| System Information: Audio Codecs, Video Codecs, CD-ROM, Network Protocol, WinSock, Parallel, Program Groups, Print Jobs | missing | codecs: registry of GStreamer through gi, checked: 107 audio and 123 video decoders, 39 and 49 encoders (gstreamer1.0-tools 1.28.2 is installed); /proc/net/protocols (20 entries, checked); /sys, the Start menu, lpstat | M | medium |
| Recovery Console | partial | F8 entry with a shell that knows copy, fixmbr (grub-install), chkdsk, enable, disable, listsvc and the C:\WINNT login | M | medium |
| File Signature Verification lists two files of the image itself | partial | the list OURS of paneless-sfc-helper, which leaves exactly these out | S | low |
| Process > Page Faults/sec of _Total | hollow | sum of the differences of the living processes, not difference of the sums | S | low |
| New Task Wizard: Enter on the first page | partial | default button of the page | S | low |
| Services in the registry: Start, ImagePath | greyed | map Start 2/3/4 to the same helper as the Services console | S | low |
| System Information: Loaded Modules, Drivers | hollow | Loaded Modules from /proc/*/maps (libraries with version by dpkg), Drivers from /sys/module and lsmod with state | S | low |
| New Log Settings From, Save Settings As | missing | .htm file with the settings, as the original; own code | S | low |
| Performance window: Cascade, Tile, Arrange Icons, Add/Remove Snap-in | greyed | the MMC of mmc.exe (mdi.py, mmcauthor.py) has them | S | low |
| Resources by connection | greyed | /proc/ioports, /proc/iomem, /proc/interrupts ordered as a tree | S | low |
| Troubleshooter button | greyed | the troubleshooters of Help | S | low |
| Start parameters | greyed | drop-in in /run with ExecStart plus the words, for one start | S | low |
| Create Partition asks for the password twice | partial | one helper call for table, partition and format; text without /dev | S | low |
| Close Open File, Disconnect All | missing | smbcontrol close-share or ending the connection (Samba 4.23 is installed) | S | low |
| Description of a group | greyed | own file in /etc/paneless beside the group list | S | low |
| Backup options: excluded files for all users, tape, Remote Storage | greyed | excludes for all users: file in /etc by the helper; rest has no device | S | low |
| dxdiag: Disable buttons, sound acceleration, More Help > Override | greyed | Direct3D: value renderer (gdi, no3d) of Wine, found in wined3d.dll; DirectSound: dsound.dll has only HelBuflen, nothing for an acceleration level, so that slider cannot be real | S | low |
| regedit: Split, Connect Network Registry | greyed | Split: keys move Gtk.Paned; network: nothing real behind it | S | low |
| Trace Logs | impossible | trace-cmd 3.3.3 (main) or bpftrace 0.25 (main) on kernel tracepoints: process start and end (sched), disk (block), page faults, TCP; perf from linux-tools-generic (main). /sys/kernel/tracing is there | M | low |
| Task Manager: Debug; USER Objects, GDI Objects, Paged Pool, NP Pool | greyed | gdb 17.1 (main) in a console window; X resources of each client (XRes extension) for USER/GDI | M | low |
| Run as, Set password | greyed | system timer with User= (no password to store), administrator only | M | low |
| dxdiag: Network page, Test DirectPlay | missing | test through Wine's DirectPlay on this computer (loopback) | M | low |

### Control Panel (38)

| Function | Today | Alternative | Effort | Value |
|---|---|---|---|---|
| Regional formats for Windows programs (short date, decimal sign, time) | hollow | Write the same choices to HKCU\Control Panel\International of Wine (sShortDate, sLongDate, sDecimal, sThousand, sTimeFormat ...) | S | high |
| Device Manager Disable is lost at restart | partial | Keep the note in /etc/paneless and let a udev rule or early service unbind again; USB: authorized=0 | S | high |
| Compressed files in another colour; Hide protected system files; Folder windows in a separate process | greyed | All in our own Explorer: colour by file type/attribute, own list of protected names, one process per window | S | high |
| Security zones: levels, Custom Level, Sites lists | hollow | Per zone in paneless.cfg (Firefox 162 chrome code): browsingContext.allowJavascript=false and Services.perms (image, cookie, popup, install). Both tried in the machine: script stopped, came back when allowed | M | high |
| Log on using dial-up connection | hollow | NetworkManager is installed: list system connections of type gsm/ppp/vpn and nmcli con up before the logon; else hide it (setting dialup-enabled=false exists) | S | medium |
| HTML editor choice | hollow | File > Edit and the Edit toolbar button: save the page source and open it in the chosen program (Notepad, Word) | S | medium |
| Memory dump: Small Memory Dump, folder, overwrite | greyed | Small Memory Dump = pstore, already installed and running; copy to C:\WINNT\Minidump by a small root service | S | medium |
| Write an event to the system log; Send an administrative alert | greyed | Service at start: new pstore record gives event 1001 Save Dump in Event Viewer and a message at the next logon | S | medium |
| Game Controllers and Scanners: Troubleshoot | greyed | Open our Help at the matching troubleshooter | S | medium |
| Sound performance: sample rate conversion quality | greyed | PipeWire stream.properties resample.quality in pipewire-pulse.conf.d and client.conf.d (default 4) | S | medium |
| Balance per port | partial | Nothing to add: correct the map row | S | medium |
| Declined Updates | greyed | Own list of hidden updates in Windows Update; 104 brings them back | S | medium |
| Wake the computer to run this task | greyed | systemd user timer with WakeSystem=true, no root needed | S | medium |
| Setting the clock switches internet time off for good | partial | Leave the service on for the next start, or say so in a box with the choice; Windows 2000 had no Internet Time page | S | medium |
| Uninstall a device | partial | Let the wizard call the device helper itself (disable, driver removal) after its question | S | medium |
| Add Fonts box with "Copy fonts to Fonts folder" | partial | Draw fontext 70 with w2kdlg; without the tick make a link instead of a copy | S | medium |
| Never dial / Dial whenever / Always dial, Set Default | hollow | NetworkManager autoconnect of the default connection, and a question when Internet Explorer starts without a network | M | medium |
| Display a notification about every script error; Disable script debugging | hollow | nsIConsoleService gives page script errors with source and line (tried in Firefox 162): IE error box and yellow status bar icon from paneless.cfg | M | medium |
| Content Advisor | missing | CD dialogs msrating.dll 103-358; http-on-examine-response in paneless.cfg cancelled a page with the RTA rating (tried); approved sites by Firefox policy WebsiteFilter; supervisor password | M | medium |
| Certificates... and Publishers... | partial | Our certificate windows (certstores.py, certview.py, CD cryptui 229/130-132) on the store of Firefox: certutil of libnss3-tools or chrome code | M | medium |
| Currency page, and digits, negative, leading zero, list separator, measurement | greyed | Wine registry (S); for Linux programs a user locale made by localedef (2.9 MB, M) | M | medium |
| Scanner and Camera Installation Wizard | partial | Show the devices sane_devices() already finds, name page sti_ci 5002, network scanner by its address in the SANE net configuration; open our Imaging instead of simple-scan | M | medium |
| Task when my computer starts, or while nobody is logged on | partial | loginctl enable-linger for users with such a task, or a system unit with User=; the password page then has a meaning | M | medium |
| Use Internet Explorer for FTP | hollow | Greyed and ticked, with the reason: Firefox has no FTP any more. FTP opens in our Explorer | S | low |
| Newsgroups program | partial | Add news:/nntp: to the mail program if its account type News is there; not checked | S | low |
| FTP and Gopher proxy fields | hollow | Grey: Firefox has neither protocol | S | low |
| Temporary files check box 1449 | hollow | None found; grey | S | low |
| Show friendly URLs | hollow | Our own status bar in ie5 decides what it writes | S | low |
| Show friendly HTTP error messages | hollow | Bind the box to that preference and to our own error page | S | low |
| Close unused folders in History and Favorites | hollow | Own History/Favorites bar closes the other folders | S | low |
| Enable Personalized Favorites Menu | hollow | Same rule as the Start menu personalised menus, in our Favorites menu | S | low |
| Enable offline items to be synchronized on a schedule | hollow | Let our Synchronize part (mobsync) read it | S | low |
| ShowSounds | hollow | It is only a flag in Windows too. Our players could show captions when it is on | S | low |
| MIDI preferred device, Volume, About; Recording Advanced | greyed | List fluidsynth with its sound font (installed) as the MIDI device; volume by its gain | S | low |
| Software sources, mirror | missing | Page in Windows Update that writes the ubuntu.sources mirror from a fixed list | S | low |
| Save As... | hollow | Save the page text as .txt, or grey it | S | low |
| New Window and Favorites | partial | New Window: a second Windows Update window or the home page; Favorites: our Favorites menu | S | low |
| Delete a font that came with Windows | greyed | Copy can work now (copy the file); Delete by hiding it for the user with a fontconfig rejectfont rule | S | low |

### Found on the CD, never listed (47)

| Function | Today | Alternative | Effort | Value |
|---|---|---|---|---|
| .ht, .nfo, .bkf, .cda, .p7s, .p10, .pma .pmc .pml .pmr .pmw, .cat, .crl .stl .sst | hollow | entries in the type table to these programs | S | high |
| Raw Linux names in Services | partial | add the dracut units to services.tsv or hide units that run only at start-up; list Disk Quota once | S | high |
| Type names 'XYZ File' | partial | one table from the CD's INF files (hivecls.inf, shell.inf), 88 lines | S | high |
| reg.exe | missing | own command over the functions of regedit (hives.py) | S | high |
| C:\WINNT\system32 shows Linux programs | partial | list the names of programs.txt with their icons, real Linux files hidden like protected system files | M | high |
| Services of Windows 2000 that are not in the list | missing | alias rows in services.tsv only where a real unit does the work: DHCP Client, Workstation, Remote Access Connection Manager = NetworkManager; RPC = dbus; Protected Storage = gnome-keyring; Removable Storage = udisks2; WMI has no counterpart. Not checked unit ... | M | high |
| Simple Network Management Protocol component | hollow | install snmpd and snmptrapd with it, listen on 127.0.0.1 until a community is set, name them SNMP Service and SNMP Trap Service | S | medium |
| ftype TYPE=command, assoc .ext=type | hollow | write through Explorer's filetypes.py (GIO), read the list from it as well | S | medium |
| grpconv | hollow | own name in programs.txt that ends quietly, before the Linux path is searched | S | medium |
| control ports, control panel, control infrared, control netware, control system | hollow | ports, panel, infrared, netware in the word table; any unknown word opens Control Panel instead of a folder | S | medium |
| Show Desktop.scf and other .scf | hollow | Command=2 Taskbar ToggleDesktop and Explorer to the functions of the Quick Launch bar | S | medium |
| .theme | hollow | open with Desktop Themes and give it a type name | S | medium |
| Services installed later have no Windows name | partial | rows in services.tsv for every package the Components wizard can install | S | medium |
| Linux package names in the wizard | partial | use the CD's words; package name only in the description | S | medium |
| Program paths in Program Files | partial | take the last part of the path for every known name, as for iexplore | S | medium |
| rundll32 entry points | partial | map them to windows that exist: Folder Options, Format, disk copy, certificate viewer, .inf install, scrap viewer | S | medium |
| Print Services for Unix | missing | cups-lpd of cups-bsd, started by a systemd socket; TCP/IP Print Server in Services | S | medium |
| Internet Explorer, Outlook Express, Windows Media Player entries | missing | tick shows or hides icon and Start menu entry, as on the CD | S | medium |
| Screen savers by name (ssmaze.scr, sspipes.scr, logon.scr, scrnsave.scr) | missing | table .scr name to the existing savers with /s, /c, /p | S | medium |
| Create Shared Folder wizard (shrpubw) | missing | own wizard over the sharing helper that Explorer already uses | S | medium |
| dvdplay, internat, sysocmgr | missing | three lines in programs.txt | S | medium |
| System folders' files: C:\WINNT\win.ini, system.ini, explorer.exe, Help, inf; C:\boot.ini | missing | read-only files made at start: win.ini (fonts, ports), boot.ini from the GRUB entries | S | medium |
| Print on .reg .ttf .otf, Record on .wav, Repair and Uninstall on .msi, Test/Configure/Install on .scr, Author on .msc | missing | lines in type-actions.list to regedit /p, Font Viewer /p, Sound Recorder, msiexec /f and /x, the saver table | S | medium |
| Network Monitor Tools component | hollow | own capture window over tcpdump (already installed), or wireshark as the package behind the tick | M | medium |
| Internet Information Services component | hollow | name the two services in services.tsv (World Wide Web Publishing Service), show /var/www/html as C:\Inetpub\wwwroot, small Personal Web Manager window over apache2 | M | medium |
| .evt saved event log | hollow | Event Viewer opens it; libevt-utils, for .evtx python3-evtx | M | medium |
| windiff | missing | own window over difflib, or package meld (kdiff3, diffuse also in the archive) | M | medium |
| netdiag, dcdiag, netdom, nltest | missing | netdiag: own text over ip, resolvectl, ping; the domain ones over net and wbinfo (samba-common-bin, winbind installed) | M | medium |
| Windows 2000 Support Tools (SUPPORT\TOOLS) | missing | as an optional component, own programs; the rows below name the useful ones | L | medium |
| net1 | hollow | point net1 at the same function as net | S | low |
| .job, .que | hollow | open the task's sheet in Scheduled Tasks | S | low |
| Zero-size files | partial | Run uses Explorer's file_type() | S | low |
| assoc list | partial | read the same table as Explorer | S | low |
| accwiz conf dialer progman packager syskey | partial | correct the map row | S | low |
| Fax, NetMeeting, Phone Dialer in the Start menu | partial | correct the map row | S | low |
| IP Security Monitor (ipsecmon) | missing | own window over 'ip xfrm state' and 'ip -s xfrm' (iproute2, installed) | S | low |
| Windows Report Tool (winrep) | missing | own window that gathers msinfo32 text into a .cab (makecab works in the machine), saved locally, sent nowhere | S | low |
| cmd words unknown to Run | missing | Run asks the command table of cmd when programs.txt does not know a name | S | low |
| Explorer names: shell:startup, ::{CLSID}, recent, sendto | missing | CLSID table to the Explorer folders that exist | S | low |
| pviewer, pmon, memsnap, poolmon | missing | own text programs over /proc, as tlist does; poolmon over /proc/slabinfo (administrator) | S | low |
| winhelp, drwatson, regwiz, wabmig, icwtutor, irftp, lights | missing | winhelp = winhlp32, drwatson = drwtsn32, wabmig = the import page of Address Book, icwtutor = Internet Connection Wizard: lines in programs.txt; regwiz and lights have none | S | low |
| .pbk, .rnk | hollow | open Network and Dial-up Connections, import into NetworkManager | M | low |
| SQL Server Client Network Utility (cliconfg) | missing | own window over /etc/freetds.conf and odbcinst (tdsodbc is installed) | M | low |
| depends (Dependency Walker) | missing | own window over objdump and ldd (binutils installed); Windows files through objdump -p | M | low |
| dskprobe | missing | own read-only sector viewer, or ghex, okteta, wxhexeditor | M | low |
| gflags, apcompat, msizap, msicuu, filever, dumpchk, snmputilg, wsremote, remote | missing | filever: own reader of the version block; snmputilg over package snmp; msizap over Wine's uninstaller; others have no counterpart | M | low |
| esentutl, lodctr, unlodctr, odbcconf, mofcomp, winmgmt, mrinfo, rsm, cmstp, ntsd, pax | missing | odbcconf over odbcinst (unixodbc installed), ntsd over gdb, pax is a package of that name; the others have no counterpart | M | low |

### Programs, Internet Explorer, Outlook Express, Office (79)

| Function | Today | Alternative | Effort | Value |
|---|---|---|---|---|
| Send > Page By E-mail and Mail and News > Send Page | hollow | save the page as one HTML part (Firefox saveBrowser / our .mht code turned round) and open the message with -compose body or attachment | S | high |
| Text Size is forgotten | partial | keep the chosen value in a setting of ours and set it again for every page and tab (browser location listener) | S | high |
| Title bar after Refresh | partial | find why the title event is missed after a reload; look first at our own title code | S | high |
| Send > Shortcut to Desktop | missing | write a .url file to the Desktop (our Explorer already knows .url) | S | high |
| Import .dbx (Outlook Express 5/6) | missing | undbx 0.21-4build1 (universe, not installed): .dbx to .eml, then our own import. Tried on a hand-made file only; a file of a real Outlook Express is still needed | S | high |
| 'This application is NOT the default Mail handler' | hollow | ask xdg-mime for paneless-outlook-express.desktop and set that same name | S | high |
| Restricted sites / Trusted sites zones | hollow | docShell/BrowsingContext.allowJavascript per site (in Firefox's own code, used by devtools), cookie permission 'deny' through Services.perms, both from paneless.cfg section 4; downloads refused by the download hook | M | high |
| Narrator has nothing to read in our drawn programs | hollow | give the drawn controls ATK objects with role, name, state and action: once in w2k/common.py, then names per program | M | high |
| On-Screen Keyboard: whole menu bar | missing | menu window over Onboard with gsettings org.onboard (layouts, hover click, sound feedback, force-to-top) or an own keyboard with XTEST (python3-xlib 0.33 is in the archive) | M | high |
| Accept, Tentative, Decline of a meeting | missing | Thunderbird's own iTIP: calItipUtils.sys.mjs / calInvitationUtils.sys.mjs answer through the mail account; OE's three buttons over it | M | high |
| Bass and treble (Advanced Controls) | greyed | PipeWire filter-chain with built-in bq_lowshelf/bq_highshelf, nothing to install. Open: my one attempt to change the gain while it ran had no effect (cause not looked for); restarting the filter with new values works | M | high |
| Move system caret with focus/selection changes | hollow | accessibility.browsewithcaret | S | medium |
| Never dial / Dial whenever / Always dial my default connection | hollow | NetworkManager: connection.autoconnect of the chosen connection, and 'nmcli con up' from the browser start when no network is up | S | medium |
| HTML editor choice and Edit button | hollow | menu item and button that save the page to a temporary file and open the chosen program (Word, Notepad) | S | medium |
| Open in a folder's right-click menu | hollow | show the folder that was right-clicked (show(win, folder)) | S | medium |
| On-Screen Keyboard in the Utility Manager | missing | third entry, same autostart file code | S | medium |
| Use High Contrast mode | greyed | the switch of Accessibility Options in cpl2/access.py | S | medium |
| Subscribe / Unsubscribe in the folder menu | greyed | nsINntpIncomingServer.subscribeToNewsgroup / unsubscribe, already used by the Newsgroups window | S | medium |
| Rules > Junk Mail; Security Labels; Secure Receipt | greyed | Junk: Thunderbird's own filter (mail.server.*.spamLevel). Labels and signed receipts (ESS, RFC 2634): no command for them found in Thunderbird | S | medium |
| Captions | greyed | connect the menu to that code | S | medium |
| Page Setup, Print, Capture to Printer | greyed | GTK/CUPS printing as in Notepad | S | medium |
| What's This? in Office | hollow | let the menu entry do what Shift+F1 already does | S | medium |
| Black text on black in High Contrast Black | partial | BLACK = INK in boxes.py, named in the row | S | medium |
| Newsgroup name shortened | partial | setting mail.server.serverN.abbreviate = false for news accounts | S | medium |
| Security level slider and Custom Level | hollow | let High in the Internet zone switch off scripts, font and file downloads through javascript.enabled, gfx.downloadable_fonts.enabled and the download hook; Low = today's state | M | medium |
| Show friendly HTTP error messages | hollow | own page in place of an empty 4xx/5xx answer, through the page code we already have for network errors (ie5/page.xhtml) | M | medium |
| Disable script debugging; Display a notification about every script error | hollow | console listener (nsIConsoleService) shows IE's yellow status bar mark and the 'errors on page' box; Debug opens Firefox's Debugger | M | medium |
| Content Advisor (Enable, Settings, Ratings, Approved Sites, password) | greyed | Approved Sites = Firefox's own policy WebsiteFilter (Block/Exceptions, present in 162: modules/policies/WebsiteFilter.sys.mjs) written to /etc/firefox/policies by our admin helper, supervisor password hashed; ratings read from RSACi/ICRA meta tags by our page ... | M | medium |
| Encoding list | partial | browser.characterSet is still settable from chrome code (BrowserCommands.forceEncodingDetection only for repair): needs a trial | M | medium |
| Synchronize: Web pages for offline use | partial | 'Make available offline' in Add to Favorites: save page and links to depth 1-3 with wget (presence not checked) into our .mht/HTML store, listed in paneless-mobsync | M | medium |
| Run in secure mode / at the logon screen | greyed | light-locker/greeter: start Magnifier, Narrator, OSK in the LightDM greeter session (greeter config a11y keys) | M | medium |
| Stationery: Apply > More Stationery, Save as Stationery, New Using > Select | greyed | own HTML stationery folder; Thunderbird templates (own sheets, none of Microsoft's) | M | medium |
| Source Edit tabs; Background picture and sound; Send Pictures with Message; Font | greyed | Source Edit: replace the editor's HTML from a text pane; picture: body background with embedded cid part | M | medium |
| Customize Current View, Define Views; Toolbars > Customize | greyed | Thunderbird virtual folders / mailViews terms for views; our toolbar code for buttons | M | medium |
| Links..., Object Properties, Paste Link | greyed | link = path + picture in the RTF (objautlink), refreshed on opening after a question; our scrap code holds the source | M | medium |
| Zmodem, Kermit, Ymodem; more terminal kinds; Input Translation | partial | lrzsz 0.12.21rc (Ymodem, Zmodem with recovery), gkermit 2.01; TTY, VT52, Viewdata, Minitel in our own terminal code | M | medium |
| Mail Merge | greyed | libreoffice-base 26.2.7.3 is in the archive (not installed); our Address Book or an Excel table as source | M | medium |
| Compare Documents, Merge, Accept/Reject | partial | LibreOffice does it already (uno:CompareDocuments); only the window must be ours | M | medium |
| Greyed commands of Excel | greyed | Data > Table: LibreOffice's Multiple Operations; Scenarios: LibreOffice has them; Office on the Web: open a page. Commands not tried | M | medium |
| Newsgroup commands | greyed | ROT13: a few lines of own code; Cancel: Thunderbird's cmd_cancel; Subscribe/Unsubscribe: our window's own code; Combine and Decode: own yEnc/uuencode joining | M | medium |
| Insert Object kinds, Create from File as link, Display as Icon | partial | add Word, Excel, PowerPoint, WordPad documents, MIDI, Media Clip as our own objects that open their program; python3-olefile is installed | L | medium |
| Always expand ALT text for images | hollow | user-style rule through the style sheet service already used for colours: img[alt] without picture shows full size text | S | low |
| Enable Personalized Favorites Menu | hollow | visit counts from places.sqlite, the chevron code of paneless-startmenu | S | low |
| Enable offline items to be synchronized on a schedule | hollow | make paneless-mobsync's timers read it | S | low |
| Close unused folders in History and Favorites; Show friendly URLs | hollow | our own side bar and status bar code (ie5/iebar.sys.mjs): one open folder at a time; short address in the status bar | S | low |
| Page transitions, hit counting, Install On Demand, image dithering, UTF-8 URLs | hollow | none in Firefox 162; show them like the 'fixed' ones: state as it really is, with the message on a click | S | low |
| Use Internet Explorer for FTP | hollow | set x-scheme-handler/ftp to our Explorer (gvfs opens ftp:// already) or to the browser's message | S | low |
| New > Post, Internet Call; Contact opens only the Address Book | missing | start Outlook Express -compose news, -oe-vcard, and conf | S | low |
| Go To list of visited pages | partial | session history entries of the tab | S | low |
| Tip of the Day; For Netscape Users | greyed | own help topics in paneless-help | S | low |
| Combine and Decode | greyed | join message/partial or numbered uuencode parts in Python/JS, own code | S | low |
| Cancel Message, ROT13 | greyed | Thunderbird's own cancel command (cmd_cancel in mailWindowOverlay.js); ROT13 = ten lines | S | low |
| Synchronization Settings: Don't Synchronize, New Messages Only, Headers Only; Mark for Offline | partial | folder flag Offline/CheckNew and msgHdr flag Offline (nsMsgFolderFlags) of Thunderbird | S | low |
| Select Newsgroups; Move/Copy to Folder, Delete and Save Attachments in a new message | greyed | newsgroup list window that exists for Newsgroups...; attachments bucket save | S | low |
| Free Stuff, Upgrade, Questions, Feedback, Online Support, Get a Camera | missing | Questions and Support: own help topics; Camera: list of cameras from paneless-camera | S | low |
| Chat (winchat.exe) | impossible | own two-pane window over NetMeeting's link code (nm/link.py, chat.py), found by Avahi | S | low |
| Color Management | greyed | colord 1.4.8 and lcms2 2.17 are installed: embed or convert to a chosen ICC profile | S | low |
| .hlp files: Annotate, Bookmark, History | partial | Wine 10.0 is installed; which of the three its viewer has must be looked at | S | low |
| Assign Macro on a chart; Chart Window | greyed | macro: event binding of the shape (OnClick) through UNO as for buttons; no chart window | S | low |
| An open window of ours after an update | untested | test only | S | low |
| Saved .accdb and message RTF | partial | mdbtools 1.0.1 is installed; .accdb needs a sample; RTF text in .msg: decompress LZFu in own code | S | low |
| Map row out of date: Symbol, Format Cells, Page Setup | partial | correct the row in the map | S | low |
| Troubleshooting log: Mail | hollow | write the messages of mailnews.pop3/smtp/imap to Pop3.log, Smtp.log, Imap4.log in the store folder through a console listener | S | low |
| Get Next 300 Headers | greyed | number from the setting; Thunderbird's cmd_getNextNMessages | S | low |
| New Folder and Delete on a newsgroup; Reply to Group without a message | untested | grey them as Outlook Express did | S | low |
| Newsgroups program is blank | partial | default x-scheme-handler/news to paneless-outlook-express.desktop | S | low |
| COM number of a modem | partial | use the chosen number first | S | low |
| Explorer Bar > Folders, Tip of the Day; Discuss bar | missing | Folders: our Explorer's tree in the side bar; Tip: own text list (tips of IE are Microsoft's text, short own ones). Discuss needs an Office server extension that no longer exists | M | low |
| Radio bar | greyed | bar that plays an address (HTTP/ICY) through our Media Player code; station list = the user's favourites, no directory service | M | low |
| Import Mail / News Account Settings | greyed | own reader for .iaf files; the format must be looked up first | M | low |
| Options not usable (send receipts secure, read fonts, encodings, spelling details, store folder) | greyed | store folder: mail.server.*.directory with a copy step; spelling: extensions.spellcheck.*; fonts: font.name.* | M | low |
| Go To markers, Language, Preview, More Information | greyed | chapters through GStreamer TOC, playbin current-audio for Language, 10 seconds per entry for Preview, ASX MoreInfo/Banner tags | M | low |
| Advanced: protocols, Change...; hardware acceleration | greyed | rtspsrc/souphttpsrc settings (proxy, UDP or TCP, ports); acceleration = VA decoders on or off by rank | M | low |
| Import Bitmap Font, IME table, IME Link | greyed | BDF/PCF/FON reader in own code for the font; IME parts not | M | low |
| Merge in My Briefcase | partial | text files: three-way merge with diff3 (diffutils, installed) against a stored base copy; Word files through LibreOffice's Merge | M | low |
| Versions | greyed | own versions beside the document: copies in a hidden folder, list with date and comment in Office's window | M | low |
| Chart menus as in Microsoft Graph | partial | own menu file for the chart module per host program | M | low |
| Greyed commands of PowerPoint | greyed | Pack and Go: copy presentation and linked files into one folder or zip; narration: our Sound Recorder code, one sound per slide | M | low |
| Conference: New, Leave, Names, Video size | greyed | NetMeeting's own conference code (nm/) as the real part | L | low |

### Explorer and network (59)

| Function | Today | Alternative | Effort | Value |
|---|---|---|---|---|
| Delete on a share in the list of a computer | hollow | FIRST grey Cut, Delete, Rename for shares (get_parent() is None); only then try/finally around the worker with finish() and an error, and pass the Cancellable into _rm_tree (it gets None). WARNING, read in the code: repairing only the crash would let Delete ... | S | high |
| VPN page: use default gateway on remote network | missing | ipv4.never-default of NetworkManager; header compression only for PPP | S | high |
| Computers near me: be visible to newer Windows | partial | wsdd 0.8 (main), only while a folder is shared | S | high |
| Encrypting a file of another owner hangs | hollow | Read every waiting line (os.read, own split); on Cancel close stdin and end the child | S | high |
| Summary page of a file | missing | Own page: text files in user xattrs (user.xdg.comment, user.xdg.tags, user.dublincore.*), Office files in their own properties (zip XML; OLE read only), pictures/music by existing readers | M | high |
| Security page of a printer | missing | CUPS allow/deny user lists (users and @groups) for Print; Manage rows shown fixed for administrators | M | high |
| Configure opens the whole Device Manager | partial | Open the device's own Properties, page Advanced (netcfgx 1505) with property and value over ethtool (installed): speed, duplex, Wake on LAN, offloads | M | high |
| TCP/IP filtering | greyed | Own table inet w2kfilter, written by a helper from port numbers only, loaded by an own service (nftables 1.1.6 installed) | M | high |
| VPN by L2TP/IPSec, dial out | missing | Own helper: only host, user, secret, key (secrets over stdin, control characters refused), encryption from a list; writes its own root-owned files in /run; pppd with fixed options, no plugin, connect or script; create = auth_admin. Not network-manager-l2tp | L | high |
| Search slow files | hollow | Leave out network, removable and offline places unless ticked (Gio.Mount, /proc/mounts) | S | medium |
| Printer "Shared as" shown although nothing is shared | hollow | Show shared only when printer-is-shared AND _share_printers=1 | S | medium |
| Version page of .exe and .dll | missing | Own PE resource reader (the .exe icon code already reads resources) | S | medium |
| Document schedule Only from .. To | greyed | IPP Set-Job-Attributes in cupsipp.py; the end time needs a hold by timer | S | medium |
| Allow Indexing Service to index | greyed | PRUNEPATHS in /etc/updatedb.conf through a helper (plocate is installed with its timer) | S | medium |
| Hide protected operating system files | greyed | List: dot files of the system kind (.config, .cache, .local) stay hidden while ticked, even with Show hidden files | S | medium |
| Links, Radio, Tip of the Day | greyed | Links: folder Favorites\Links exists, same bar as in Internet Explorer; Tips: text of our own; Radio: needs stations from outside | S | medium |
| Problem with Shortcut, nearest match | missing | Search by name, size and date with plocate | S | medium |
| Too big for the Recycle Bin; long names | missing | Only when the trash of a volume cannot take the file: ask before removing at once | S | medium |
| Do not try to restore the connection | missing | Box that sets "reconnect": false in mapped-drives.json | S | medium |
| Firewall window | missing | TCP/IP filtering above is the place for it; sharing should open 445 when ufw is active | S | medium |
| Logon without a password | partial | Try in a test machine with a snapshot | S | medium |
| Make Available Offline on a share not opened yet | partial | Mount the share first (mount_enclosing_volume, with the password window) as Open does | S | medium |
| Print documents only from .. to .. | greyed | systemd timer pair written by the print helper | M | medium |
| Rename a printer | greyed | CUPS has no rename: lpadmin copy of URI, PPD and options, then remove the old one, only with an empty queue | M | medium |
| Install and Uninstall a component | greyed | List of real parts: File and Printer Sharing (samba), later NetBIOS/WINS; Uninstall = switch off for all cards | M | medium |
| WINS servers | greyed | smb.conf "wins server", nsswitch "wins" (libnss-winbind has libnss_wins.so.2) | M | medium |
| NetBIOS over TCP/IP: DHCP, enable, disable | greyed | disable netbios in smb.conf plus nmbd.service; show "Disable" as long as nothing is built | M | medium |
| Advanced Settings: adapters and bindings | greyed | Order of connections = ipv4.route-metric and ipv6.route-metric; provider order fixed | M | medium |
| Check Disk: scan for bad sectors | greyed | badblocks read only, e2fsck -c for other ext4 disks, fsck.fat -t (dosfstools); C: at next start | M | medium |
| Directory in Entire Network; Find in the Directory | missing | Read-only LDAP with the user's Kerberos ticket: python3-ldap 3.4.5 or ldap-utils 2.6.13, both main; the test domain exists | L | medium |
| Custom, Statistics, Contents pages of a document | missing | Same reader as Summary; read only for Statistics and Contents | S | low |
| Bidirectional support | greyed | Option usb-unidir for USB queues; greyed for others | S | low |
| Beep and notify for remote documents | greyed | CUPS event subscriptions (job-completed, printer-stopped) read by the existing printwatch.py | S | low |
| Notify after printing (document) | greyed | Same subscription | S | low |
| Troubleshoot after the test page | partial | Open the existing troubleshooter of Help | S | low |
| LPR byte counting, SNMP status | partial | LPD URI option reserve/order; the CUPS snmp backend. Package snmp 5.9.4 in main | S | low |
| Append parent suffixes; suffix in DNS registration | greyed | Parent suffixes: add them to ipv4.dns-search; registration: nsupdate (bind9-dnsutils) in a domain | S | low |
| Operator-Assisted Dialing | greyed | Dialler without number, ATD when the user clicks | S | low |
| Launch folder windows in a separate process | greyed | Start explorer.py per window when ticked | S | low |
| Work Offline in Explorer | greyed | Use the same switch, visible in both | S | low |
| Search Warning, Program Not Found, Install Program As Other User | missing | Program Not Found with Browse; Install As Other User over the existing runas | S | low |
| Wrong or several names | missing | Own dialog in the existing chooser | S | low |
| WireGuard | untested | Remove the old row | S | low |
| NFS | untested | nfs-kernel-server inside a test machine as root | S | low |
| Confirm open after download, Browse in same window | greyed | Confirm: keep per type and give it to the browser's download rules; Browse in same window: grey stays | S | low |
| Enter in the list of allowed users | partial | Enter to the default button, Space for the tick | S | low |
| Send To > Mail Recipient without a mail account | partial | Open the message with the attachment also after Cancel | S | low |
| Client for Microsoft Networks tick | hollow | nftables rule in an own table: drop outgoing TCP 445 and 139 on that card, by a helper with its own polkit action | M | low |
| Printer pooling | greyed | CUPS class behind the same name | M | low |
| Forms: create, delete, save | greyed | CUPS custom sizes (Custom.WxH) kept in a list of ours and offered in Page Setup | M | low |
| Server ports: Add, Delete; drivers: Add, Remove, Update | greyed | Add Port through the existing port dialog of the Add Printer wizard (AppSocket, LPD); drivers belong to packages | M | low |
| Colour Management page of a printer | missing | colord (device and profile), colourprof.py already exists for the screen | M | low |
| LMHOSTS lookup and Import | greyed | /etc/samba/lmhosts for Samba programs only; for all programs entries would have to go to /etc/hosts | M | low |
| Dial-up Preferences and autodial | greyed | NetworkManager connection.autoconnect per location plus a small watcher that asks before dialling | M | low |
| L2TP with a certificate | missing | swanctl loads the key over vici from the helper, so NetworkManager's copy is not needed | M | low |
| Direct cable connection | partial | pppd over a null modem cable, testable with two QEMU serial ports | M | low |
| Entry deletion with files (quota) | missing | List the files of the user on the volume: Delete, Take Ownership, Move, by the quota helper | M | low |
| HTML template of a folder | greyed | Fixed templates of our own without scripts (Standard, Classic, Simple) | M | low |
| Dial-up: terminal window, script, modem speed page, change expired password | partial | Modem page over ppp options (speed, flow control); scripts would run commands as root through pppd connect: own narrow interpreter for .scp needed | L | low |

## Needs a decision (84)

### Command Prompt, policies, Windows programs (12)

| Function | Today | Alternative | Effort | Value |
|---|---|---|---|---|
| 16-bit programs: mem, exe2bin, forcedos and DOS programs in general | missing | package dosbox-x (candidate 2026.01.02) or dosbox 0.74-3 in the image; mem: print the DOS memory table of that machine | M | high |
| Scripts (Startup/Shutdown) | missing | systemd oneshot units that run scripts from C:\WINNT\System32\GroupPolicy\Machine\Scripts; own dialog Add/Edit/Remove/Up/Down | M | high |
| IP Security Policies on Local Machine | hollow | strongSwan is in the image: the three policies, Assign/Un-assign, rules, filter lists and filter actions as swanctl trap policies; Block and Permit as nftables rules (nftables in the image) | L | high |
| Wine: services | missing | write start type and names of our services table into HKLM Services at logon; running state needs a small proxy service | L | medium |
| rasautou, runonce, regwiz, internat | missing | rasautou: automatic dialing page if it exists; runonce: wine-startup.py; regwiz: nothing to register with | S | low |
| chkntfs /t:seconds | hollow | a wait with key check before the scheduled check at start; the check itself already works | M | low |
| ping -r and -s | hollow | IP options over a raw socket (IP_OPTIONS); needs cap_net_raw in a small helper | M | low |
| net user /workstations /profilepath /countrycode | hollow | workstations has a meaning only in a domain; profilepath like the Profile page; countrycode: locale of the account | M | low |
| 16-bit Windows programs and winhelp.exe | missing | winhelp could open the existing help viewer; 16-bit Windows programs need a Wine with 16-bit parts | M | low |
| Windows Report Tool (winrep.exe) | missing | collect msinfo32 data into a .cab file; sending has no address any more | M | low |
| ntsd, odbcconf, wextract, proquota | missing | ntsd: gdb or winedbg; odbcconf: paneless-odbc-helper | M | low |
| Enterprise Trust | missing | list of trusted certificates in the user's store as certmgr.msc keeps it | M | low |

### Administrative Tools (24)

| Function | Today | Alternative | Effort | Value |
|---|---|---|---|---|
| Audit files and folders | partial | auditd | S | medium |
| dxdiag: Test Direct3D, hardware half | untested | test on the Pixelbook | S | medium |
| System State: restore to its original place | partial | restore at the next start by a boot service before the services, as Directory Services Restore | M | medium |
| Shared Folders: C$, ADMIN$, IPC$ | missing | IPC$ as line of the running Samba; C$ only for administrators | S | low |
| ODBC drivers for servers | missing | install both with the image | S | low |
| Telnet Server Administration | missing | none | S | low |
| Security Templates, Security Configuration and Analysis | partial | see folder cmdpolicy | S | low |
| Who may do what (polkit) | partial | see folder cmdpolicy | S | low |
| Group Policy of the domain | partial | see folder cmdpolicy | S | low |
| Log size and "Overwrite events" for each log | hollow | journald namespaces (LogNamespace=) or an own store for the Security Log; systemd is there already | M | low |
| Binary and Binary Circular log file | missing | own ring file, or sysstat's sa files (sysstat 12.7.7 is installed) | M | low |
| Log On page: this account, password | greyed | drop-in User= like the present recovery drop-in, with a test start and automatic way back | M | low |
| Removable Storage: media pools, prepare, clean, enable, requests | greyed | own SQLite database of the media (label, serial, pool, state), pools only sort; eject and blank discs with the present tools; mtx (main) for a changer | M | low |
| WMI Tester (wbemtest) | missing | own window over Wine's wbemprox (WQL query shown as table); Wine 10 is installed | M | low |
| Request New Certificate, Renew | missing | openssl request file (installed); certmonger 0.79 (universe) for a company's authority | M | low |
| Memory dump (Write Debugging Information) | greyed | kdump-tools 1.10.7 and linux-crashdump (main) | M | low |
| Driver Verifier | missing | window that puts slub_debug=FZPU into the start line for chosen drivers | M | low |
| Update Wizard Uninstall, Windows Report Tool | greyed | Update Wizard Uninstall: list of the last package changes with way back (apt history); Report Tool: compressed report file | M | low |
| syskey | partial | systemd-cryptenroll or cryptsetup luksChangeKey for a disk that is encrypted already | M | low |
| regedt32: Auditing, Load Hive, Unload Hive, Select Computer | partial | Load Hive: none ready, reg.exe of Wine has no load (checked); auditing none | M | low |
| LVM, encryption of an additional disk | missing | cryptsetup is there for opening; format with encryption through udisks | M | low |
| Hardware profiles | greyed | a profile as a named set: list of disabled devices and services, chosen by a kernel word in the start menu (grub entry), applied by a boot service. Needs the lasting Disable above | L | low |
| Dynamic disks: spanned, striped, mirrored, RAID-5, extend, upgrade | missing | lvm2 2.03.31 or mdadm 4.5 (both main), udisks2-lvm2 2.10.91 (universe) for ADDITIONAL empty disks only; never the system disk | L | low |
| Public Key Policies, IP Security in Local Security Policy | partial | see folder cmdpolicy | - | low |

### Control Panel (17)

| Function | Today | Alternative | Effort | Value |
|---|---|---|---|---|
| Standby and waking in the test machine | untested | Start the test machine with HC=qemu-xhci,msi=on,msix=off | S | high |
| Bluetooth | untested | bluez is what stands behind it | S | high |
| Brightness slider | untested | xfce4-power-manager | S | high |
| Install New Font: for everybody | partial | Root helper that copies to /usr/local/share/fonts and runs fc-cache | S | medium |
| Window scaling (HiDPI) | partial | none new | L | medium |
| Enable page hit counting | hollow | browser.send_pings | S | low |
| Driver Signing: Block | greyed | Block = kernel parameter module.sig_enforce=1 through the start-up helper; Warn = kernel default; Ignore has no counterpart | S | low |
| Audio CD, camera, blank disc | untested | none needed | S | low |
| Compose key | greyed | XKB option compose:ralt or menu | S | low |
| Enable Profile Assistant; My Profile | hollow | extensions.formautofill.addresses filled from the own card of the Address Book | M | low |
| Memory dump: Kernel and Complete | greyed | kdump-tools 1:1.10.7ubuntu3 with kexec-tools 1:2.0.32-3ubuntu1, makedumpfile 1:1.7.7-1 | M | low |
| SerialKey devices | greyed | Own small GIDEI reader on a serial line sending keys by uinput; testable with a virtual serial line | M | low |
| Scanner events, logging, port settings, Remove, Troubleshoot | greyed | scanbd 1.5.1-7build1 (pulls openbsd-inetd, tcpd) or an own poller with python3-sane 2.9.2-1build2 that lets go of the scanner when a program scans | M | low |
| Game Controllers: Add, Remove, port driver | greyed | Add = inputattach as a service on the chosen COM port; CD dialogs joy 119, 4099 | M | low |
| Print server: Forms, add/delete Ports, Drivers | partial | Forms = CUPS custom media; Ports = device URIs of our own list; Drivers = lpinfo -m | M | low |
| Add a new device from a list | partial | List only what really needs a hand: serial joystick (inputattach, installed), network printer and scanner, modem; each opens its own wizard | M | low |
| Hardware Profiles | greyed | Profile = list of disabled devices and services; choice in the start menu (GRUB entry with paneless.hwprofile=), early service applies it; CD dialogs sysdm 106-110 | L | low |

### Found on the CD, never listed (11)

| Function | Today | Alternative | Effort | Value |
|---|---|---|---|---|
| FTP Server, SMTP Service, Personal Web Manager, IIS Snap-In, Documentation, FrontPage extensions | missing | vsftpd for FTP, postfix (local only) for SMTP; snap-in is an own console; FrontPage extensions have no counterpart | L | medium |
| .wsh, .wsf, .vbe, .jse | partial | keep the protection, give the names of the CD | S | low |
| Pinball | partial | unchanged | S | low |
| Simple TCP/IP Services | missing | openbsd-inetd (has the internal services except quote of the day) or xinetd | S | low |
| ksetup, ktpass | missing | krb5-user | S | low |
| Smart Card, Smart Card Helper | missing | pcscd, opensc; logon through libpam-pkcs11 | M | low |
| RIP Listener | missing | frr (ripd) in listen-only mode, or bird2 | M | low |
| Driver Verifier Manager (verifier) | missing | kernel switches kasan and slub_debug need another kernel or a start option; only slub_debug works with the stock kernel (not tested) | M | low |
| winchat, ddeshare, NetDDE | missing | Chat between two of our own machines over TCP would be an own invention | M | low |
| ldp, adsiedit, repadmin, replmon, movetree, dsacls, dsastat, sidwalk, dfsutil, dnscmd | missing | ldap-utils, ldb-tools, python3-ldap3 for ldp; the rest manages a Windows 2000 Server | L | low |
| Setup Manager and Sysprep (DEPLOY.CAB) | missing | Setup Manager could write an autoinstall answer file for our own stick; the set-up's format was not read | L | low |

### Programs, Internet Explorer, Outlook Express, Office (10)

| Function | Today | Alternative | Effort | Value |
|---|---|---|---|---|
| Playing a DVD, its menus, languages and ratings | hollow | gstreamer1.0-plugins-bad 1.28.2 (universe). Tried: after installing it the same disc opened with its own menu picture, without the /dev/dvd link. Choosing in the menu and ratings were not tried | S | medium |
| Profile Assistant (My Profile, share with sites) | partial | Firefox address autofill (extensions.formautofill.addresses.*) filled from our own Address Book card | M | medium |
| Normal and Outline view, buttons at the scroll bar | missing | own row; Normal = Web view without page edges, Outline = Navigator | M | medium |
| Intranet sites: three check boxes and Advanced | hollow | network.automatic-ntlm-auth.trusted-uris and network.negotiate-auth.trusted-uris: automatic logon in the intranet zone is what the zone did | S | low |
| Address Bar can be switched off | greyed | hide our address row; Alt+D and Ctrl+O still open the Open box | S | low |
| Show Related Links | greyed | Wayback Machine or a search for related:address | S | low |
| Identities and the Address Book's Switch Identity | partial | row is out of date. Identity password: needs an own check before the profile opens; it would protect nothing on disk, as in 2000 | S | low |
| Internet button with its three entries | hollow | libdiscid0 0.6.5, cd-discid 1.4, python3-musicbrainzngs 0.7.1 (all in the archive) | S | low |
| Share, Connect, Permissions, Auditing, Owner | greyed | own service between two Paneless 2000 machines, pages as files in a shared folder | M | low |
| Comments pane at the bottom | partial | own pane that reads the text fields of type Annotation through UNO | L | low |

### Explorer and network (10)

| Function | Today | Alternative | Effort | Value |
|---|---|---|---|---|
| File system says NTFS | partial | NTFS everywhere: cmd/wincmd line 2885, admintools/volumes.py line 18 FS_NAMES, systools/st_common.py line 79, diskops.py line 20, setup_engine.py line 194, defrag.py line 390; then convert must answer "already NTFS". EXT4 everywhere: only driveprops.py line ... | S | medium |
| Phones and cameras | untested | Needs a real phone | S | medium |
| BitLocker disk | untested | Needs a disk made by a newer Windows | S | low |
| Mobile broadband | untested | ModemManager needs hardware | S | low |
| Keep printed documents | greyed | PreserveJobFiles is for all printers: only honest when shown for all, or own per-job copy | M | low |
| MS-DOS program pages (PIF) | missing | Font, Memory, Screen, Misc for DOSBox if one is in the image; not checked | M | low |
| Desktop search index | greyed | plocate for names; contents: localsearch, availability not checked | M | low |
| IP security per connection | greyed | Three built-in policies (Client, Server, Secure Server) as fixed swanctl files, chosen by a helper (strongswan-swanctl 6.0.4 installed); design not tested | L | low |
| Incoming calls by modem, callback | greyed | mgetty is another program to be checked; pppd with fixed options | L | low |
| Roaming and mandatory profiles | partial | Copy of a fixed list of settings folders at logon and logoff from the domain share | L | low |

## Not possible, or not honestly (44)

### Command Prompt, policies, Windows programs (10)

| Function | Today | Alternative | Effort | Value |
|---|---|---|---|---|
| Account policy: Store password using reversible encryption | greyed | cannot, deliberately: it would weaken a protection | S | low |
| Wine: installed programs | partial | cannot usefully, no program needs it | S | low |
| rsh, rcp, mode com1, irprops.cpl, DCOM pages | partial | cannot more: the rest needs a server or a port that is not there | S | low |
| netsh routing ip show, dhcp, wins, aaaa | missing | cannot except routing, there is no server to manage | M | low |
| Driver Verifier Manager (verifier.exe) | missing | cannot, the shipped kernel has no such checks | M | low |
| Database Utilities (esentutl.exe) | missing | cannot in full, only reading exists | M | low |
| lodctr, unlodctr | missing | cannot, no counter registry behind Performance | M | low |
| mrinfo, routemon | missing | cannot, no package and practically no such routers left | M | low |
| wbemtest, mofcomp | missing | cannot truthfully before WMI sees the real system | L | low |
| Wine: WMI printer, drive data | partial | cannot at reasonable cost | L | low |

### Administrative Tools (8)

| Function | Today | Alternative | Effort | Value |
|---|---|---|---|---|
| Resources by hand | impossible | cannot: the firmware assigns them | S | low |
| Driver Signing Options | greyed | cannot: a choice would weaken a protection; look only is possible | S | low |
| AT Service Account | greyed | cannot: reason holds | S | low |
| Registry size limit | impossible | cannot: there is no limit | S | low |
| Administrative Tools folder | partial | cannot: nothing real behind the missing links | S | low |
| WMI Control: Logging, Backup/Restore, Security | greyed | cannot: no repository that could be backed up | M | low |
| Component Services, COM+ applications | impossible | cannot: no COM+ catalog in Wine | L | low |
| ODBC: Retry Wait Time, custom trace DLL, Visual Studio Analyzer | greyed | cannot: unixODBC has no such setting | - | low |

### Control Panel (6)

| Function | Today | Alternative | Effort | Value |
|---|---|---|---|---|
| Java console, logging, JIT; image dithering; page transitions; expand ALT text; move caret; UTF-8 URLs; Install On ... | hollow | cannot: nothing behind them; grey them so they do not look alive | S | low |
| Sound performance: hardware acceleration | greyed | cannot: one of four steps is real | S | low |
| Telephony providers: Add, Remove, Configure | greyed | cannot: nothing to add | S | low |
| Manufacturer and model list | partial | cannot: nothing to choose | S | low |
| Fax e-mail notice | greyed | cannot: no mail server without the user | M | low |
| Roaming profile (Change Type), New Certificate | greyed | cannot without a domain | L | low |

### Found on the CD, never listed (6)

| Function | Today | Alternative | Effort | Value |
|---|---|---|---|---|
| gpedit faxserv ciadv ntmsmgr wmimgmt | partial | cannot for comexp, there is no COM+ | S | low |
| fax.cpl, odbccp32.cpl | partial | cannot for irprops, no infrared part | S | low |
| dcomcnfg | partial | cannot for Component Services, there is no COM+ | S | low |
| Message Queuing Services | missing | cannot, no program here speaks MSMQ | L | low |
| Script Debugger | missing | cannot, no counterpart | L | low |
| wbemtest, wmic-like queries | missing | cannot, there is no WMI | L | low |

### Programs, Internet Explorer, Outlook Express, Office (3)

| Function | Today | Alternative | Effort | Value |
|---|---|---|---|---|
| Java console, Java logging, JIT compiler | hollow | cannot: only the honest display | S | low |
| Hotmail sign up | greyed | cannot as it was: the referral service is gone | S | low |
| Command Line, Links, Object | greyed | cannot: refused for safety and the reason still holds | S | low |

### Explorer and network (11)

| Function | Today | Alternative | Effort | Value |
|---|---|---|---|---|
| Compress contents to save disk space | greyed | cannot honestly on EXT4; owner decides on the image | L | medium |
| Spool options, hold mismatched, spooled first, print processor, advanced features | greyed | cannot: CUPS always spools | S | low |
| RPC Service page of the Client | greyed | cannot: DCE locator has no counterpart | S | low |
| Compressed files in another colour | greyed | cannot on EXT4 | S | low |
| Administrative shares C$ | impossible | cannot: safety, reason still holds | S | low |
| Recycle Bin maximum size | greyed | cannot: owner's decision | S | low |
| CD that starts by itself | partial | cannot: owner's decision | S | low |
| ISDN, X.25, callback, multilink | impossible | cannot: nobody offers the other side; correct the reason | L | low |
| Incoming connections by PPTP | missing | cannot: unsafe and no package | L | low |
| NetWare | impossible | cannot: no client exists | L | low |
| Use DDE in a file type action | greyed | cannot: no DDE outside Wine | L | low |

