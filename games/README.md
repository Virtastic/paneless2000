# PANELESS games package

This package sets up 28 classic games on the PANELESS Pixelbook image. It installs **engines and ports only**.
No game data is included; the first time you open a game, it asks for **your own copy**.

## After installing the OS

```
sudo paneless-games-install            # everything (about 2-3 GB of engines, Wine and Steam)
sudo paneless-games-install doom xcom  # only some games (ids: paneless-games-install --list)
paneless-games-install --dry-run       # show what it would do; no root needed
```

Options: `--no-wine`, `--no-steam`. The installer is safe to re-run. It reports anything that failed
and the exact command to retry it.

What it does:

- **Base packages (apt):**
  - `yad` for the dialogs (it is GTK3, so it follows the PANELESS Windows 2000 theme), with `zenity` as the fallback
  - `icoutils` to extract exact .exe icons
  - `innoextract`, `unshield`, `cabextract`, `p7zip-full`, `bchunk`, `unzip` for GOG installers, CD images and CDs
  - `x11-utils` (`xprop`): Setup dialogs and message boxes get only the Close button, as in Windows 2000
  - `squashfs-tools` to unpack AppImages without FUSE
  - `flatpak` with Flathub
- **Wine route:** turns on multiverse and i386, then installs `wine`, `wine64`, `wine32:i386` (when available), `winetricks` and `gamescope`.
- **Steam route:** installs `steam-installer`, and pre-answers the licence prompt.
- **Engines:** Flatpaks (system-wide) and apt packages, plus downloads into `/opt/paneless-games/<id>/` for Wargus, OpenXcom Extended and fallout2-ce.
- **Start menu:** adds **Programs > Games > Real-Time Strategy / City Builders, Sims & Tycoons /
  Turn-Based & 4X Strategy / RPGs & Dungeon Crawlers / Shooters & Immersive Sims**, plus a
  "Game Engines" folder for the engines' own launchers. These are defined in
  `/etc/xdg/menus/applications-merged/paneless-games.menu`, which merges into the Xfce menu's "Games" folder.
- **Per-user folders:** `paneless-games-folders` runs at every login and right away for the user who ran sudo. It creates:
  ```
  ~/Games/Real-Time Strategy/Age of Empires II.desktop   <- shortcut (double-click to play)
  ~/Games/Real-Time Strategy/Age of Empires II/          <- your game files go here
  ...
  ~/Desktop/Games                                         <- shortcut to ~/Games
  ```
  The shortcuts are marked trusted, so Xfce doesn't warn about them. Colons in game names become " -",
  e.g. `X-COM - UFO Defense`.

## The first time you open a game

`paneless-game <id>` checks the game folder for the files that game needs, ignoring upper/lower case.
If they are missing, a Setup dialog offers:

1. **Install from a GOG.com installer or a CD image.** Setup opens the Windows 2000 Open dialog and accepts:
   - GOG offline installers for Windows (`setup_*.exe`, plus their `-1.bin`... parts; picking a part uses its `.exe`).
     They are unpacked with `innoextract`. If `innoextract` can't read a newer installer, Setup runs it silently under Wine.
   - GOG installers for Linux (`gog_*.sh`, unpacked with `unzip`, or `7z` as a fallback).
   - CD images: `.iso`/`.img`/`.mdf`/`.nrg` (7z), `.cue`/`.bin` (7z for MODE1/2048, otherwise `bchunk` first; audio
     tracks are dropped), InstallShield CDs (`data1.hdr`/`data1.cab`, `unshield`), and `.zip`/`.7z`/`.rar` archives.
   - One of the game's own files (for example `DIABDAT.MPQ` or `DOOM.WAD`): Setup uses the folder it is in.
   - Any other `.exe` (a CD's `SETUP.EXE`): for Wine games Setup offers to run it as the game's own Setup; otherwise it explains what to select.
2. **Copy from an installed game folder, a game CD or a Steam library.** Setup opens Browse for Folder and finds the game's
   root folder by itself, so you can select the CD, an old `C:\Program Files\...` copy, a Steam library or `steamapps/common`.
   If the folder holds an installer or a CD image instead (for example Downloads), Setup uses that.
   A wrong folder gets a message naming the files Setup is looking for; a Steam library without the game says so.
   Setup checks the free disk space before copying.
3. **Run Setup from the game CD** (Wine games only). The CD's own `SETUP.EXE` runs inside the game's Wine
   prefix (`~/.local/share/paneless-games/wine/<id>`). The installed game is then moved into `~/Games/...` and
   linked back, so registry paths keep working.
4. **Start the game and let it find the files itself.** This option appears for VCMI, OpenMW, OpenRCT2 and Wargus, which have
   their own importers.
5. **Play the free version** (Doom shareware, OpenArena, Diablo demo).
6. **Open the game folder**, so you can copy the files there yourself.

After the import, Setup extracts **the game's own icon** from its .exe (32x32 and 48x48, plus a pixel-doubled
64x64 for 2x scaling) into `~/.local/share/icons/hicolor`. The Start menu and shortcuts then show the
real icon. Before that, they show the icons in `icons/` (see `icons/SOURCES.md`).

Other commands:
- `paneless-game <id> --import`: re-import
- `paneless-game <id> --icon`: re-extract the icon
- `paneless-game --list`: see which games are ready

Logs are in `~/.local/share/paneless-games/logs/`.

### Display at 2x (2400x1600)

- **Wine games:** these run inside `gamescope` with integer scaling at the game's own resolution:
  - 640x480 is shown ×3
  - 800x600, 1024x768 and 1200x800 are shown ×2; 1200x800 fills the screen exactly

  Without gamescope, they run in a Wine virtual desktop of that size, so they cannot change the panel's mode.
  - Set `PANELESS_GAMESCOPE=0` or `PANELESS_WINE_DESKTOP=0` to turn either off.
  - Windows version: XP (in a 32-bit prefix if `wine32` exists, otherwise XP 64-bit).
  - Game DPI: 96. CD installers run at 192 DPI, so they are readable.
- **Native engines** are set up for 1200x800 logical / 2x where the engine allows it:
  - OpenRCT2: `window_scale` 2
  - GemRB: 1200x800
  - fallout2-ce: `f2_res.ini` 1200x800
  - ioquake3: native panel resolution, `com_maxfps 60`

## What each game needs from you

| Game | Status | Engine (route) | Your files (folder must contain) |
|---|---|---|---|
| Age of Empires II | Wine | Wine | AoK + The Conquerors CD install (`empires2.exe`, `age2_x1/age2_x1.exe`) |
| StarCraft | Wine | Wine | StarCraft/Brood War install (`StarDat.mpq`, `StarCraft.exe`), 1.16.1+ |
| Warcraft III | Wine | Wine, `-opengl` | RoC/TFT classic CD install (`War3.mpq`), patched 1.26–1.29. Reforged is not supported |
| Red Alert 2 | Wine | Wine | RA2/YR from Steam, EA or CD (`ra2.mix`; `gamemd.exe` for Yuri's Revenge) |
| Warcraft II | native | Wargus 3.3.3 (AppImage, unpacked) | DOS CD (`DATA/REZDAT.WAR`), or BNE `INSTALL.MPQ`/GOG installer. The launcher unpacks it once into `~/.local/share/stratagus` with Wargus' `wartool` (its own start program would do it in a terminal window, and fails there) |
| C&C Red Alert | native, no files needed | OpenRA (Flatpak) | Nothing: OpenRA downloads the 2008 freeware data itself |
| SimCity 2000 | native (DOSBox) | `dosbox-x` (apt) | GOG SC2000 Special Edition or DOS CD (`SC2000.EXE`) |
| SimCity 3000 Unlimited | Wine | Wine | Steam/EA/CD install (`Apps/SC3U.exe`) |
| SimCity 4 | Wine (best effort) | Wine, 1200x800 `-CPUCount:1` | SC4 Deluxe (`Apps/SimCity 4.exe`); heavy on the m3 CPU |
| RollerCoaster Tycoon 2 | native | OpenRCT2 (Flatpak) | RCT2 GOG/Steam/CD (`Data/g1.dat`); written into `config.ini game_path` |
| Caesar III | native | Augustus (Flatpak) | Caesar 3 GOG/Steam/CD, patched 1.0.1.0 (`c3.eng`) |
| The Sims | Wine | Wine | The Sims Complete Collection CD install (`Sims.exe`) |
| Dungeon Keeper 2 | Wine | Wine | GOG/EA/CD (`DKII-DX.exe` or `DKII.exe`) |
| Heroes of Might and Magic III | native | VCMI (Flatpak) | SoD/Complete: VCMI's own launcher imports the GOG installer or CD |
| Alpha Centauri | Wine | Wine | GOG/Steam Planetary Pack (`terranx.exe`) |
| Civilization II | Wine | Wine | MGE or Test of Time CD only (not sold digitally) (`civ2.exe`) |
| Civilization III | Wine | Wine + `msxml3` (winetricks, first run) | GOG/Steam Complete (`Conquests/Civ3Conquests.exe`) |
| X-COM: UFO Defense | native | OpenXcom Extended 8.7.1 (openxcom.org build) | GOG/Steam/CD (`GEODATA/WORLD.DAT` …); linked as `~/.local/share/openxcom/UFO` |
| Diablo | native | DevilutionX (Flatpak, `--data-dir`) | GOG/CD `DIABDAT.MPQ` (+ Hellfire MPQs); demo playable without files |
| Diablo II | Wine | Wine | D2 + LoD installed and patched to 1.14d (`d2data.mpq`) |
| Baldur's Gate II | native | GemRB 0.9.5 (Flatpak, `-c GemRB.cfg`) | Classic BG2/ToB install (`chitin.key`); `GemRB.cfg` is written into the game folder |
| Fallout 2 | native | fallout2-ce 1.3.0 (`/opt`) | GOG/Steam/CD (`master.dat`, `critter.dat`, `data/`); runs from the game folder with `fallout2.cfg` |
| Morrowind | native | OpenMW 0.51 (Flatpak) | GOG/Steam/CD: the OpenMW wizard imports `Data Files/Morrowind.esm` etc. |
| Half-Life | Steam (native Linux) | Steam | Buy/install in Steam; the shortcut opens `steam://rungameid/70` |
| Deus Ex | Wine | Wine, 1200x800 | GOTY from GOG/Steam (`System/DeusEx.exe`) |
| Quake III Arena | native | ioquake3 (apt) | `baseq3/pak0.pk3` from CD/Steam/GOG, plus the free 1.32 point-release `pak1-8.pk3` (`game-data-packager quake3` fetches them); OpenArena playable without files |
| Counter-Strike 1.6 | Steam (native Linux) | Steam | Buy/install in Steam (`steam://rungameid/10`) |
| Doom | native | Chocolate Doom (apt) | `DOOM.WAD` (GOG/Steam); shareware `doom1.wad` and Freedoom playable without files |

"Experimental" native reimplementations exist for several Wine titles, for example VERA20K (RA2), Koprulu Sector
(StarCraft), Open Work Work (WC3), D2Decomp (Diablo II) and DX RUST (Deus Ex); see `../research/`. They are
deliberately **not** installed; the Wine route is the default.

## Files

| File | Installed as |
|---|---|
| `games.tsv` | `/usr/share/paneless-games/games.tsv`: the manifest (format documented in its header) |
| `paneless-games-install` | `/usr/share/paneless-games/`, linked from `/usr/local/sbin/paneless-games-install` |
| `paneless-game` | `/usr/local/bin/paneless-game`: the per-game launcher used by every menu entry and shortcut |
| `paneless-games-folders` | `/usr/local/bin/paneless-games-folders` + `/etc/xdg/autostart/paneless-games-folders.desktop` |
| `icons/<size>x<size>/<id>.png` | `/usr/share/icons/hicolor/<size>x<size>/apps/paneless-game-<id>.png` (32/48/64) |
| `icons/generic-game.png` | fallback Win2K-style program icon (also `paneless-game-generic`) |

## Download sources (checked 2026-12-22)

| What | Source | Checked |
|---|---|---|
| Wargus | GitHub `Wargus/stratagus`, release tag `continuous`, asset `Wargus-3.3.3-x86_64.AppImage` | GitHub API. `Wargus/wargus` releases (v3.3.2) contain only Windows .exe files, so they cannot be used. The AppImage contains `wargus`, `stratagus` and `wartool`, and its launcher takes a REZDAT.WAR/INSTALL.MPQ/GOG-exe path |
| OpenXcom Extended | `https://openxcom.org/oxce/release/oxce_git_2026_09_19_1313_linux.tar.gz` (newest `oxce_git_*_linux.tar.gz`) | `MeridianOXC/OpenXcom` has **no** GitHub releases. The tarball contains `oxce_git_…-x86_64.AppImage` with `common/` and `standard/` data bundled, which is why the old `-data` flag would have broken it |
| fallout2-ce | GitHub `alexbatalov/fallout2-ce` v1.3.0, asset `fallout2-ce-linux-x64.tar.gz` (a single `fallout2-ce` binary) | GitHub API |
| Flatpaks | `net.openra.OpenRA` (release-20250330), `io.openrct2.OpenRCT2` 0.5.8, `com.github.keriew.augustus` 4.0.0, `eu.vcmi.VCMI` 1.7.5, `org.diasurgical.DevilutionX` 1.5.5, `org.gemrb.gemrb` 0.9.5, `org.openmw.OpenMW` 0.51.0 | `flathub.org/api/v2/appstream/<id>` |
| ioquake3 binary | `/usr/lib/ioquake3/ioquake3`; the Debian/Ubuntu package puts nothing in PATH | packages.debian.org file list |

## Known limits / to check on the real machine

- Tried on an installed release 6 (2026-12-24): all 29 entries installed, every shortcut answers, all 15 engines and Wine start. Not tried: real game files.
- `innoextract` 1.9 supports Inno Setup up to 6.0.5. Newer GOG installers fall back to running under Wine.
- Some flags come from upstream documentation and memory, and have not been tested:
  - OpenRA flatpak `Game.Mod=ra`
  - DevilutionX `--data-dir`
  - GemRB `-c`
  - the Wargus data marker path (`data.Wargus/extracted`)
  - the SimCity 4 resolution flags
- Gamescope needs Vulkan (Mesa ANV supports HD 615). If it misbehaves, set `PANELESS_GAMESCOPE=0`.
- DevilutionX and fallout2-ce use the non-commercial Sustainable Use License. That is fine for this personal image, but don't sell the image.
