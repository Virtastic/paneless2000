# Round 20, consoles, cmdline, programs

Whole files: `rootfs/<part>/rootfs/...`, one patch per part in `patches/` (`patch -p1`, dry run clean against the tree of 2026-12-27).
`rootfs/rootfs/` is the project's top-level `rootfs/`: it holds the twin of oesweep's `ie5.sys.mjs`, both must be the same.

## Files
- **admintools**: snap_secpol, snap_events, regedit + new hives (registry files), new snap_index (Indexing Service), snap_misc, mmc (F1 and help topics), w2klist, helper, polkit policy, dlg/wsecedit, dlg/regedit
- **cmd**: cmdlang, wincmd, winnet, wintools. **shellnet**: driveprops, share helper. **toolsreal**: lusrmgr helper. **wine**: winprogs. **filedlg**: Export range, request
- **apps2** wordpad, new ole.py, packager.py, `paneless-packager`, dlg/packager; **appsreal** rich.py
- **accessories**: new progman.py, mplay32.py, `paneless-progman`, `paneless-mplay32`, dlg/progman, dlg/mplay32, desktop file
- **shell3** programs.txt (packager, progman, mplay32, mplayer); **startmenu** smedit.py
- **oesweep + top-level rootfs** ie5.sys.mjs; **logon-browser/firefox** paneless.cfg; **linuxapps** paneless-mht
- **everyday**: paneless-help, contents.txt, 17 new topics; **systools** mmc.py (Disk Defragmenter's help)

## Order and care
1. The parts may be copied in build.sh's usual order; no new package.
2. New programs need mode 755: paneless-packager, paneless-progman, paneless-mplay32 (a patch does not carry it, the files do). Helpers: root, 755.
3. chroot-setup.sh inserts CD Player, HyperTerminal, Volume Control and Narrator into contents.txt with sed: the lines it looks for are unchanged.
4. An update of an installed machine must restart the Start menu (`paneless-startmenu --quit`, then start it): it keeps programs.txt in memory.
5. If another folder of this round changes mmc.py, regedit.py, wordpad.py or programs.txt too, merge with the patches, not the whole files.

## Rights
- `org.paneless.admintools.policy`: allow_active is now `auth_admin` instead of `auth_admin_keep`: the password is asked every time, as the brief wants.
- The admintools helper has new fixed words: `index start|start-always|stop|rescan` and the new policies; no free path, no shell.

## Found on the way
- Firefox kept old copies of our scripts in its cache after an update: paneless.cfg now adds the file's time to the address. Thunderbird loads `oe.sys.mjs` the same way (`apps2/.../oe/install/paneless.cfg`, line 180): same risk, NOT changed.
- A typed path (`C:\...`) in the Address bar went to the search engine; now it opens the file or folder, or gives the message.
- paneless-help opened "Start Here" when the topic was not in the contents (seen with F1 in Registry Editor): fixed.
- Recovery Console policies say Enabled: Safe Mode with Command Prompt really gives a root shell without a password.

## Test after merging
- `python3 tests/secpol-names.py SNAP_SECPOL.PY CD-FOLDER`; `tests/hives-test.py FOLDER-OF-HIVES.PY`
- in the session: `tests/regedit-model.py`, `tests/test_ole.py`, `tests/help-topics.py`, and apps2's test_wordpad.py
- by hand: secpol.msc (Digitally sign client communication (always), OK, password); regedit F1; ciadv.msc (Query, Rescan); Run: progman, packager, mplay32; WordPad Insert > Object; double click on an .mht; `cmd` with AutoRun; Check Now on C:
