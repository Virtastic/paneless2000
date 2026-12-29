# consoles: what was looked at (release 22, 29 December 2026, two passes)
Compared: 46 programs and libraries of the CD (menus, dialogs, strings) with the code and with menus and nodes read out of the running windows:
regedit, regedt32, Device Manager, Services, Event Viewer, Disk Management, Performance, Computer Management, Certificates, Shared Folders.
Listed: 82 functions in FINDINGS.tsv. Only what is open or untrue is listed, not what works.

First pass, looking at the real system:
- works: service recovery, pause; indexing stop; log size (one setting for all); Performance Options; Dr. Watson; task while logged on; disk create, format,
  mark active; Registry desktop value; backup normal and incremental, restore (engine); Task Manager end, priority, affinity; users and groups (helper)
- works, but gone after a restart: device disable, alert, counter log
- **does not work**: task while logged off; task "when my computer starts" waits for the logon; policy NoRun by hand; Registry Print (map says works)

Second pass:
| test | result |
|---|---|
| Backup report with a skipped file (engine) | **report written over the skipped file** |
| Backup window with System State | **cannot be closed at the end; 39 files missing, shadow among them** |
| Restore through the window | works: deleted file back, same md5 |
| Event Viewer: Clear all Events > Yes, save | **18,355 events, 1,500 saved, rest lost** |
| System Monitor against /proc, sar, iostat, df | agrees (CPU 26.3 / 26.4, disk 43.5 / 42.7 MB/s, memory, up time); _Total page faults 0 |
| sfc: altered xkill | works: found, put back identical |
| sigverif window | works, but lists two files of the image itself |
| Disk Cleanup by mouse | works: Recycle Bin and package cache emptied |
| Defragmenter (helper) | works: analyze, TRIM 24.7 GiB |
| New share by mouse | works: smbd on, in testparm and Shared Folders; two password questions |
| mmc: snap-ins, taskpad, task, save, reopen | works; Enter dead on one wizard page |
| ODBC (functions of the page) | works: SQLite source read with isql |
| dxdiag Sound, Direct3D by processor | works, "All tests were successful"; Music: player ran, result page not read |
| dxdiag DirectDraw | started, broken off by my own key press; no result |
| F8: Boot Logging | works |
| F8: Command Prompt, VGA Mode | start, **screen unreadable in the virtual machine** |
| Create Partition refused in pass 1 | fault of the test (no password window in the root console), not of the product |

Not reached: scheduled backup job, Defragmenter and ODBC windows by mouse, dcomcnfg, F8 Safe Mode and with Networking, syskey on an encrypted disk,
anything on the Pixelbook itself. No row says "to check" any more: packages with apt-cache, settings in the libraries of the machine.
