# Our releases as service packs in Windows Update

## Merge
1. `python3 -I qa/tools/merge-part.py qa/round23/servicepack --write` (dry run: no CONFLICT).
2. By hand, because the tool does not take them: copy `repo/release.sh` of this folder over the project's one.
3. By hand, `chroot-setup.sh` line 873, else a fresh image calls itself "Update Rollup 20" in /usr/share/paneless/release:
   `printf "RELEASE=%s\nNAME=%s\nBUILT=%s\n" "$N" "$(python3 -I /usr/lib/python3/dist-packages/paneless_release.py name "$N")" "$(date +%F)" > /usr/share/paneless/release`
4. `update/RELEASE` must say 21. The name follows from the number: `cpl2/.../paneless_release.py` is the only place (`name(21)` = "Service Pack 5", up to 20 "Update Rollup N-1").
5. No new packages. `OWNER.md` is the owner's to read. Add this folder to `MERGED` in `qa/map/recount.py`.
6. Texts that still say "Update Rollup": `guide/tools/content.py` 735, `docs/programs.md`, `update/GUIDE-TEXT.txt`.

## Making the update file
- `update/make-update` as always, without `--name`: it takes the name from the number and prints it. Look for "Windows 2000 Service Pack 5" there.
- Update 21 is opened by hand on every machine: releases up to 20 do not know the new source.
- If the owner makes the key (OWNER.md) before the image and the update are built, put `update-signers` in first. Then release 22 can be installed from the window. Without it 22 is only listed.

## How it works
- `winupdate/svcpack.py` runs as the user, reads `/etc/paneless/update-source` (root's file, one line) and proposes a release. No answer, 404, or nonsense = nothing offered, no message.
- `helper service-pack N` (root, own polkit action, password every time) takes only the number. The network part runs as the asking user through a pipe; root writes `/var/cache/paneless-svcpack` (own files, mode 600), goes on after a cut, then checks size, SHA-256, signature, package name and release number inside the signed data, and that it is newer than this computer's.
- Then it runs `pkginstall/helper install-deb`, the same as a double click: same engine, same wizard.
- Without `/usr/share/paneless/update-signers` (or if others can write it) installation is refused before the password question, for folders too.
- The daily notice asks once a day, and not at all when Automatic Updates is off. It never downloads.
- `update/target/engine.py`: one word more in installed.json (`time`), for the history.

## On an updated machine
The new files come with update 21. `/etc/paneless/update-source` is a settings file: an owner's change is kept. Removing update 21 takes the source away again. Updates installed earlier keep their names.

## Tests
`tests/`: `make-pack.py` (small update files), `prepare.sh`, `server.py`, `cases.py`, all inside a throw-away machine only (they change /etc/hosts and its certificates). `cases.py`: 60 of 60, each check also with its code taken out.

## Not matched, not done
- No real picture of a service pack in the list of Windows Update was found. Its questions are the original site's own sentences (content.js of v4, web.archive.org); the bold line under the text and "Read this first" are ours.
- Never tried: a real public GitHub release (a copy of its answer was) or a service pack of full size (test file 132 KB). The update file opened by hand (Start > Run, no signers file) was tried up to the wizard's first page with this part in place.
