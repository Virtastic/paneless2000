# C:\home instead of C:\Documents and Settings (release 14)

The user, 2026-12-25: "In file explorer it says documents and settings... Should it not be home". The Command Prompt had it since 2026-12-22.
Now Explorer (address, title, Folders tree, C:\), Open/Save, Properties, Run, error texts, Internet Explorer's downloads, Outlook Express, PowerPoint's
start window, game set-up windows and Windows programs (own path, My Documents, Desktop, current folder) say `C:\home\...`.
The old name works when typed, in 8.3 form too, and in programs that have it written into them.

Checked in an installed machine: 11 typed paths and 9 shown paths in cmd and the same in Explorer's table, `DIR C:\`, `%TEMP%`, `%ALLUSERSPROFILE%`,
a Windows script that prints its folders, a `~/.wine` from before the change (gets the new link by itself; look version 9).
Found with it: cmd had been without Explorer's folder table since `shellns.py` imports `netdrives` (round 9); it showed `C:\usr\bin` for `C:\WINNT\system32`.

Games package on release 13, same day: all 28 games, Pinball and DOSBox installed without an error; six genre folders, every icon there (Civilization II:
general icon until its own files are added); OpenArena and Doom played; balloons now wait while a full-screen game is in front.
