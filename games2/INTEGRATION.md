# games2: VCMI "(as superuser)", pre-import icons, import robustness + Win2K dialogs, user guide

Nothing here is applied. All three patches dry-run clean, one by one and together, against the current tree
(`for p in games2/patches/*.diff; do patch -p1 < "$p"; done`).

## 1. "(as superuser)" on VCMI (and every Flatpak window): marco, fixed by marco patch 1003
- **Cause:** not VCMI, flatpak env or our launcher. The cause is marco's `set_title_text` (`src/core/window-props.c`).
  It appends "(as superuser)" when the window's owning process is uid 0. It finds the PID with XRes first.
  When XRes gives no PID, it falls back to `_NET_WM_PID`. A Flatpak app sets that property to its PID inside the
  sandbox's PID namespace (2, 3, ...). On the host, PID 2 is `kthreadd`, owned by root.
  - So every Flatpak app gets the suffix: OpenRA, OpenRCT2, Augustus, DevilutionX, GemRB and OpenMW as well as VCMI.
    It is a known MATE bug for Flatpaks.
- **Reproduced on the host** (Xvfb + the image's marco binary + the Ubuntu 26.04 userland under bwrap). A zenity window
  in a `bwrap --unshare-user --unshare-pid` sandbox has `_NET_WM_PID = 2`. marco's verbose log says
  "Window has _NET_WM_PID 2", with no XRes PID. The old marco set `_NET_WM_VISIBLE_NAME = "sandboxed (as nobody)"`
  (nobody instead of superuser only because marco itself ran in a user namespace). The patched marco sets none, and
  the title stays plain. The same client without a sandbox is unaffected either way.
- **Fix:** `games2/marco/1003_paneless-no-owner-title-suffix.patch` drops the "(as ...)" and "(on host)" suffixes. Windows 2000 never
  shows them, so this is also the exact behaviour.
  - `games2/marco/build-marco.sh` is wmpolish's script plus patch 1003, versioned `1.26.2-4.1build1+paneless3`.
  - `games2/marco/debs/` holds the debs built from it (unprivileged, bwrap, SKIP_APT=1 FAKEROOT=1, like wmpolish). `SHA256SUMS` is included.
- **Patch 01** (`01-marco-no-as-superuser-caption.diff`):
  - `chroot-setup.sh` installs `games2/marco/debs/*.deb` instead of `wmpolish/debs`.
  - `build.sh` stages `games2/marco/debs`.
  - It keeps the hold, `fix-frames.py` and the rest unchanged.
  - If another workstream rebuilds marco later, carry 1003 along.

## 2. Pre-import icons: 5 of the 7 generic ones replaced
- Copy them: `cp -a games2/icons/{32x32,48x48,64x64} games/icons/`. These are PNGs, so they are not in a diff. They add
  `starcraft`, `warcraft3`, `diablo`, `diablo2` and `simcity2000`. The installer already prefers `icons/<size>/<id>.png` over the generic icon,
  so no code change is needed.
- Source: Lutris game icons (`lutris.net/games/icon/<slug>.png`), kept as `games2/icons/source/*.png` with their SHA256SUMS.
  - StarCraft, Warcraft III (RoC), Diablo and Diablo II are exact 4x nearest-neighbour enlargements of 32x32 exe-style frames
    (Diablo has 16 colours). The 32x32 frame is recovered losslessly. 48 = Lanczos and 64 = pixel-doubled, as in `ico2png.sh`.
  - SimCity 2000 is 64x64 artwork, not an exe frame. The DOS game has none, so it is best available, marked "not verified".
- Still generic: **warcraft2** (Lutris only has a modern round avatar) and **civ2** (no icon anywhere).
  Both get their exact icon from their own exe on import, as before.
- Patch 03 updates `games/icons/SOURCES.md` with the new rows.
- Contact sheet: `screenshots/icons-new.png`. Caveat: the pixels could not be compared with original exes, because no game data was used.

## 3. Launcher / import review: patch 02 (`games/paneless-game`, `games/paneless-games-install`, `games/README.md`)
**Win2K fidelity**
- **Open / Browse for Folder:** the real Win2K common dialogs from filedlg/ (`paneless-filedlg --mode open|folder`), titled
  "Open" and "Browse for Folder", with a "Files of type" filter. yad/zenity are the fallback, now with Win2K button order
  (Open|OK before Cancel; it was Cancel, Open). Verified in the harness: `screenshots/setup-open-win2k-dialog.png`.
- **Caption buttons:** the Setup dialog, message boxes and Yes/No questions get only X, like Win2K. This fixes "yad info dialogs show a
  Minimize button" from qa/install3. `no_min` sets `_MOTIF_WM_HINTS` functions = MOVE|CLOSE on the yad window and re-sets
  the title, because marco does not redraw the buttons on a hints change alone. Before and after were checked under Xvfb with marco:
  `screenshots/setup-choose-no-minimize.png`. It needs `xprop`, so `x11-utils` is added to BASE.
- **Icons:** the game's own icon is the caption icon and the large dialog icon of its Setup dialogs (it was a generic installer icon).
- **Messages:**
  - A missing exe at launch uses Windows 2000's own "Windows cannot find '...'. Make sure you typed the name correctly..." wording.
  - Not enough disk space: "There is not enough free disk space on drive C:...".
  - Missing tools: "Setup cannot continue because a required component (x) is not installed", with the command to fix it.
  - All paths are shown as C:\ paths.
  - No more double message (the importer's error followed by the generic "still cannot find" box).

**Robustness / formats** (all through one `import_path`):
| User selects | Result |
|---|---|
| installed folder, CD, `steamapps/common`, Steam library root | game root found anywhere below, copied (with a free-space check) |
| wrong folder | "Setup cannot find X in C:\...", plus what to select and the files it looks for; back to the list |
| Steam library without the game | names the library and says to install the game in Steam first |
| folder holding an installer / ISO / CUE / InstallShield `data1.hdr` (e.g. Downloads) | uses that file |
| `setup_*.exe` (GOG) or its `-1.bin` part | innoextract (part -> its .exe); Wine silent-install fallback kept |
| other `.exe` (a CD's SETUP.EXE) | Wine games: "not a GOG installer, run it as the game's Setup?"; others: a clear error |
| `gog_*.sh` | unzip (exit 1 from the shell header is accepted), 7z -tzip fallback |
| `.iso .img .mdf .nrg .zip .7z .rar` | 7z |
| `.cue` / `.bin` | 7z (MODE1/2048), else `bchunk` then 7z; audio tracks dropped; missing .bin/.cue explained |
| InstallShield CD/ISO (`data1.hdr`) | unshield |
| a data file (DIABDAT.MPQ, DOOM.WAD...) | its folder |
| missing file / cancel | message / back to the list; temp folders always removed (trap) |
- Installer BASE gains `bchunk unzip x11-utils`. All three are in resolute main/universe. If one is missing, the one-by-one retry reports it.
- Game Wine prefixes stay separate (`~/.local/share/paneless-games/wine/<id>`, plus `_gogsetup`). `WINEPREFIX` is always
  explicit, so there is no clash with wine/'s per-user prefix or its `paneless-wine` wrapper.
  - Optional: if winelook's `/usr/lib/paneless/wine/apply-look` is present, it could also be run on a new game prefix,
    so CD installers look like Win2K. This is not done here.

## 4. `USER-GUIDE.txt`
Per game: what to import, where it goes, and which engine runs it. It can go into the image next to the README if wanted.

## Tests run
- `bash -n` on all changed scripts. shellcheck is not on the host.
- `PANELESS_TEST_ANSWERS` runs with fake fixtures (fake files only, no game data). Every case in the table passes: files land in
  `~/Games/<Genre>/<Game>` and no `import-*` temp is left. The missing-tool paths were checked with bchunk and unshield absent.
- Xvfb + marco +paneless3 + PANELESS theme + Ubuntu's yad 7.2 (extracted, not installed): the Setup list, then the Win2K Open
  dialog, then a double-clicked .iso. DIABDAT.MPQ was imported and the launch continued.
- No VM was used, because host RAM was tight. Not tested: a real GOG installer or CD, `unshield`/`bchunk` on real images, and the
  Flatpak title on the installed image (the mechanism was reproduced on the host instead).
