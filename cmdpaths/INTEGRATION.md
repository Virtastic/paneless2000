# cmdpaths: the Command Prompt uses Explorer's Win2K folder table

Apply from the project root: `patch -p1 < cmdpaths/patches/01-cmd-winpaths-shared-table.patch`
(changes `cmd/rootfs/usr/local/lib/paneless/cmd/wincmd` and `cmd/rootfs/usr/share/paneless/cmd/cmdrc`).
No chroot-setup.sh change is needed.

## What changes
- `wincmd` no longer has its own idea of system folders. `aliases()` loads `explorer/`'s `shellns.py`
  (from `$PANELESS_EXPLORER_DIR`, default `/usr/lib/paneless-explorer`) and uses `shellns.ALIASES`. That is the
  same list Explorer builds from branding's `/usr/share/paneless/drive-c`, with the same casing and order.
  Nothing is duplicated, so a new link in drive-c shows up in cmd and in Explorer at the same time.
  - `winpath`: the aliases come first, as in `shellns.win_path`: `/usr/bin` gives `C:\WINNT\system32`,
    `/opt` gives `C:\Program Files`, `/var/tmp` gives `C:\WINNT\Temp`, and `~/.config` gives `...\Application Data`.
    After that come the profile, `/home`, removable drives and `C:\` + path, as before.
  - `unixpath`: uses the lookup order of `shellns.parse_address`:
    1. profile aliases;
    2. the profile;
    3. an existing path at `/` (on the image, `/WINNT/system32` keeps its symlinked name);
    4. the other aliases.

    Matching is case-insensitive, and `..` is folded inside the Windows text, as cmd.exe does it.
  - A new `wincmd aliases` prints the table.
- `cmdrc` reads the table once per session into `$PANELESS_CMD_ALIASES`. That costs one Python run of about
  80 ms at startup. The variable is exported, so `dir` and `cd` helper calls skip the GIO import. The
  prompt does the mapping in pure bash: no process runs per prompt. The `cd`, `path`, `dir`/`tree` headers
  and the prompt all use the table.
  - `cd` sends relative paths through the Windows path when they contain `..` or do not exist as typed.
    `cd ..` from `C:\WINNT\system32` therefore goes to `C:\WINNT`, and `cd Application Data` works in the profile.
- Compatibility:
  - `wincmd winpath` still prints exactly one line. The games' `wp()` therefore picks up the new names
    with no change (`C:\Program Files\...`).
  - `%SystemRoot%`, `%USERPROFILE%` and the other variables are unchanged.
  - Without explorer or GI, `aliases()` is empty and cmd behaves exactly as before.

## Tests (see TEST.txt for before/after transcripts)
- `tools/run.sh orig|new`: a real cmdrc session in a pty, with readline and the Enter rewrite active.
- `tools/crosscheck.sh orig|new`: compares `wincmd` with `shellns.to_win`/`from_win` on 23 paths:
  17 mismatches before the patch, 0 after. It also runs the games' `wp()`.
- `tools/run-image.sh orig|new`: the same session in a bwrap sandbox with the image's `/WINNT`,
  `/Program Files` and `/Documents and Settings` symlinks.
- `bash -n` (cmdrc, tools) and `py_compile` (wincmd, tools/drive.py) pass. The patch dry-runs clean.

## Not done
- `%TEMP%`/`%TMP%` are different in the two places:
  - cmd keeps the authentic Win2K value `C:\DOCUME~1\<USER>\LOCALS~1\Temp`, which does not resolve to a folder;
  - shellns uses `C:\WINNT\Temp`.

  Choose one if they should match.
- The `dir ..` and `copy ..\x` argument forms still go through the POSIX `..`. Only `cd` goes up the Win2K path.
- This was not tested in the VM. The tests run with the project's own shellns.py and drive-c on the host.
