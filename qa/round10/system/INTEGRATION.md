# system: how to merge

From the project root, in number order: `patch -p1 < qa/round10/system/patches/NN-*.patch`, then copy the new files:
`for m in qa/round10/system/rootfs/*/; do cp -a "$m/rootfs/." "$(basename "$m")/rootfs/"; done`.
`rootfs/<module>/rootfs/...` holds **new files only**; the folder name is the module they go to. No file modes to set, nothing compiled,
**no new packages**, no sudoers, polkit or group change.

| Patch | Modules | New files (module) |
|---|---|---|
| 01-first-logon-no-panel-restart | startmenu | `etc/skel/.config/gtk-3.0/gtk.css` (theme-fixes); **both or neither** |
| 02-regional-formats-pages | cpl2 (intl.py) | `paneless_region.py`, `regional.json` (cpl2) |
| 03-dropdown-lists-by-keyboard | cpl2 (w2kdlg.py), shellnet (aclui.py, sharing.py) | |
| 04-programs-use-regional-formats | explorer, shell2, admintools, systools, apps, appsreal, shellfolders, cmd | needs 02 and 03; `runasterm.py` (cmd) |
| 05-desktop-pattern | cpl2 (display.py) | `patterns.py`, `dlg/shell32/DIALOG_29956.txt` (cpl2); 29955 is changed |
| 06-rotation-and-same-picture | cpl2 (monitors.py), cplreal (adapter.py) | `dlg/deskturn/DIALOG_200.txt` (cplreal) |
| 07-audio-page-and-speaker-setup | cplreal (mmsys.py) | `audioadv.py`, `dlg/mmsys/DIALOG_4866, 4897, 4898`, `ico/mmsys-43*`, `img/mmsys-46*` (cplreal) |
| 08-desktop-icons-on-and-off | shell2 (folderoptions.py), inetcpl (tabs.py) | also: the chosen mail program is used for mail links |
| 09-magnifier-once | systools | |
| 10-commands | cmd (wintools) | needs 04 (the other command changes are in there: same files) |
| 11-fonts-by-similarity | shellfolders | |
| 12-add-remove-programs | cpl2 (appwiz.py, components.json, paneless-cpl2) | `packages.py` (cpl2); needs 02 and 03 |
| 13-users-advanced | cpl2 (users.py) | |

04 also carries the command changes in `cmdlang`, `wincmd` and `winnet` (kill, net user, net use, `\\server\share` paths, runas, msiexec, netsh, w32tm, cscript, start).

## With the other areas of round 10
Tried in a copy with the patches of 24 December, 07:50. Best order: **shell, programs, consoles, look, system**. Then every patch of this area applies.
- **Leave the `winnet` part of `shell/05-cmd.patch` out**; both areas rewrote `net use`, and mine contains theirs (names on the local network,
  password questions). Only its `wincmd` part: `git apply --include=cmd/rootfs/usr/local/lib/paneless/cmd/wincmd qa/round10/shell/patches/05-cmd.patch`
- Not mine, but in the way in that order: `consoles/06-policies` (shell2 `taskbar.py`, after shell), `look/04` (`explorer.py`, `views.py`, `search.py`,
  after shell), `look/11` (admintools `w2kui.py`, after consoles). They have to be merged by hand. In the order that consoles names
  (look, system, programs, shell, consoles) shell/01, shell/03 and consoles/06 have rejects instead.
- `look/rootfs` holds whole files, among them `cpl2/.../w2kdlg.py`: copy it **before** the patches or not at all, otherwise 03 is lost and
  Scheduled Tasks and Add/Remove Programs do not start (`list_only` missing).
- All Python files of the merged copy compile; Regional Options, Display, Users, Mouse, Folder Options and Internet Options open from it.

## Same file twice
None of the files is one of the pairs (`oexpress`, `oedialogs`, `oesweep` / `rootfs`).

## Existing installations (update)
- 01: a user from before gets one more panel restart when the update runs `paneless-session-setup --force`, because the line in his `gtk.css` moves to
  the top of the file (tried on the installed machine). After that none. `shellkeep.py` stays in: other places still restart the panel (REPORT.md).
- 08: old lines in `~/Desktop/.hidden` are cleaned up the first time Folder Options or Internet Options is applied.

## In the build
`chroot-setup.sh:435` asks for `packagekit-tools` and hides the failure; release 5 does not have it. Patch 12 no longer needs it, the line can go.
(`everyday/.../paneless-windowsupdate` names pkcon only as a fallback.)

## Look at after the build
- New account, first log on: `pgrep -c -x xfce4-panel` is 1 and its process started with the session.
- Regional Options > Time > `HH:mm:ss`, Apply: a new Explorer window and `time /t` follow.
- Add/Remove Windows Components: remove and add Indexing Service (adding downloads it; not done here).
- `runas /user:<second user> cmd`: asks in the same window, then opens a new one titled "cmd (running as ...)".
- Sounds and Multimedia > Audio > Advanced on the Pixelbook: the list must not offer "Pro Audio" or "Off".
