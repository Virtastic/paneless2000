# PANELESS Pixelbook: classic games, batch 15–28 (native-Linux routes)

Research date: 2026-12-21. Research only. Nothing was downloaded, built or installed.
Target: Xubuntu 26.04 LTS "resolute" (amd64), Pixelbook 2017 (i5-7Y57 or m3-7Y30, HD 615 / Mesa, 2400x1600, passive cooling).

Legend for "Native?": **Y-official** = vendor Linux build. **Y-engine** = open-source engine or source port. **Y-decomp** = decompilation or behaviour-matched rewrite. **Partial** = native engine exists but isn't complete. **N (Wine)** = Wine or Proton only.
Pixelbook rating: A = great, B = good with tweaks, C = playable with compromises, D = not recommended.

## Summary table

| # | Game | Recommended route | Native? | Packaging source | Data needed (user-supplied unless noted) | Pixelbook |
|---|---|---|---|---|---|---|
| 15 | Alpha Centauri (+Alien Crossfire) | Wine (GOG build) now. Watch GLSMAC. Loki port is legacy. | N (Wine). GLSMAC = Partial. Loki = old official | `wine` (universe). GLSMAC: GitHub Ubuntu binary / CMake | GOG/Steam/Loki/CD install folder (SMAC + SMACX) | B |
| 16 | Civilization II | Wine: MGE or Test of Time (32-bit). Civ2-clone is early-stage. | N (Wine) | `wine` (universe) | Original CD only (not sold digitally, see §16) | B |
| 17 | Civilization III | Wine (Complete/Conquests). OpenCiv3 as an optional pre-alpha preview. | N (Wine). OpenCiv3 = Partial | `wine`. OpenCiv3: GitHub Linux tgz (MIT) | GOG/Steam Civ III Complete | B |
| 18 | X-COM: UFO Defense | **OpenXcom Extended (OXCE) 8.7.1** | Y-engine | Upstream AppImage/tarball (no apt, no Flathub found) | `GEODATA, GEOGRAPH, MAPS, ROUTES, SOUND, TERRAIN, UFOGRAPH, UFOINTRO, UNITS` from GOG/Steam/CD | A |
| 19 | Diablo (+Hellfire) | **DevilutionX 1.5.5** | Y-engine (decomp-derived) | Flathub `org.diasurgical.DevilutionX`, AppImage (not in Ubuntu apt) | `DIABDAT.MPQ` (+4 Hellfire MPQs) from GOG/CD. Shareware `spawn.mpq` works | A |
| 20 | Diablo II (+LoD) | **D2Decomp (d2d) v0.18.0**, new in 2026. Alternatives: Redivivus decomp, or Wine | Y-decomp (young) | Upstream AppImage (needs glibc ≥ 2.41) or CMake build | D2 + LoD **1.14d** MPQs (Battle.net classic or CD) | B (unverified on HD 615) |
| 21 | Baldur's Gate II | **BG2:EE official Linux build** (GOG/Steam). Alternative: GemRB 0.9.5 for classic BG2 | Y-official / Y-engine | GOG/Steam. GemRB: apt `gemrb` 0.9.4 or Flathub `org.gemrb.gemrb` 0.9.5 | BG2:EE: the purchase itself. GemRB: classic BG2 (+ToB) install | A |
| 22 | Fallout 2 | **fallout2-ce v1.3.0** | Y-decomp (reverse-engineered) | Upstream Linux binary or CMake build (no apt, no Flathub found) | `master.dat`, `critter.dat`, `patch000.dat`, `data/` from GOG/Steam/CD | A |
| 23 | Morrowind (+Tribunal/Bloodmoon) | **OpenMW 0.51.0** | Y-engine | Flathub `org.openmw.OpenMW` 0.51.0 (apt `openmw` is 0.49.0) | `Data Files/` (`Morrowind.esm/.bsa`, `Tribunal.*`, `Bloodmoon.*`) from GOG/Steam/CD | B |
| 24 | Half-Life | **Official Steam Linux build** (25th anniversary). Alternative: Xash3D FWGS | Y-official / Y-engine | `steam-installer` (multiverse). Xash3D: upstream AppImage | Steam `valve/` folder. No other legal digital source | A |
| 25 | Deus Ex | **Wine (GOTY) now.** Optional: DX RUST v0.10 preview (native Rust/Bevy rewrite) | N (Wine). DX RUST = Partial (Classic campaign "complete", pre-1.0) | `wine`. DX RUST: GitHub `dxrust-linux-x64.tar.gz` | Deus Ex GOTY (GOG/Steam) | B |
| 26 | Quake III Arena | **ioquake3** (Quake3e as an alternative) | Y-engine | apt `ioquake3` + `quake3` + `game-data-packager` (universe). Flathub `org.ioquake3.ioquake3` | `baseq3/pak0.pk3` (CD/Steam/GOG) + point-release paks. **OpenArena is free to bundle** | A |
| 27 | Counter-Strike 1.6 | **Official Steam Linux build** | Y-official | `steam-installer` (multiverse) | Steam purchase. Alternative: Xash3D + cs16-client with Steam `valve/` + `cstrike/` | A |
| 28 | Doom (1993) | **UZDoom 5.0.x** (modern) + **Chocolate Doom 3.1.1** (vanilla). Also dsda-doom/Woof!/Crispy | Y-engine | apt `chocolate-doom`, `crispy-doom`, `dsda-doom`, `woof-doom`, `freedoom`, `doom-wad-shareware`. Flathub `org.zdoom.UZDoom` | `DOOM.WAD` (GOG/Steam, incl. the 2024 Doom + Doom II release). **Freedoom and shareware `doom1.wad` can be bundled** | A |

---

## 15. Sid Meier's Alpha Centauri (SMAC + Alien Crossfire)

**Recommendation: Wine for now. Optionally offer GLSMAC as a "preview" engine. Don't depend on the Loki binary.**

| Option | Status |
|---|---|
| **Loki Linux port (2000)** | An official native port, but closed-source and 32-bit with SDL1/OSS. A Lutris listing describes it as needing "Xephyr and alsa-oss". GOG forum users report it runs when statically linked and patched, but sound needs OSS emulation, fullscreen is troublesome, and some see freezes at 100% CPU. Loki data is only on the Loki CD. [Lutris](https://lutris.net/games/sid-meyers-alpha-centauri/), [GOG forum](https://www.gog.com/forum/sid_meier_s_alpha_centauri_/enfrlinux_install_alpha_centauri_on_debianubuntumintetc/page1) |
| **play.it** | A community script that repackages GOG files. Forum posts from 2025 show it is still maintained, with some sound issues. [GOG forum](https://gog.com/forum/sid_meier_s_alpha_centauri_/alpha_centauri_on_linux_using_wine) |
| **GLSMAC** | An open-source OpenGL/SDL2 reimplementation under AGPL-3.0. Current line is v0.3. The latest stable is `v0.3-db4dbc9` (31 May) and a dev pre-release `v0.3-b38d405-dev` is dated 17 Dec. The release page shows no years; assumed 2026. The roadmap places game turns, all units and AI *after* v0.3, so it is **not playable start to finish**. Ships a prebuilt Ubuntu binary. Builds with CMake; dependencies are FreeType, SDL2, SDL2_image, GL/GLU, GLEW, uuid, yaml-cpp. Accepts GOG, Steam (Planetary Pack), Loki and "Legacy" installs via `--smacpath`. [GitHub](https://github.com/afwbkbc/glsmac), [releases](https://github.com/afwbkbc/glsmac/releases) |
| **Wine (recommended)** | A March 2025 GOG thread describes the GOG build working under Wine and Lutris. [GOG forum](https://gog.com/forum/sid_meier_s_alpha_centauri_/alpha_centauri_on_linux_using_wine). Ubuntu 26.04 ships `wine` 10.0 in universe. [packages.ubuntu.com](https://packages.ubuntu.com/search?keywords=wine&searchon=names&exact=1&suite=resolute&section=all) |

- **Why there's no good native option:** the source is lost or closed, and GLSMAC is still incomplete. No decompilation project was found. **Not verified:** whether community patches (Thinker mod, PRACX for high-res) work under Wine 10. I didn't research them this round.
- **Data:** the GOG/Steam "Planetary Pack" install folder, which includes Alien Crossfire.
- **Pixelbook:** 2D and very light. Run it in a Wine virtual desktop at 1200x800 (2x integer) or use high-res patches. Mouse-driven, so the touchpad works well.
- **Packaging:** offer a "SMAC (Wine)" launcher with a dedicated 32-bit prefix (`WINEPREFIX=~/.local/share/paneless/wine/smac`). The import helper runs `innoextract` on the GOG installer or copies an existing folder. Risk: the Wine route can regress between versions. GLSMAC is AGPL and fine to ship but premature.

## 16. Civilization II

**Recommendation: Wine, using Multiplayer Gold Edition (MGE) or Test of Time (ToT). Optionally use the Test of Time Patch Project.**

- **Native options:** none mature.
  - **Civ2-clone** (axx0): GPL-3.0, C#/.NET 8, Raylib, aims at Win/Linux/Mac. It can only load saves, move units and open the city screen. It has no releases (1,188 commits) and is **not playable**. [GitHub](https://github.com/axx0/Civ2-clone)
  - Decompilation: only forum-level experiments. One reports ~5,000 procedures with ~10% failing. Nothing buildable. [CivFanatics](https://forums.civfanatics.com/threads/making-a-clone-of-civ-ii.697563/page-5)
  - Freeciv and C-evo are related but aren't 1:1 clones. [GOG forum](https://gog.com/forum/sid_meiers_civilization_series/opensource_fan_made_civilization_ii_rebuild)
- **Wine:** the original 1996 release and its expansions are 16-bit and problematic. MGE and ToT are **32-bit** and reportedly run well "as far back as Wine 3". [WineHQ bug list](https://list.winehq.org/mailman3/hyperkitty/list/wine-bugs@winehq.org/thread/JTSIKOWAQI3IC3GUYIECSUXLPCS2A6ZM), [CivFanatics winevdm thread](https://forums.civfanatics.com/threads/using-winevdm-to-play-classic-versions-of-civilization-ii-or-old-civ2-fan-programs.682088/). Lutris installers exist for MGE (Civilization Chronicles) and for ToT with TOTPP. The Indeo codec install from the disc fails and the script substitutes it. [Lutris MGE](https://lutris.net/games/install/17644/view), [Lutris ToT+TOTPP](https://lutris.net/games/install/39675/view)
- **Data:** original CD only. Civ II is on GOG's *dreamlist*, i.e. **not sold** there. [GOG dreamlist](https://static.gog.com/dreamlist/game/civilization-ii-multiplayer-gold-edition-1997). I found no current Steam listing; treat as unverified, but no digital storefront is known to sell it.
- **Pixelbook:** trivial load. The UI is tiny at 2400x1600, so use a Wine virtual desktop at 1200x800, or set Wine DPI.
- **Packaging:** a Wine launcher plus a "copy from CD/ISO" helper that installs the game into a prefix. Warn users that 16-bit installers may need `winevdm` or a manual copy. Low legal risk because the user must supply the CD.

## 17. Civilization III (Complete / Conquests)

**Recommendation: Wine (GOG/Steam Complete). Ship OpenCiv3 as an optional "preview" that can reuse Civ III art.**

- **OpenCiv3** (formerly C7): Godot + C#, MIT. Latest is **v0.3 "Dutch 2", announced October 2026**. Officially **pre-alpha**, with many mechanics missing. Linux x86_64 tgz: extract and run `OpenCiv3.x86_64`, and set `CIV3_HOME` to the Civ III files to use the original graphics. It also runs standalone with placeholder art. [openciv3.org](https://openciv3.org/), [releases](https://github.com/C7-Game/Prototype/releases), [Gigazine Feb 2026](https://gigazine.net/gsc_news/en/20260209-open-civ-3)
- **Wine:** Lutris and CrossOver list Civ III Complete as working. Known issues: `msxml3` native override, black tiles on some Proton versions, and conquests.ini tweaks for native resolution or skipping videos. [Lutris](https://lutris.net/games/sid-meiers-civilization-iii-complete/), [CodeWeavers](https://codeweavers.com/compatibility/crossover/civilization-iii-complete), [Steam thread](https://steamcommunity.com/app/3910/discussions/0/600765934005657125)
- **Data:** GOG or Steam *Civilization III: Complete*.
- **Pixelbook:** a light 2D game. Run it at 1200x800 or native, because Civ III supports higher resolutions via an ini setting.
- **Packaging:** a Wine launcher with a winetricks `msxml3` step in the helper. OpenCiv3 can be bundled because it is MIT; there's no apt or Flathub package, so ship the tarball under `/opt`.

## 18. X-COM: UFO Defense

**Recommendation: OpenXcom Extended (OXCE).**

- **Status:** in January 2026 the OpenXcom project declared **OXCE the recommended version**. Original OpenXcom moved to legacy, with bugfixes only. [GamingOnLinux 2026-01-16](https://www.gamingonlinux.com/2026/01/openxcom-extended-takes-over-from-openxcom-for-the-classic-x-com-ufo-enemy-unknown), [openxcom.org blog](https://openxcom.org/2026/01/whats-the-deal-with-openxcom-extended/)
- **Latest:** **OXCE 8.7.1, builds dated 2026-09-19**. Linux offerings are a GitHub build tarball (`oxce_git_2026_09_19_1313_linux.tar.gz`), an Ubuntu 18.04 7z and an AppImage. Only the Win64 build is "officially supported"; the others are "as-is". It needs a C++17 compiler to build. [OXCE thread](https://openxcom.org/forum/index.php?topic=5258.0)
- **License:** GPL-3.0. This comes from my general knowledge of OpenXcom; I didn't re-verify it this round.
- **Completeness:** fully playable start to finish. Supports UFO Defense and Terror From the Deep, plus a large mod ecosystem. Single-player only.
- **Packaging availability:** **not in Ubuntu 26.04** (`openxcom` returns no results on [packages.ubuntu.com](https://packages.ubuntu.com/search?keywords=openxcom&searchon=names&suite=all&section=all)). **No Flathub listing found** (unverified absence). Luxtorpeda can run it from Steam. [Luxtorpeda](https://github.com/luxtorpeda-dev/luxtorpeda)
- **Data:** the original folders `GEODATA GEOGRAPH MAPS ROUTES SOUND TERRAIN UFOGRAPH UFOINTRO UNITS` go into `~/.local/share/openxcom/UFO/` (TFTD goes in `TFTD/`). Sources: GOG, Steam or CD. This is from my knowledge of OpenXcom; the UFOpaedia install page timed out, so **re-check the exact path for OXCE**.
- **Pixelbook:** 320x200 native. Use OXCE scalers or integer scaling. 6x fits 1920x1200 inside 2400x1600, or use "fit with aspect". Negligible CPU and GPU load. Touchpad is fine.
- **Packaging:** bundle the AppImage under `/opt/paneless/oxce`, or build a .deb from source in CI. Add a `.desktop` launcher and an import helper that copies the folders from a GOG installer (`innoextract`) or a Steam folder. Risks are low: an active project, GPL.

## 19. Diablo (+ Hellfire)

**Recommendation: DevilutionX.**

- **Latest:** **1.5.5, 30 Oct 2025**. Linux assets are an x86_64 AppImage and tar.xz builds for x86_64, i386 and aarch64. The release added multiplayer game-speed options and stash-corruption safeguards. [Releases](https://github.com/diasurgical/DevilutionX/releases). A 1.6.0 is discussed but **no 1.6 release was found**. [Discussion](https://www.github.com/diasurgical/devilutionX/discussions/7031)
- **License:** **Sustainable Use License, non-commercial only**, which is not OSI. This is fine for a free image, but **don't sell** the image with it bundled. [GitHub](https://github.com/diasurgical/DevilutionX)
- **Completeness:** full game plus Hellfire, with multiplayer (TCP and ZeroTier). Mature.
- **Packaging:** Flathub **`org.diasurgical.DevilutionX`** 1.5.5 (x86_64/aarch64, 104 MiB, ID verified via diasurgical.org). **Not in Ubuntu apt** (no results for `devilutionx`). [Flathub](https://flathub.org/apps/org.diasurgical.DevilutionX), [packages.ubuntu.com](https://packages.ubuntu.com/search?keywords=devilutionx&searchon=names&suite=all&section=all)
- **Data:** `DIABDAT.MPQ` from the CD or GOG installer. Hellfire adds `hellfire.mpq hfmonk.mpq hfmusic.mpq hfvoice.mpq`. **Shareware `spawn.mpq` is supported**, and the Flatpak "by default installs a demo version". Flatpak data path: `~/.var/app/org.diasurgical.DevilutionX/data/diasurgical/devilution`. **Legal check needed:** whether spawn.mpq can be pre-bundled on the image. It was freely distributed shareware, but Blizzard's redistribution terms weren't verified. Safer to let the Flatpak fetch or install its demo itself.
- **Pixelbook:** 640x480 native. DevilutionX supports integer upscaling (3x = 1920x1440 letterboxed) and custom resolutions. It runs on Raspberry Pi-class hardware, so HD 615 is trivial. Touchpad clicking works, and gamepads are supported.
- **Packaging:** preinstall the Flatpak. The helper copies MPQs into the Flatpak data dir, using `innoextract` for GOG `setup_diablo_*.exe`.

## 20. Diablo II (+ Lord of Destruction)

**Recommendation: D2Decomp (`d2d`) as the native option (new and moving fast), with Wine as the fallback. This is the 2026 headline: two decompilation or rewrite efforts now exist.**

| Project | What it is | Status (Dec 2026) |
|---|---|---|
| **D2Decomp / d2d** ([github.com/psi29a/d2decomped](https://github.com/psi29a/d2decomped)) | A from-scratch C++ engine written by behaviour-matching the original: Ghidra plus running original functions in Unicorn and comparing results. GPL-3.0-or-later. | **v0.18.0, 14 Dec 2026** ([Recomp listing](https://recompsoftware.com/p/d2decomped/)). The README marks **all five acts playable**, with Nightmare/Hell and softcore/hardcore. There are still fidelity gaps in skills and uber levels. Multiplayer: joining an original 1.14d TCP/IP host partly works; LAN hosting is in progress; no dedicated server. Linux: **AppImage `d2d-<ver>-x86_64.AppImage`, needs glibc ≥ 2.41, no FUSE 2 needed**, plus an experimental `.flatpak` (not on Flathub). Build: C++23, CMake ≥ 3.28, Ninja, SDL3 (Ubuntu ≥ 25.04), OpenAL, zlib, libcurl, Qt 6.5+ for the launcher, StormLib. In October 2026 the author's blog said only Acts I–III were done, so progress is rapid. [Mindwerks blog 2026-10-16](https://mindwerks.net/blog/2026/10/16/playing-diablo-ii-natively-on-linux/). Opt-in crash reporting (Sentry) is off by default. |
| **Redivivus** ([github.com/jaenster/redivivus](https://github.com/jaenster/redivivus)) | A matching decompilation of 1.14d `Game.exe` to C++, MIT. | The README reports all 14,887 functions matched on the `byte-match` branch. An IndieKings article (2026-11-30) reports 85.0% byte-identical, so **figures conflict and depend on the measurement point**. Single-player full playthrough completed; Battle.net is out of scope. **Linux native: conflicting.** The README lists Linux x86_64/arm64 (clang) builds in CI. The article says the main output is a 32-bit Windows `d2.exe` and that "native Linux not started". **No binaries are distributed.** [IndieKings](https://www.indiekings.com/2026/11/redivivus-diablo-2-1-14d-cpp-decompilation-ghidra-mcp.html) |
| d2hausos | A byte-matching decomp of D2 1.00, listed on GitHub topics. | Not evaluated. [GitHub topic](https://github.com/topics/diablo-2) |
| Wine | Classic D2 1.14d runs well under Wine. | Reliable fallback. This is general knowledge; no specific citation was gathered this round. |

- **Data:** D2 + LoD **patched to 1.14d**. d2d refuses to start otherwise, and its launcher can apply `LODPatch_114d.exe`. Diablo II: Resurrected data is **not** used. Sources: original CDs, or the Battle.net "classic" digital keys. A 2025 third-party article says these were still sold at $9.99 each; **not verified against the live Blizzard shop**. [Expertbeacon](https://expertbeacon.com/is-diablo-2-free-now/), [Blizzard support](https://battle.net/support/en/article/285447). The classic installers are Windows .exe files, so the import helper must run the installer under Wine once, or extract the MPQs.
- **Pixelbook:** the original is 800x600 2D. d2d's renderer and resolution options **weren't documented** in the sources, so rate it B pending a test. glibc ≥ 2.41 should be satisfied by Ubuntu 26.04, which ships glibc 2.42 or newer; **not verified**.
- **Packaging:** ship the d2d AppImage as "Diablo II (native, experimental)" plus a Wine launcher as "Diablo II (classic)". Risks: legal, since Blizzard is an active rights-holder and hasn't been reported responding (unknown). Churn: weekly releases. Ship an updater script instead of pinning.

## 21. Baldur's Gate II

**Recommendation: buy and run BG2: Enhanced Edition's official Linux build. For classic BG2/ToB owners, use GemRB.**

- **BG2:EE (Beamdog):** an official native Linux build on GOG and Steam. **Known problem:** it links against **OpenSSL 1.0.x (`libssl.so.1.0.0`)**, which modern distros lack. The community fix is bundling old libssl/libcrypto in the game dir plus `LD_LIBRARY_PATH` in `start.sh`, or running through the Steam runtime. [GOG forum](https://www.gog.com/forum/baldurs_gate_series/linux_version_openssl_mismatch), [Lutris forum](https://forums.lutris.net/t/cant-play-baldurs-gate-ii-libssl-so-1-0-0/19867). On Steam, the Steam runtime usually supplies it. For GOG, the import helper would need to provide a compat libssl1.0. That's a security concern, so it should be confined to the game dir.
- **GemRB:** GPL-2.0 (my general knowledge, not re-verified). **0.9.5, 23 Mar 2026**: "Riches beyond compare edition", and GamingOnLinux says it makes BG2:EE "playable". Classic BG2 has long been playable, but **"completable" isn't explicitly confirmed** in the sources. Only IWD2 is declared fully completable (0.9.4). Multiplayer is reportedly unsupported. [gemrb.org](https://gemrb.org/2026/03/23/gemrb-0-9-5-released.html), [GamingOnLinux](https://www.gamingonlinux.com/2026/03/infinity-engine-open-source-remake-gemrb-0-9-5-gets-baldurs-gate-ii-enhanced-edition-playable), [releases](https://github.com/gemrb/gemrb/releases)
- **Packaging:** apt `gemrb`, `gemrb-baldurs-gate-2` and `gemrb-baldurs-gate-2-data` at **0.9.4** in resolute ([packages.ubuntu.com](https://packages.ubuntu.com/search?keywords=gemrb&searchon=names&suite=all&section=all)). Flathub **`org.gemrb.gemrb` 0.9.5** ([Flathub](https://flathub.org/apps/org.gemrb.gemrb)). `game-data-packager` lists BG2 support. [g-d-p list](https://game-data-packager.debian.net/available.html)
- **Data:** classic BG2 (+ Throne of Bhaal) CD/GOG install (`chitin.key`, `data/`, `override/`, `dialog.tlk`), or a BG2:EE purchase.
- **Pixelbook:** a 2D Infinity Engine game. BG2:EE has UI scaling built in, and GemRB supports a custom resolution plus scaling. Low load. The touchpad suits the point-and-click RTwP play.
- **Packaging:** preinstall GemRB from apt (simplest, in the distro security pipeline) or Flatpak (newer). Ship a helper that registers the user's install path in `GemRB.cfg`. Provide a doc note and a libssl shim recipe for BG2:EE GOG Linux.

## 22. Fallout 2

**Recommendation: fallout2-ce (Community Edition).**

- **What it is:** a fully reverse-engineered engine reimplementation by Alexander Batalov.
- **Latest:** **v1.3.0, 21 Apr 2024**, with no newer tagged release. [Releases](https://github.com/alexbatalov/fallout2-ce/releases). Check commit activity before pinning; the date of the latest commit wasn't visible.
- **License:** **Sustainable Use License** (non-commercial, not OSI). [GitHub](https://github.com/alexbatalov/fallout2-ce)
- **Completeness:** playable start to finish. Widely used, and packaged on NixOS and SlackBuilds. [MyNixOS](https://mynixos.com/nixpkgs/package/fallout2-ce), [SlackBuilds](https://www.slackbuilds.org/repository/15.0/games/fallout2-ce/). Single-player.
- **Packaging availability:** **not in Ubuntu apt**, and **no Flathub listing found** (`com.github.alexbatalov.fallout2-ce` returns 404; absence otherwise unverified). The upstream README instructs you to put the `fallout2-ce` binary in the game folder and install `libsdl2-2.0-0`. Builds with CMake against SDL2.
- **Data:** `master.dat`, `critter.dat`, `patch000.dat` and `data/`, all lowercase or all uppercase, consistent with `fallout2.cfg`. GOG: `innoextract setup_fallout2_*.exe -I app`. Steam and Epic also work. Sister project fallout1-ce covers Fallout 1 (not researched).
- **Pixelbook:** 640x480 native, with configurable resolution and scaling via `f2_res.ini`. Use 1200x800 (2x). The load is trivial. Touchpad is fine.
- **Packaging:** build a .deb in CI (CMake + SDL2) and install it to `/opt/paneless/fallout2-ce`. The launcher runs inside `~/.local/share/paneless/fallout2/` once the data is imported. Risks: single-maintainer project with slowed releases. The SUL license forbids commercial redistribution.

## 23. The Elder Scrolls III: Morrowind

**Recommendation: OpenMW.**

- **Latest stable:** **0.51.0**, tagged 30 May 2026 and announced 19 Jun 2026. **0.50.0** was tagged 28 Oct 2025. **0.52.0 is at release candidate** (Nov 2026). [GitLab tags](https://gitlab.com/OpenMW/openmw/-/tags), [FreeGameDev planet](https://planet.freegamedev.net/2026/06/19/openmw-0-51-0-released/), [GamingOnLinux 0.52 RC](https://www.gamingonlinux.com/2026/11/openmw-0-52-0-for-morrowind-gets-a-fresh-release-candidate-to-test-new-features/)
- **License:** GPL-3.0.
- **Completeness:** the main quest and both expansions are completable. Lua modding is supported. Multiplayer exists only in the separate TES3MP fork, whose current status wasn't verified.
- **Packaging:** apt `openmw`, `openmw-launcher`, `openmw-cs` and `openmw-data` at **0.49.0** in resolute (universe). Flathub **`org.openmw.OpenMW` 0.51.0** (verified via openmw.org). [packages.ubuntu.com](https://packages.ubuntu.com/search?keywords=openmw&searchon=names&suite=all&section=all), [Flathub](https://flathub.org/apps/org.openmw.OpenMW). **Prefer the Flatpak** for currency, or apt for zero-network installs.
- **Data:** `Data Files/` with `Morrowind.esm/.bsa`, `Tribunal.esm/.bsa` and `Bloodmoon.esm/.bsa`, from GOG/Steam GOTY or the CD. `openmw-wizard` (launcher) can import directly from the CD or install media and from `Morrowind.ini`. g-d-p lists Morrowind with a demo entry. [g-d-p list](https://game-data-packager.debian.net/available.html)
- **Pixelbook:** OpenMW is the heaviest title in this batch. Expect playable but not maxed frame rates on HD 615: reduce view distance, turn off shadows and distant terrain, and run around 1600x1067 or 1200x800 with UI scaling. No benchmark was found for HD 615; this is an estimate. Thermal throttling is likely in long sessions, so cap FPS at 30–45 for battery. GUI scaling is set in `settings.cfg`.
- **Packaging:** preinstall OpenMW (Flatpak or apt). The `.desktop` file runs `openmw-launcher`, and the first run triggers the wizard to point at the data. Risks are low: a very active project.

## 24. Half-Life

**Recommendation: the official native Linux build via Steam.**

- **Official:** the Half-Life 25th Anniversary Update (Nov 2023) made **the native Linux runtime the default**, made the game Steam Deck Verified, added a software renderer to the Linux build, and added controller support. The old build lives on the `steam_legacy` branch. [GamingOnLinux](https://www.gamingonlinux.com/2023/11/half-life-25th-anniversary-update-brings-half-life-uplink-steam-deck-support)
- **Steam on 26.04:** `steam-installer` 1:1.0.0.85 in **multiverse** (requires i386 multiarch). [packages.ubuntu.com](https://packages.ubuntu.com/search?keywords=steam-installer&searchon=names&suite=resolute&section=all)
- **Alternative, Xash3D FWGS:** an open-source GoldSrc-compatible engine with "Steam Half-Life (HLSDK 2.5) support". Renderers are OpenGL, GLES1/2 and Software. Releases are "continuous" builds; Linux gets an AppImage or a Waf build. Data: copy the `valve/` dir from Steam. WON versions are unsupported. [GitHub](https://github.com/FWGS/xash3d-fwgs). The status post for Dec 2025 notes FFmpeg video playback replaced VfW and protocol 48 was dropped. [Status post](https://snmetamorph.github.io/posts/xash3d-fwgs-dec-2025). License: GPL-3.0 (my knowledge; the repo page didn't display it, so treat as unverified). **No Ubuntu package, no Flathub app found.**
- **Data:** a Steam purchase (Half-Life is not on GOG). No freeware data. The *Uplink* demo was mentioned as part of the 25th-anniversary update; its redistributability wasn't verified.
- **Pixelbook:** GoldSrc is very light. Native 2400x1600 is fine on HD 615, but HUD and fonts get small. The 25th-anniversary build added better HUD scaling (unverified detail). FPS shooters need a mouse; the touchpad is poor for this.
- **Packaging:** preinstall Steam (multiverse, i386) or leave it as an opt-in. Add a "Half-Life (Steam)" launcher (`steam steam://rungameid/70`). Optionally offer Xash3D FWGS as an AppImage for offline, Steam-less play after importing `valve/`.

## 25. Deus Ex (2000)

**Recommendation: Wine for the full, stable experience. Offer DX RUST as an "experimental native" option.**

- **Decompilation:** **none found for the original Deus Ex.** The decomp that exists is for *Human Revolution* (cdcEngineDXHR, non-matching). [awesome.ecosyste.ms](https://awesome.ecosyste.ms/projects/github.com%2Frrika%2FcdcEngineDXHR)
- **DX RUST** ([github.com/Grissyelda/dx-rust](https://github.com/Grissyelda/dx-rust)): a from-scratch engine rebuild in Rust/Bevy, GPL-3.0-or-later.
  - "Classic" mode: campaign complete, final bug-fixing before 1.0. "Modern" mode: playable, in polish. Co-op and deathmatch are listed.
  - Latest preview **v0.10.0, 31 Oct 2026**. The developer says "the whole game is implemented", but a full playthrough check is pending and later missions may be buggy. [Mixed News 2026-11-02](https://mixed-news.com/en/deus-ex-dx-rust-steam-deck-preview-gamepad/)
  - Linux build is `dxrust-linux-x64.tar.gz` with `dxlauncher`. Building needs Rust ≥ 1.95 and `libwayland-dev libasound2-dev libudev-dev libxkbcommon-dev`.
  - Data: Deus Ex **GOTY** (Steam/GOG).
- **SurrealEngine** (an open-source Unreal Engine 1 reimplementation): Deus Ex only boots to the intro flyby, and the focus is on UT/Unreal. [GamingOnLinux 2024](https://gamingonlinux.com/2024/01/surreal-engine-is-an-open-source-reimplementation-of-unreal-engine-for-classic-games)
- **Official remaster:** Aspyr's *Deus Ex Remastered* was **indefinitely delayed** in Dec 2025. [GamingOnLinux](https://www.gamingonlinux.com/2025/12/aspyr-have-indefinitely-delayed-deus-ex-remastered/comment_id=287149)
- **Wine:** works well. Community renderers (Kentie's launcher, D3D10/D3D9 or OpenGL renderers) are standard, plus a community Wine wrapper. [GOG forum](https://www.gog.com/forum/deus_ex_series/deus_ex_for_linux/page1)
- **Pixelbook:** UE1 under Wine with the OpenGL or D3D9 (via WineD3D/DXVK) renderer is fine at native resolution, but the UI is tiny, so use 1200x800. DX RUST (Bevy/wgpu, Vulkan on ANV) is **untested on HD 615**: it may be heavy in "Modern" mode, so use "Classic". It needs a mouse.
- **Packaging:** a Wine launcher plus an `innoextract` GOG import. Ship DX RUST as an optional download or update script rather than preinstalling it, given the rapid pre-1.0 churn.

## 26. Quake III Arena

**Recommendation: ioquake3 from apt, with OpenArena preinstalled as the free playable content.**

- **ioquake3:** GPL-2.0 (id's 2005 source release). It has no tagged GitHub releases ([ioq3 releases](https://github.com/ioquake/ioq3/releases)). Ubuntu 26.04 ships a **snapshot `1.36+u20251228.3ef30e75+dfsg-1`** (universe) as `ioquake3` and `ioquake3-server`. [packages.ubuntu.com](https://packages.ubuntu.com/search?keywords=ioquake3&searchon=names&suite=resolute&section=all). Flathub has `org.ioquake3.ioquake3` (community, unverified). [Flathub](https://www.flathub.org/apps/org.ioquake3.ioquake3)
- **Debian/Ubuntu glue:** `quake3` (launcher wrapper, version 87) and `quake3-data`, plus `game-data-packager`, which turns the user's `pak0.pk3` into a local .deb. All are in resolute. [packages.ubuntu.com](https://packages.ubuntu.com/search?keywords=quake&searchon=names&suite=resolute&section=all), [g-d-p](https://packages.ubuntu.com/search?keywords=game-data-packager&searchon=names&suite=resolute&section=all)
- **Alternative, Quake3e:** an optimized fork with a **Vulkan renderer**, with dated releases (2026-10-14) and rolling builds. [Releases](https://github.com/ec-/Quake3e/releases). Flathub has `io.github.ec_.Quake3e.OpenArena` for OpenArena. [Flathub](https://flathub.org/id/apps/io.github.ec_.Quake3e.OpenArena)
- **Completeness:** full single-player ladder plus online multiplayer; Team Arena is supported.
- **Data:** `baseq3/pak0.pk3` from the CD, Steam or GOG, plus the 1.32 point-release paks `pak1–8.pk3` (id's freely downloadable patch data; g-d-p handles this). **Bundleable free content: OpenArena** (`openarena` 0.8.8, all GPL data, in resolute). [packages.ubuntu.com](https://packages.ubuntu.com/search?keywords=openarena&searchon=names&suite=resolute&section=all). The Q3 demo pak's redistribution terms weren't verified, and g-d-p doesn't mark Q3 as having a demo, so **don't bundle the Q3 demo**.
- **Pixelbook:** excellent. ioquake3 runs Q3 at native 2400x1600 at well over 60 fps on Gen9 iGPUs (estimate; no specific benchmark found). Set `r_mode -1` with `r_customwidth/height`, and use `cg_scaleHUD`-style options or Quake3e's `r_renderScale` for battery. Set `com_maxfps 60`.
- **Packaging:** preinstall `ioquake3`, `quake3`, `openarena` and `game-data-packager` from apt. The import helper runs `game-data-packager quake3 /path/to/media` and installs the resulting .deb.

## 27. Counter-Strike 1.6

**Recommendation: the official Steam Linux build.**

- **Official:** the Steam store lists **Windows, macOS, SteamOS + Linux**. Linux minimum: Ubuntu 12.04, OpenGL 2.1. [Steam store](https://store.steampowered.com/app/10/CounterStrike/). Online play needs Steam (VAC servers).
- **Alternative:** Xash3D FWGS plus **cs16-client** (Velaron), an open-source CS 1.6 client reimplementation.
  - Continuous builds for Linux i386, Windows, Android and Vita.
  - Requires the Steam `valve/` and `cstrike/` folders.
  - YaPB bots are credited.
  - Compatibility with official Steam servers wasn't stated.
  - [GitHub](https://github.com/Velaron/cs16-client)
- **Data:** a Steam purchase. CS 1.6 isn't sold elsewhere, and there's no freeware data.
- **Pixelbook:** trivially light. Needs a mouse.
- **Packaging:** a Steam launcher (`steam://rungameid/10`). Don't preinstall Steam games: Steam ToS and DRM mean the user installs them through Steam.

## 28. Doom (1993)

**Recommendation: preinstall a modern port and a vanilla port, plus Freedoom and the shareware WAD.**

- **UZDoom** (GZDoom successor, GPL-3.0): **5.0 released Aug 2026**, with an overhauled multiplayer system and a critical security fix. Flathub **`org.zdoom.UZDoom` 5.0.4** (12/17/2026, verified via zdoom.org). The Snap is at 5.0.3. **Not in Ubuntu apt**: no `*zdoom*` packages in resolute. [GamingOnLinux](https://gamingonlinux.com/2026/08/gzdoom-successor-uzdoom-5-0-is-officially-out-now), [Flathub](https://flathub.org/apps/org.zdoom.UZDoom), [packages.ubuntu.com](https://packages.ubuntu.com/search?keywords=zdoom&searchon=names&suite=resolute&section=all). The Flatpak restricts file access to `~/.var/app/org.zdoom.UZDoom/` by default.
- **In resolute apt** ([packages.ubuntu.com](https://packages.ubuntu.com/search?keywords=doom&searchon=names&suite=resolute&section=all)):
  - Vanilla-accurate: `chocolate-doom` 3.1.1 (upstream 3.1.1 ≈ Aug 2025 per the [Debian tracker](https://tracker.debian.org/pkg/chocolate-doom/news/?page=1)), `crispy-doom` 7.1.
  - Limit-removing/MBF21: `dsda-doom` 0.29.4, `woof-doom` 15.3.0.
  - Other: `doomsday` 2.3.1.
  - Data: `freedoom` 0.13.0 (Jan 2024, [DoomWiki](https://doomwiki.org/wiki/Freedoom/Version)) and `doom-wad-shareware` 1.9 (multiverse, [package page](https://packages.ubuntu.com/resolute/doom-wad-shareware)).
- **Data:** `DOOM.WAD` (registered/Ultimate Doom) from GOG/Steam. The 2024 *DOOM + DOOM II* release (KEX) ships `doom.wad`, `doom2.wad` and `id1.wad` (Legacy of Rust), usable in MBF21 ports. [DoomWiki](https://www.doomwiki.org/wiki/Doom_%2B_Doom_II). `game-data-packager` supports Doom, including the demo/shareware. [g-d-p list](https://game-data-packager.debian.net/available.html). **Bundleable: Freedoom (BSD) and shareware `doom1.wad`** (Ubuntu ships it in multiverse, so it is redistributable under its terms).
- **Pixelbook:** everything runs. Chocolate Doom's 320x200 is aspect-corrected to 4:3; use fullscreen integer scaling (`integer_scaling 1` → 1920x1440). UZDoom's GL renderer at native resolution is OK on HD 615 for vanilla maps; use a lower render scale for heavy mods. Crispy and Woof offer a 2x "hires" mode.
- **Packaging:** preinstall `chocolate-doom`, `crispy-doom`, `freedoom`, `doom-wad-shareware` and `game-data-packager` from apt, plus the UZDoom Flatpak. A launcher menu offers "Freedoom", "Doom Shareware" and "Doom (your WAD)". The import helper copies the WAD into `~/.local/share/games/doom/` (searched by Chocolate/Crispy/dsda/Woof) and into the UZDoom Flatpak path, or runs `game-data-packager doom`.

---

## Packaging plan: `paneless-games` bundle

### Tier 0: shared infrastructure (always preinstalled)

- `flatpak` with the Flathub remote, `innoextract` (GOG installers), `p7zip`/`unshield`/`cabextract` (CD and installer extraction), `game-data-packager` (universe), and `wine` 10.0 (universe) with i386 multiarch. Optionally, `steam-installer` (multiverse; needs i386).
- A `paneless-import` helper (bash or Python + zenity, styled for Win2K), run as "Add your game files…":
  1. The user picks a source: a GOG `setup_*.exe`, a mounted CD/ISO, an existing install folder, or a Steam library.
  2. The helper detects the game by file signatures, e.g. `DIABDAT.MPQ`, `master.dat`, `Morrowind.esm`, `pak0.pk3`, `DOOM.WAD`, `GEODATA/`, `chitin.key`, `d2data.mpq`.
  3. It copies or extracts **only into `~/.local/share/paneless/<game>/`** (or the engine's Flatpak data dir) and verifies MD5s against known-good lists.
  4. It enables the corresponding `.desktop` launcher by toggling `NoDisplay=` and drops a Win2K-style Start Menu entry under "Games".
- Per-game launchers live in `/usr/share/applications/paneless-<game>.desktop` as wrappers that check for data and offer the import step if it is missing.
- Pixelbook defaults set by the wrappers: FPS caps (60, or 30–45 for OpenMW), integer scaling, `SDL_VIDEO_*` hints, and Wine virtual desktops at 1200x800 for low-res Windows games. Optionally `powerprofilesctl launch -p balanced` wrapping.

### Tier 1: playable out of the box (engine plus free, redistributable data)

| Title | Engine | Free data |
|---|---|---|
| Doom | `chocolate-doom`, `crispy-doom` (apt). UZDoom (Flatpak) | `freedoom`, `doom-wad-shareware` (apt) |
| Quake III–style | `ioquake3` (apt) | `openarena` (apt) |
| Diablo shareware | DevilutionX Flatpak | Its own built-in demo install. **Don't pre-bundle `spawn.mpq` until its license is checked** |

### Tier 2: engine preinstalled, user data required (native)

| Title | Engine source |
|---|---|
| X-COM | OXCE: AppImage or CI .deb (`/opt`) |
| Diablo (full) | DevilutionX (Flatpak) |
| Fallout 2 | fallout2-ce: CI .deb from source (SDL2) |
| Morrowind | OpenMW (Flatpak 0.51, or apt 0.49) |
| Baldur's Gate II (classic) | GemRB (apt 0.9.4, or Flatpak 0.9.5) |
| Quake III Arena (full) | ioquake3 + `quake3` + g-d-p (apt) |
| Doom (full) | as Tier 1 + import |
| Half-Life (offline) | optional Xash3D FWGS AppImage + Steam `valve/` import |

The **Sustainable Use License** titles (DevilutionX, fallout2-ce) are fine on a free image, but the image **must not be sold** with them included.

### Tier 3: storefront-native (official Linux builds, installed via the user's account)

- Half-Life, Counter-Strike 1.6: Steam Linux builds via `steam-installer`.
- Baldur's Gate II: Enhanced Edition: GOG/Steam Linux build. The helper offers the libssl1.0 shim for the GOG build, confined to the game dir.

### Tier 4: experimental native (opt-in "Get experimental engine" script, not preinstalled)

| Title | Engine | Notes |
|---|---|---|
| Diablo II | D2Decomp `d2d` AppImage (v0.18.0, needs 1.14d data) | Redivivus (build-from-source) is listed for reference only |
| Deus Ex | DX RUST v0.10 preview | |
| Alpha Centauri | GLSMAC v0.3 | |
| Civ III | OpenCiv3 v0.3 Dutch 2 | |
| Civ II | Civ2-clone | Not recommended yet; no releases |

The rationale is rapid churn and pre-1.0 status. A script fetching the latest upstream release (with checksum) is better than freezing a stale binary into the image.

### Tier 5: Wine-only (launcher plus prefix templates)

- **Alpha Centauri** (GOG), **Civilization II** (MGE/ToT CD; 32-bit), **Civilization III Complete** (GOG/Steam; `msxml3`), **Deus Ex GOTY** (GOG/Steam; community renderers), **Diablo II classic** (fallback).
- Ship one 32-bit-capable prefix template per game, with preset `winecfg` virtual desktop settings and DPI tweaks. Never ship Windows game binaries.

### Risks summary

- **Legal:** no proprietary data in the image. Free data is limited to Freedoom, `doom-wad-shareware` (multiverse) and OpenArena. Blizzard titles (Diablo, Diablo II) carry active-rights-holder risk for decomp engines; there is no known takedown as of Dec 2026, but that is unverified.
- **Abandonment / slow upstream:** fallout2-ce (no release since Apr 2024) and GLSMAC (slow).
- **Build breakage:** d2d needs SDL3, Qt 6.5 and glibc ≥ 2.41. These should be satisfied on 26.04 but haven't been tested. OXCE only officially supports Windows builds.
- **Version lag in apt:** OpenMW 0.49 vs 0.51, GemRB 0.9.4 vs 0.9.5. Prefer the Flatpaks for these.
- **BG2:EE's OpenSSL 1.0 dependency** is a security smell; isolate it.

### Unverified items, flagged

- Exact OXCE data path and license text (UFOpaedia timed out).
- Xash3D FWGS license, and whether it or OXCE has a Flathub app.
- Whether fallout2-ce is on Flathub (the `com.github.alexbatalov.fallout2-ce` page returned 404; other IDs weren't checked).
- Redivivus native-Linux status (README vs. article conflict).
- d2d renderer and HiDPI options.
- Diablo II classic still being sold on Battle.net.
- Civ II on any digital storefront.
- Whether `spawn.mpq` and the Q3 demo pak can be redistributed.
- HD 615 performance figures, which are estimates only, especially OpenMW and DX RUST.
