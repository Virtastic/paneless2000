# cmd (round 26): the Command Prompt's hollow commands

Files: `rootfs/<part>/rootfs/...` whole, `patches/` one each (`patch -p1`). Parts: cmd, security, toolsreal, shellnet, apps, shell3, admintools.

## Merging (three-way, base = the project)
- No conflict with dosbox, print, access. All conflicts are with `policy` and `consoles`; keep both sides:
  - `shellnet .../paneless-share-helper`: two places, the comment and the line `head = re.sub(...)`: one dictionary with SIGN, comment, hidden, anonymous, keep-machine-password.
  - `security .../acctpolicy.py`: TIMES and NOT_HERE, and the two `if` in `logon_refused`.
  - `admintools .../services.tsv`: my wording of paneless-account-policy, my line paneless-sfc, their new lines.
- `gpresult`: the local policies in its output come from `policy`'s `wintools` (merges clean). Without `policy` it does not list them.
- `mem /?` and `loadfix /?` answer wrongly until `dosbox` is in.

## Build
- 755: paneless-cmdtools-helper, paneless-sfc-helper, paneless-share-helper, paneless-lusrmgr-helper, paneless-notepad, cmdlang, winnet, wintools, dosedit, regtool, typestore.py, logonscript. All others 644.
- `/usr/bin/drivers/etc/{hosts,networks,protocol,services}` are links: copy them as links.
- `paneless-sfc.service` is NOT enabled in the image; `sfc /scanonce` and `/scanboot` enable it, the scan or `/cancel` disables it.
- `paneless-logon-hours` (pam-configs) has "Default: no": do not enable it. `net user /times` puts it in, the last restriction removed takes it out.
- No new packages.

## Test after merging
1. `python3 -I tools/allcmds.py` (add `-v` to read every answer) as the user who is logged on; about two minutes; expected: 0 wrong with dosbox in.
   It checks a pattern per command, some only that there is text: read the -v list once as well.
2. `net time /setsntp:NAME`: cancel = "System error 5", nothing written; accept = `/etc/chrony/sources.d/paneless-sntp.sources`.
3. `notepad C:\WINNT\system32\drivers\etc\hosts`, save: password question, `/etc/hosts` changed.
4. A normal user with `/times` that exclude now: message at the logon; an administrator logs on; `net user NAME /times:all`: `/etc/pam.d` as before.
5. `sfc /scanonce`, damage a packaged file, restart: file restored, two entries "Windows File Protection" in the Event Log.

## An updated machine
Nothing changes until somebody uses a command: no PAM line, no enabled unit, no chrony file, no smb.conf line.
New for all: PATH shows `C:\WINNT\system32;C:\WINNT` (the Linux folders are still searched behind it); `grpconv` no longer reaches the shadow tool.
