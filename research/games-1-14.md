# PANELESS Pixelbook: native-Linux options for classic games 1–14

Research date: 2026-12-21/22. Target: Xubuntu 26.04 LTS "resolute" (amd64), Pixelbook 2017 (i5-7Y57 / m3-7Y30, Intel HD 615, 2400x1600 3:2, passively cooled).
Method: web search and fetch only (GitHub REST API for release dates, packages.ubuntu.com for apt status, Flathub pages). Nothing was downloaded, built or installed.

**Legend**
- **Native?** Y = mature native engine or port; P = native but preview/alpha (new in late 2026, not proven start to finish); N = Wine/Proton only.
- **Pixelbook rating:** A = runs very well, low power. B = good, with minor caveats. C = playable, but heavy or with notable caveats. D = poor.
- **[UNVERIFIED]** marks claims I could not confirm from a primary source.

> **Late-2026 context:** A wave of reimplementations and static recompilations appeared in Nov–Dec 2026. It covers StarCraft (Koprulu Sector), Warcraft III (OpenRealm / Open Work Work / OpenWar3), RA2 (VERA20K), SimCity 2000 (OpenSC2K), SimCity 3000 (OpenSc3k) and AoE2 (aoe2-on-browser). Most of these repos are weeks old. Some have AI co-authored commits, and some have no stated or unclear licences. Treat them as **opt-in "preview" engines**, not image defaults, until they have survived a few months.

---

## Summary table

| # | Game | Recommended route | Native? | Packaging source | Data needed (user-supplied) | Pixelbook |
|---|------|------------------|---------|------------------|-----------------------------|-----------|
| 1 | Age of Empires II | Wine: AoK/AoC 2.0 (CD) or AoE2 HD. DE via Proton only if needed. openage is not playable yet | N (openage and an AoC static recomp are experimental) | Wine (apt `wine`); openage built from source | AoK + AoC CDs, or Steam AoE2 HD/DE | B (classic) / C–D (DE) |
| 2 | StarCraft + Brood War | Koprulu Sector (native C/SDL3 reimplementation) as a preview, with Wine + 1.16.1 as the stable fallback | P | GitHub tarball (linux-x86_64) / Wine | BW 1.16.1 / 1.17 / 1.18 install or StarCraft: Remastered | A |
| 3 | Warcraft III (RoC+TFT) | Wine (classic CD, patched to 1.26–1.29), plus the Open Work Work AppImage as a native preview | P | Wine / AppImage / OpenRealm Flatpak bundle | Classic MPQs (`War3*.mpq`); OWW needs patch 1.29.2. Reforged CASC data is **not** accepted | B |
| 4 | Red Alert 2 / Yuri's Revenge | Wine + CnCNet client (full fidelity), plus VERA20K as a native preview | P | Wine / VERA20K AppImage + .deb | RA2+YR from Steam/EA app or CDs (`ra2.mix`, `ra2md.mix`, …) | B |
| 5 | Warcraft II | Wargus (Stratagus); fallback is the DOS version in DOSBox | Y | Wargus AppImage (not in Ubuntu apt) / `dosbox-x` (universe) | Original DOS CD (BNE reportedly not usable); GOG = [UNVERIFIED] | A |
| 6 | C&C Red Alert | OpenRA (Red Alert mod) + Vanilla Conquer (faithful original) | Y | Flathub `net.openra.OpenRA`, AppImage; Vanilla Conquer CI zips | Freeware (2008) RA data, which OpenRA downloads itself; CDs; Remastered | A |
| 7 | SimCity 2000 | DOSBox (DOS version, e.g. GOG) as the stable route; OpenSC2K as a native preview | Y (DOSBox) / P (OpenSC2K) | `dosbox-x` apt or DOSBox Staging Flatpak; OpenSC2K tarball | GOG SC2000 SE (DOS) or Win95/DOS CD | A |
| 8 | SimCity 3000 Unlimited | Wine (Steam/CD) as the stable route; OpenSc3k as a native preview; Loki native as a curiosity | P | Wine / OpenSc3k zip / Loki CD + sc3u-linux script | SC3U install (`Apps/Sys`, `Res`), Steam or CD | B |
| 9 | SimCity 4 Deluxe | Wine/Proton (no native option exists) | N | Wine / Steam Proton | SC4 Deluxe (Steam/EA/CD; GOG = [UNVERIFIED]) | C |
| 10 | RollerCoaster Tycoon 2 | OpenRCT2 | Y | apt `openrct2` (multiverse, 0.4.31) or Flathub `io.openrct2.OpenRCT2` (0.5.8) | RCT2 (GOG/Steam/CD) or RCT Classic | A |
| 11 | Caesar III | Augustus (enhanced) or Julius (vanilla-faithful) | Y | Flathub `com.github.keriew.augustus`, `com.github.bvschaik.julius`, AppImage | Caesar 3 (GOG/Steam/CD), patched to 1.0.1.0 | A |
| 12 | The Sims | Simitone (community fork) as a preview; Wine for the Legacy Collection or Complete Collection | P | GitHub zip (Linux x64, .NET/MonoGame) / Wine | The Sims Complete Collection (Simitone); Legacy Collection works only via Proton | B |
| 13 | Dungeon Keeper 2 | Wine (GOG). OpenKeeper is a WIP | N (OpenKeeper WIP) | Wine | GOG DK2 / CD | B |
| 14 | Heroes of Might and Magic III | VCMI | Y | Flathub `eu.vcmi.VCMI` (1.7.5); apt `vcmi` 1.7.3 (multiverse); `ppa:vcmi/ppa` | SoD or Complete (GOG offline installer, CD); HD Edition import since 1.7 | A |

---

## Cross-cutting Pixelbook notes (apply to all games)

- **Integer scaling at 2400x1600.** These are the integer scales that fit the panel:
  - 640x480 ×3 = 1920x1440
  - 800x600 ×2 = 1600x1200
  - 1024x768 ×2 = 2048x1536
  - 1200x800 ×2 = **exactly** 2400x1600, the ideal internal resolution for engines with free resolution (OpenRCT2, VCMI, OpenRA, Augustus, Wargus, OpenSC2K).
- **2D DirectDraw games under Wine** (RA2, Caesar III original, AoE2 classic, SC3U): an open-source ddraw wrapper such as **cnc-ddraw** (MIT, by FunkyFr3sh) is the usual way to get OpenGL presentation with integer or aspect scaling and lower CPU use. CnCNet already ships its own ddraw renderer for RA2 ([GamingOnLinux](https://www.gamingonlinux.com/articles/cncnet-are-providing-red-alert-tiberian-sun-with-an-updated-renderer-using-opengl-for-better-wine-support.12361)). cnc-ddraw's licence and features come from memory: [UNVERIFIED in this pass].
- **Thermals and battery.** HD 615 is a 4.5 W-class part. Every native 2D engine in this list idles the GPU nicely. Proton titles with DXVK (AoE2 DE, SC4) will hold the SoC near TDP and throttle. Cap frame rates (most engines have a vsync or FPS limit; use `DXVK_FRAME_RATE=60` or `30` for Wine).
- **Touchpad.** RTS games need right-click and edge-scroll. Enable tap-to-click plus two-finger tap = right click in Xfce, and disable "disable touchpad while typing" for RTS (hotkeys plus mouse). Recommend a USB/BT mouse for RTS in the import helper's README.
- **Wine on 26.04.** The Ubuntu `wine` package is fine for these titles. A WOW64 build ("new wow64") handles 32-bit games without i386 multiarch on recent Wine. [UNVERIFIED: whether Ubuntu 26.04's wine is built with wow64 mode by default; check before deciding whether to enable i386 multiarch.]
- **Ubuntu components.** The two engines packaged in Ubuntu (`vcmi`, `openrct2`) are in **multiverse**, not universe ([vcmi](https://packages.ubuntu.com/search?keywords=vcmi&searchon=names&suite=all&section=all), [openrct2](https://packages.ubuntu.com/search?keywords=openrct2&searchon=names&suite=all&section=all)). The image must enable multiverse if we use apt for them.

---

## 1. Age of Empires II

**Recommendation:** No mature native option exists. Use **Wine** with the classic Age of Kings + Conquerors (2.0 / 1.0c, CD) or AoE2 HD, which are light and run well on HD 615. Use **AoE2: Definitive Edition via Steam Proton** only if the user owns DE, and expect it to be heavy.

**Native candidates (none ready):**
- **openage** (GPL-3.0), an engine clone of Genie. Latest release is **v0.6.0, 2024-11-26** ([GitHub API](https://api.github.com/repos/SFTtech/openage/releases?per_page=3)). It has no packages (no deb, Flatpak or AppImage), so it must be built from source ([README](https://raw.githubusercontent.com/SFTtech/openage/master/README.md)). The v0.5.0 notes call gameplay "not much more than a tech demo" ([releases](https://github.com/SFTtech/openage/releases)). **Not playable start to finish.**
- **aoe2-on-browser** (static x86→C recompilation of AoC, native Linux + WebAssembly) ([repo](https://github.com/aesaganda/aoe2-on-browser)). The README reports single-player games, sound and video working natively, multiplayer via a WebSocket relay, and determinism matching the original. However:
  - it has no stated licence for its own code (the lifter is MIT);
  - it has no releases and 2 stars;
  - you must build it yourself against your own `age2_x1.exe` and AoK/AoC ISOs (Docker or a multi-GB toolchain).
  - Campaigns are not mentioned.
  - **Experimental; do not ship.**
- [UNVERIFIED] A PS2-targeted recomp ("not playable" as of 2026-10) also exists ([aoe2-ps2-recomp](https://github.com/samuelcaldas/aoe2-ps2-recomp)).

**Wine/Proton details:**
- AoE2 DE minimum spec: Win10 64-bit, Core 2 Duo, 4 GB RAM, Intel HD 4000-class GPU with "2 GB VRAM", DX11, 15 GB disk ([Steam store](https://store.steampowered.com/app/813780/Age_of_Empires_II_Definitive_Edition/)). HD 615 exceeds HD 4000 on paper. Shared memory means the 8 GB Pixelbook gives up RAM for VRAM.
- Steam Deck status is reported as "Playable" and ProtonDB as Gold. Proton 11.0-1 fixed keyboard input ([gamingpcguru, Nov 2026](https://gamingpcguru.com/age-of-empires-on-linux-status/), [PCGuide](https://www.pcguide.com/news/steam-deck-gets-18-new-playable-games-in-latest-proton-update-as-valve-finally-releases-version-11/)). Secondary sources; check live ProtonDB.
- Why there is no native option: Microsoft and Forgotten Empires have shipped no Linux build, and no mature engine reimplementation exists.

**Data:** AoK + AoC CDs (classic), Steam AoE2 HD (app 221380) or DE (app 813780). Nothing can be bundled. The AoE2 demo is the only freely redistributable data, and its redistribution terms are [UNVERIFIED].

**Pixelbook:**
- Classic AoC at 1024x768 ×2 or 1200x800 (UserPatch / WK resolutions) is grade B and very light.
- DE at 1200x800, low settings, 30 FPS cap is grade C–D: hot, short battery life, and late-game unit counts will stutter on an m3.

**Packaging:** Provide a "AoE II (Wine)" launcher plus an import helper:
- detect the CD and copy it into a dedicated prefix (`~/.local/share/paneless/prefixes/aoe2`);
- suggest UserPatch or WololoKingdoms as user-installed extras;
- do not ship Steam DE logic beyond a "launch via Steam" desktop entry.

**Risks:** UserPatch/WK are closed-source community binaries, so do not bundle them.

## 2. StarCraft + Brood War

**Recommendation:** Ship **Koprulu Sector** as the native option, labelled "preview", and keep **Wine + StarCraft 1.16.1** as the known-good fallback.

**Koprulu Sector** ([repo](https://github.com/n0madic/KopruluSector)):
- From-scratch C/SDL3 reimplementation of SC+BW 1.17.
- Claims all 6 campaigns (64 missions, with cinematics), verified by scripted playthroughs compared against the original. It also claims melee/UMS vs AI, LAN including with original 1.17 clients, and direct-IP internet play. There is no Battle.net.
- Releases:
  - **v0.1.2, 2026-12-20**: linux-x86_64 tar.gz plus Win/macOS/Android/iOS/web
  - v0.1.0 was 2026-12-02
  - repo created 2026-11-08 ([GitHub API](https://api.github.com/repos/n0madic/KopruluSector/releases?per_page=3), [repo meta](https://api.github.com/repos/n0madic/KopruluSector))
- Licence: the README says MIT, but the GitHub API reports "NOASSERTION". **Verify the LICENSE file before bundling.**
- Build: CMake + Ninja + SDL dev packages.
- Data: BW 1.17.0.1, 1.16.1 or 1.18.8, or Remastered, read from the install or converted with `kp_convert`.

**Other native efforts:**
- **starcraft-reasm** (GPL-3.0, static recompilation of 1.16.1). i686 Linux is "playable" for campaigns, saves, movies and audio, and LAN works. It is 32-bit only, has no releases, and was created 2026-11-24 with last push 2026-11-26 and 0 stars ([repo](https://github.com/Enne2/starcraft-reasm), [API](https://api.github.com/repos/Enne2/starcraft-reasm)).
- **SC_2_PS4** (static recompilation targeting PS4 + Linux, BW 1.04, no licence stated) ([repo](https://github.com/NichlasEk/SC_2_PS4)).
- **Stargus** (Stratagus). v2.4.1 (2022) is "partially playable" ([stratagus.com](https://stratagus.com/stargus.html), [osgameclones](https://osgameclones.com/starcraft)).
- **OpenBW** is a replay/bot engine and still WIP ([recompsoftware](https://www.recompsoftware.com/p/openbw/)).
- [UNVERIFIED] "nicodlz/starcraft-match" matching-decomp research was mentioned in search results; I did not open it.

**Data:** Blizzard made SC+BW free with patch 1.18 in April 2017 ([TechCrunch](https://techcrunch.com/2017/04/18/starcraft-is-now-free-nearly-20-years-after-its-release/)). Whether that installer is still officially downloadable is [UNVERIFIED]. Even "free" Blizzard data should **not** be redistributed in the image. The import helper accepts:
- an existing install folder (`StarDat.mpq`, `BrooDat.mpq`, `patch_rt.mpq`);
- the original CDs;
- a Remastered install (via the Battle.net client in Wine).

**Pixelbook:** Grade A. 640x480 ×3 = 1920x1440 integer. Tiny CPU and GPU load.

**Packaging:**
- Ship the Koprulu tarball under `/opt/paneless/engines/koprulu` with a .desktop file and an import script that runs `kp_convert`.
- Wine fallback launcher with its own prefix.

**Risks:** The project is very new (weeks old), the licence is ambiguous, and Blizzard's attitude to reimplementations is unknown.

## 3. Warcraft III (Reign of Chaos + The Frozen Throne)

**Recommendation:** **Wine** for full fidelity. Classic CD installs patched to 1.26–1.29 run well under Wine with `-opengl` or wined3d/d8vk. [UNVERIFIED for 2026: no recent WineHQ data found.]

Offer **Open Work Work** as the native preview.

**Native candidates (all alpha):**
- **Open Work Work** ([repo](https://github.com/saschb2b/open-work-work)), MIT, a fork of OpenRealm.
  - Claims RoC + TFT campaigns, skirmish, custom maps, LAN and internet. AI, pathfinding and some abilities differ from the original.
  - **Requires patch 1.29.2 data** (`War3.mpq`, `War3Local.mpq`, `War3x.mpq`, `War3xLocal.mpq`) and refuses older patches.
  - Releases: **v0.21.1, 2026-12-20**, as AppImage + tar.gz ([GitHub API](https://api.github.com/repos/saschb2b/open-work-work/releases?per_page=2)).
  - Needs SDL2, FFmpeg for cinematics and music, and OpenGL 3.1.
- **OpenRealm / openwarcraft3** (corepunch), MIT. **v0.0.12-alpha, 2026-12-11** ships a linux-x64 tarball and a Flatpak bundle `io.github.corepunch.OpenRealm.flatpak` (not on Flathub) ([API](https://api.github.com/repos/corepunch/open-realm/releases?per_page=2), [repo](https://github.com/corepunch/open-realm)).
- **OpenWar3** (TypeScript, MIT, "Alpha"). **v0.4.58, 21 Dec 2026**, AppImage x86-64 (138 MB). Needs a TFT install ([site](https://openwar3.vercel.app/)).

**Why Wine is still primary:** All native projects are alpha, and AI and abilities differ. Patch 1.29.2 data is hard to obtain because Blizzard replaced classic downloads with Reforged, whose CASC data is not supported. [UNVERIFIED: whether a legitimate route to obtain 1.29.2 still exists.]

**Data:** Original RoC/TFT CDs plus CD keys. Reforged owners can run Reforged under Wine/Battle.net, but it is too heavy for HD 615. Wine reports show black-menu bugs in some versions ([WineHQ bug 53573](https://list.winehq.org/hyperkitty/list/wine-bugs@list.winehq.org/thread/JYQPVUELMGIDC25XLAFQ5YJ3YOJIEVEZ/)).

**Pixelbook:** Classic WC3 (D3D8 → DXVK d8vk or wined3d) is grade B at 1200x800. Reforged is grade D.

**Packaging:**
- Wine launcher + CD import helper.
- Optional "preview engines" Flatpak/AppImage group for OWW and OpenRealm, which auto-detect the MPQs from the Wine prefix.

## 4. Command & Conquer: Red Alert 2 / Yuri's Revenge

**Recommendation:** **Wine + CnCNet client** is the most faithful option and gives online play. Ship **VERA20K** as the native preview; it is the most active reimplementation by far.

**Native candidates:**
- **VERA20K** (Rust, GPL-3.0) ([site](https://vera20k.org/), [repo](https://github.com/YuriPlanet/vera20k)).
  - Repo created 2026-03-29, 1.4k stars, pushed 2026-12-21 ([API](https://api.github.com/repos/YuriPlanet/vera20k)).
  - **v0.5.2, 2026-12-20** ships `vera20k-0.5.2-linux-x64.AppImage` and `vera20k-launcher-0.5.2-linux-x64.deb` ([API releases](https://api.github.com/repos/YuriPlanet/vera20k/releases?per_page=3)).
  - Status: skirmish and online multiplayer (experimental), Quick Match, replays. Campaigns are playable solo and in co-op, but "individual missions still need testing and fixes". Some Phobos extension features are missing. It also has an experimental RA2-only (non-YR) mode.
  - Data: RA2+YR from Steam or the EA app (folder containing `ra2.mix` and `ra2md.mix`).
- **OpenRA `ra2` mod** (GPL-3.0). No releases; last push 2026-07-17 ([API](https://api.github.com/repos/OpenRA/ra2)). It needs `ra2.mix`, `language.mix` and `theme.mix` ([wiki](https://github.com/OpenRA/ra2/wiki)). Pre-alpha; skip it.
- Other early projects: OpenYR (macOS-focused, pre-alpha), RA2R, ra2-engine ([search summary](https://github.com/johnnyhuy/openyr)).
- No decompilation is confirmed. RA2/YR was **not** part of EA's Feb-2025 GPL source release, which covered TD, RA, Renegade and Generals ([Slashdot](https://games.slashdot.org/story/25/02/27/2144203/ea-releases-source-code-for-old-command-and-conquer-games)).

**Wine route:** CnCNet client under Wine no longer needs a 32-bit prefix, per a May 2025 guide ([speich.net](https://speich.net/articles/en/2021/12/19/how-to-install-the-cncnet-client-on-linux/)). CnCNet's ddraw renderer fixes slow menus ([Steam discussion](https://steamcommunity.com/app/2229850/discussions/0/560232350276969606)). Browser alternative: Chrono Divide (chronodivide.com).

**Data:** Steam "C&C: Red Alert 2 and Yuri's Revenge" (app 2229850), the EA app, or original CDs. Unlike RA1, it is not freeware.

**Pixelbook:** Grade B. Use 1200x800 in-game via CnCNet/VERA, or 800x600 ×2. Pathing-heavy large games are CPU-bound on the m3.

**Packaging:**
- VERA20K AppImage in `/opt` (or its .deb launcher).
- CnCNet + Wine launcher script that imports from a Steam library, the EA app folder, or CDs.

**Risks:** VERA20K is 9 months old and moves fast, so pin a version. EA's stance on RA2 reimplementations is unknown.

## 5. Warcraft II: Tides of Darkness

**Recommendation:** **Wargus** on the **Stratagus** engine (GPL-2.0).
- Latest stable is **v3.3.2, 2022-08-10** for both Wargus and Stratagus ([Wargus API](https://api.github.com/repos/Wargus/wargus/releases?per_page=3), [Stratagus releases](https://github.com/Wargus/stratagus/releases)).
- A continuous AppImage pre-release also exists.
- Every Wargus release includes a Linux AppImage ([Wargus README](https://github.com/Wargus/wargus)).
- Campaigns for both ToD and Beyond the Dark Portal are playable, as are skirmish and LAN/online multiplayer (Stratagus metaserver). [Campaign completeness is UNVERIFIED in this pass, but has been long-standing.]

**Packaging status:** Not in Ubuntu (no `wargus` or `stratagus` for any suite, [packages.ubuntu.com](https://packages.ubuntu.com/search?keywords=wargus&searchon=names&suite=all&section=all)). No Flathub listing was found. A Launchpad PPA exists ([launchpad.net/~stratagus](https://launchpad.net/~stratagus)), but its 26.04 support is [UNVERIFIED]. Ship the upstream AppImage, or build the `.deb` from the repo's `debian/` folder (CMake; deps SDL2, Lua 5.1, tolua++, libpng, zlib, ogg/vorbis, libmikmod).

**Data:**
- The original **DOS CD** (ToD, optionally BtDP), extracted with `wartool`. Extract from one CD only, and Wargus and Stratagus versions must match.
- The **Battle.net Edition is reported not to work** ([AUR comments](https://aur.archlinux.org/packages/wargus), [RetroPie docs](https://retropie.org.uk/docs/Stratagus)).
- GOG: GOG sells WC2 BNE. Whether GOG's package also includes the DOS ToD files usable by wartool is **[UNVERIFIED]**; one wiki says "original discs or GoG version" ([GameBrew](https://gamebrew.org/wiki/Stratagus-vita)).

**Fallback:** The DOS version in DOSBox (`dosbox-x` 2026.01.02 is in universe for resolute, [packages.ubuntu.com](https://packages.ubuntu.com/search?keywords=dosbox&searchon=names&suite=resolute&section=all)).

**Pixelbook:** Grade A. Wargus supports arbitrary resolutions, so use 1200x800, or 640x480 ×3 in DOSBox.

**Risks:** Upstream releases are infrequent (2022), and data extraction breakage has been reported in some builds ([SlackBuilds note](https://www.slackbuilds.org/repository/14.2/games/wargus/)).

## 6. Command & Conquer: Red Alert

**Recommendation:** **OpenRA** (GPL-3.0), Red Alert mod.
- Stable **release-20250330**; the latest playtest is **playtest-20261026** ([openra.net/download](https://www.openra.net/download/)).
- Flathub **`net.openra.OpenRA`** carries release-20250330 ([Flathub](https://flathub.org/apps/net.openra.OpenRA)). Per-mod AppImages are also available.
- The Snap is stale at release-20231010 ([snapcraft](https://snapcraft.io/openra.md)).
- No Ubuntu archive package; the download page points to the XtraDeb PPA.
- Full campaigns, skirmish and online multiplayer. Counterstrike/Aftermath content is partial. Note that OpenRA rebalances gameplay.

**Faithful alternative:** **Vanilla Conquer** (GPL-3.0). It is a portable source port of the TD/RA engine built on EA's 2020 Remastered source drop. EA also released the Windows RA source under GPL in Feb 2025 ([Slashdot](https://games.slashdot.org/story/25/02/27/2144203/ea-releases-source-code-for-old-command-and-conquer-games)).
- Release artifacts are CI "latest" builds: `vanilla-conquer-release-linux-*-ubuntu-24.04-x86_64` zips, last updated 2026-11-18 ([API](https://api.github.com/repos/TheAssemblyArmada/Vanilla-Conquer/releases?per_page=3)).
- Supports Counterstrike and Aftermath ([Lutris](https://lutris.net/games/install/38898/view)).
- Build: CMake + SDL2 + OpenAL.

**Data:**
- Red Alert was released as **freeware by EA in 2008**. OpenRA's first-run content installer downloads it automatically, or copies it from CDs or a C&C Remastered/Origin install.
- OpenRA states the content falls under the C&C Franchise Modding Guidelines, not GPL ([download page](https://www.openra.net/download/)).
- **Do not bundle the freeware MIX files in the image.** Redistribution rights for the freeware ISOs are ambiguous [UNVERIFIED]. Let OpenRA download them at first run instead.

**Pixelbook:** Grade A. OpenRA has HiDPI support and UI scaling ([GamingOnLinux](https://gamingonlinux.com/2017/04/openra-has-a-new-release-with-hidpi-font-rendering-more-dune-2000-missions-and-more)). It is .NET/OpenGL with moderate CPU use, so cap FPS on battery.

**Packaging:**
- Preinstall the Flatpak (also gives Tiberian Dawn and Dune 2000 for free).
- Ship Vanilla Conquer as an optional "classic" launcher with a helper that points it at RA data.

## 7. SimCity 2000

**Recommendation:** Run the **DOS version in DOSBox** (stable, native). Offer **OpenSC2K** as the native preview.

**Native options:**
- **DOSBox:** `dosbox-x` (universe) or DOSBox Staging (Flathub). GOG's "SimCity 2000 Special Edition" is DOSBox-powered and DRM-free with an offline installer. Reviewers note it is actually the DOS build, not Win95 SE ([GOG](https://www.gog.com/en/game/simcity_2000_special_edition)).
- **OpenSC2K** (Rust + Godot, MIT) ([repo](https://github.com/opensc2k/opensc2k)).
  - **v0.4.0, 2026-11-16**, Linux x64/arm64 tarballs with Godot bundled; the x64 build requires SSE4.2, which Kaby Lake has ([API](https://api.github.com/repos/opensc2k/opensc2k/releases?per_page=2)).
  - The importer accepts Win95 SE (most complete), Win3.x, Network Edition, DOS, Mac and demo data. The GOG install must be installed first, and ISOs mounted first.
  - Feature completeness (disasters, scenarios) is **[UNVERIFIED]**. Coverage dates 0.3.0 to Oct 2026 ([generationamiga](https://www.generationamiga.com/2026/09/29/simcity-2000-gets-a-modern-godot-reimplementation-with-opensc2k/)).
- No matching decompilation was found.

**Data:** GOG SC2000 SE (DOS), or original DOS/Win95 CD. The **SC2000 demo** is accepted by OpenSC2K; its redistribution rights are [UNVERIFIED], so don't bundle it.

**Pixelbook:** Grade A. DOSBox 640x480 ×3. OpenSC2K is Godot (GLES3/Vulkan), fine on HD 615.

**Packaging:**
- Preinstall `dosbox-x` (or DOSBox Staging).
- Import helper uses innoextract on the GOG installer and generates a DOSBox conf + .desktop file.
- OpenSC2K as an opt-in preview.

## 8. SimCity 3000 Unlimited

**Recommendation:** **Wine** with the Steam release (app 2741560) or the CD. **OpenSc3k** is the native preview. The **Loki native Linux port** (2000) exists but needs a period CD and compatibility hacks.

**Options:**
- **OpenSc3k** (C++/SDL3, GPL-3.0+) ([site](https://opensc3k.com/), [repo](https://github.com/drevton/OpenSc3k)). **v0.1.0, 2026-11-04**, `OpenSc3k-linux-x64.zip`, statically linked ([API](https://api.github.com/repos/drevton/OpenSc3k/releases?per_page=2)). "Under active development… rough edges". It needs an installed SC3U folder with `Apps/Sys` and `Res`.
- **Loki native:**
  - `juliogonzalez/sc3u-linux` is an install-and-patch script tested on openSUSE/Debian ([blog](https://www.juliogonzalez.es/?p=385)).
  - tetration's Python 2.7 installer ([GOG forum](https://www.gog.com/forum/simcity_series/simcity_3000_unlimited_for_linux/post19)).
  - Lutris Asgard runs Loki titles in Docker ([asgard](https://github.com/lutris/asgard/)).
  - Requires the **Loki Linux CD**; GOG/Steam data does not include the Linux binary ([GOG forum](https://gog.com/forum/simcity_series/explaining_why_linux_port_aint_on_gog)).
  - 32-bit, old glibc/SDL1.2/OSS. Fragile, so I do not recommend it as a default.
- **Wine/Proton:** see [ProtonDB 2741560](https://protondb.com/app/2741560). [UNVERIFIED tier]

**Data:** Steam SC3U (app 2741560), EA app, or CD.

**Pixelbook:** Grade B. 2D at 1024x768 ×2 = 2048x1536. Light.

**Packaging:**
- Wine launcher + import helper.
- OpenSc3k as an opt-in preview that auto-detects the Wine-installed `Apps/Res`.

## 9. SimCity 4 (Deluxe / Rush Hour)

**Recommendation:** **Wine/Proton only.** No native build and no reimplementation were found. Aspyr's Mac port is not a Linux port.

**Details:**
- ProtonDB reports are mixed. A working recipe is `PROTON_USE_WINED3D=1 PROTON_FORCE_LARGE_ADDRESS_AWARE=1 %command% -CustomResolution:enabled`, though some reports say "Installs: Yes, Opens: No" ([ProtonDB 24780](https://www.protondb.com/app/24780)).
- CrossOver and Lutris users report it running ([CodeWeavers forum](https://codeweavers.com/compatibility/crossover/forum/simcity-4?msg=56426), [GOG forum](https://gog.com/forum/simcity_series/simcity_4_for_linux)).
- Why there is no native option: EA never ported it to Linux, and I found no open engine project.
- **Tip:** run with `-CPUCount:1` (classic stability flag; [UNVERIFIED]).

**Data:** Steam "SimCity 4 Deluxe Edition" (app 24780), EA app, or CD. GOG availability is mentioned by secondary sources but **[UNVERIFIED]**.

**Pixelbook:** Grade C.
- SC4 is single-threaded and CPU-heavy, so large cities crawl on the m3-7Y30.
- Use software rendering mode or wined3d at 1200x800.
- It is Large-Address-Aware sensitive; the 8 GB model is fine.

**Packaging:** Wine launcher with a pre-made prefix template, the LAA flag and a resolution flag. Import helper for Steam or CD. Mark it "Wine – best effort".

## 10. RollerCoaster Tycoon 2

**Recommendation:** **OpenRCT2** (GPL-3.0). It is complete: the full RCT2 game and expansions, RCT1 scenarios with RCT1 data, multiplayer, and plugins.

**Versions and packaging:**
- Upstream **v0.5.8, 2026-12-06** ([GitHub releases](https://github.com/OpenRCT2/OpenRCT2/releases)).
- Flathub **`io.openrct2.OpenRCT2`** is at 0.5.8 ([Flathub](https://flathub.org/apps/io.openrct2.OpenRCT2)).
- Ubuntu 26.04 **`openrct2` 0.4.31+ds** (multiverse), plus `openrct2-objects`, `openrct2-opensfx`, `openrct2-openmsx` and `openrct2-title-sequences` ([packages.ubuntu.com](https://packages.ubuntu.com/search?keywords=openrct2&searchon=names&suite=all&section=all)).
- Online multiplayer needs version parity, so prefer Flathub for multiplayer.

**Data:**
- RCT2 Triple Thrill Pack (GOG/Steam/CD) or RCT Classic.
- For GOG copies, OpenRCT2 can extract the installer itself when `innoextract` is installed. Use `unshield` for CDs. Steam copies are best installed via Wine/Steam ([OpenRCT2 docs](https://docs.openrct2.io/en/latest/installing/installing-on-linux-bsd.html), [quickstart](https://openrct2.org/quickstart/extract-rct2-files/linux)).
- **OpenSFX and OpenMSX (free replacement sound and music)** are bundleable. Graphics still require the user's RCT2/RCT Classic data; no free graphics set is complete.

**Pixelbook:** Grade A. Software or OpenGL renderer with window scale 2.0 at 1200x800 logical, so 2400x1600 is pixel-perfect.

**Packaging:**
- Preinstall: Flatpak recommended, or apt from multiverse.
- Preinstall `innoextract` and `unshield` (both universe) for the import helper. [UNVERIFIED: exact 26.04 component for these two]

## 11. Caesar III

**Recommendation:** **Augustus** (AGPL-3.0, an enhanced fork with gameplay changes) or **Julius** (AGPL-3.0, vanilla-faithful). Both are complete and playable start to finish, and both use the same data.

**Versions:**
- **Augustus 4.0.0, 2023-12-28** is the last tagged release ([GitHub API](https://api.github.com/repos/Keriew/augustus/releases?per_page=3)). Flathub **`com.github.keriew.augustus`** is still on 4.0.0, rebuilt recently ([Flathub](https://flathub.org/apps/com.github.keriew.augustus)). Development continues via unstable builds, but no tag since 2023.
- **Julius 1.8.0, 2025-07-31** ([releases](https://github.com/bvschaik/julius/releases)). Flathub **`com.github.bvschaik.julius`** ([Flathub](https://flathub.org/apps/com.github.bvschaik.julius)). Upstream AppImage.
- **Apt name collision:** Ubuntu's `julius` package is the *Julius speech-recognition engine*, not this game ([packages.ubuntu.com](https://packages.ubuntu.com/search?keywords=julius&searchon=names&suite=all&section=all)). Do not apt-install it.

**Data:** Caesar 3 from GOG, Steam or CD, **patched to 1.0.1.0** ([Julius README](https://github.com/bvschaik/julius)). Point the engine at the C3 directory.

**Pixelbook:** Grade A. Widescreen at any resolution, plus a display scale option. Use 1200x800 at 200%.

**Packaging:** Preinstall both Flatpaks. The import helper uses innoextract on the GOG installer, or copies from CD, then writes the path into each engine's ini.

## 12. The Sims

**Recommendation:** **Simitone** (community fork) as the native preview, with **Wine/Proton** for the official releases.

**Simitone (native):**
- Alexjyong community fork of riperiperi's FreeSO-based Sims 1 reimplementation (C#/MonoGame) ([fork](https://github.com/alexjyong/Simitone), [site](https://alexjyong.dev/Simitone/)).
- Latest **v0.8.22-forked, 2026-04-11**, `Simitone-Linux-x64-Release.zip` ([API](https://api.github.com/repos/alexjyong/Simitone/releases?per_page=2)). A Nov-2026 PR fixed Linux CI after ubuntu-latest moved to 26.04 ([PR #49](https://github.com/alexjyong/Simitone/pull/49)).
- Needs libSDL2 and libopenal.
- Completeness: playable but not 1:1. Recent releases are still adding basics such as the free-will toggle and weather.
- Licence: [UNVERIFIED; upstream FreeSO is MPL-2.0].

**Wine/Proton:**
- The Sims Legacy Collection (Steam app 3314060, released 2025-01-31) is rated Deck "Playable". Valve Proton works, GE-Proton reportedly fails the DRM check, and UI scaling is small ([GamingOnLinux](https://www.gamingonlinux.com/2025/01/the-sims-and-the-sims-2-officially-return-with-a-legacy-collection-for-each), [ProtonDB](https://www.protondb.com/app/3314060)).
- A Mac-PowerPC disassembly project exists (sims1_mac_decomp), but it is WIP and produces no native build ([repo](https://github.com/simdecomp/sims1_mac_decomp)).

**Data:** Simitone requires **The Sims: Complete Collection** files (CD or existing install). Whether Simitone accepts Legacy Collection files is **[UNVERIFIED]**.

**Pixelbook:** Grade B. The original runs at 800x600 or 1024x768 (×2 fits), and the UI is tiny at native resolution. Simitone renders at any resolution. Touchpad is OK, since it is mouse-driven.

**Packaging:**
- Ship the Simitone zip in `/opt` (self-contained .NET) as a preview.
- Wine/Steam launcher for the Legacy Collection.

## 13. Dungeon Keeper 2

**Recommendation:** **Wine** using the GOG version. ProtonDB reports it "works perfectly" with Proton ≥9; the main gotcha is a mouse problem that is not Proton-specific ([ProtonDB](https://protondb.com/app/2616460)).

**Native candidates:**
- **OpenKeeper** (Java 25 + jMonkeyEngine 3.9, GPL-3.0, 524 stars, active: pushed 2026-12-21). Its goal is to fully implement v1.7 with the 3 bonus packs. It has **no releases** (CI builds only) and is not playable start to finish ([repo](https://github.com/tonihele/OpenKeeper), [API](https://api.github.com/repos/tonihele/OpenKeeper)).
- GLKeeper (C++) status is unknown ([repo](https://github.com/codenamecpp/GLKeeper)).
- No decompilation was found. (KeeperFX is Dungeon Keeper **1** only.)
- Why there is no native option: no released engine exists yet.

**Data:** GOG DK2 or CD. `./play.it` can build a Linux package from the GOG installer that wraps Wine ([GOG forum](https://gog.com/forum/dungeon_keeper_series/linux_install_dungeon_keeper_on_debianubuntumintsteamosetc)).

**Pixelbook:** Grade B. D3D6-era 3D, trivially light via wined3d or a dgVoodoo-style wrapper. Use 1024x768 ×2.

**Packaging:** Wine launcher + GOG innoextract import. Track OpenKeeper for a future native swap.

## 14. Heroes of Might and Magic III

**Recommendation:** **VCMI** (GPL-2.0+). It is mature: campaigns (SoD, AB, RoE), random maps, a map editor, hotseat and online multiplayer, the HotA mod and a large mod ecosystem.

**Versions and packaging:**
- **1.7.5, 15 Aug 2026** ([GitHub releases](https://github.com/vcmi/vcmi/releases)); 1.7.0 was announced 2025-12-24 ([blog](https://vcmi.eu/blog/2025/12/24/vcmi-170-released/)).
- Flathub **`eu.vcmi.VCMI`** 1.7.5 ([Flathub](https://flathub.org/apps/eu.vcmi.VCMI)).
- Ubuntu 26.04 **`vcmi` 1.7.3+dfsg-1 (multiverse)** ([packages.ubuntu.com](https://packages.ubuntu.com/search?keywords=vcmi&searchon=names&suite=all&section=all)).
- Upstream recommends `ppa:vcmi/ppa` over the archive build ([VCMI Linux docs](https://vcmi.eu/players/Installation_Linux/)).

**Data:**
- **Shadow of Death or Complete** editions. The GOG offline installer (exe + bin) can be selected directly in the launcher, or run `vcmibuilder --gog`, `--cd1/--cd2` or `--data`. **The Loki native Linux data won't work** ([docs](https://vcmi.eu/players/Installation_Linux/)).
- VCMI 1.7 adds import from **Heroes 3: HD Edition** (Steam) ([heroes3wog](https://heroes3wog.net/heroes-3-vcmi-v1-7-new-major-update-was-released/)).
- Note that a Loki native HoMM3 exists but is superseded by VCMI.

**Pixelbook:** Grade A. Any resolution with an interface scaling percentage. Use 2400x1600 at 200% scaling (1200x800 logical). The AI turn time is noticeable on the m3 for large maps. Touchscreen and touchpad both work, and the Android-derived touch UI is helpful.

**Packaging:** Preinstall the Flatpak, or apt `vcmi` from multiverse. The import helper calls the launcher's GOG import, or runs `flatpak run --command=vcmibuilder eu.vcmi.VCMI --gog <exe>`.

---

## Packaging plan: `paneless-games` bundle

### Tier 1: Preinstall (native, mature, fully user-data driven)

| Engine | Ship as | Notes |
|---|---|---|
| OpenRA (RA1, plus TD and D2K) | Flatpak `net.openra.OpenRA` | Freeware data is downloaded in-app at first run, so the game is playable with no user files. |
| Vanilla Conquer | Pinned CI zip in `/opt/paneless/engines/vanilla-conquer` | "Classic" RA/TD launcher, hidden until data is imported. |
| OpenRCT2 | Flatpak `io.openrct2.OpenRCT2` (or apt from multiverse) | Plus `innoextract` and `unshield` from apt. |
| Augustus + Julius | Flatpaks | Do **not** apt `julius`. |
| VCMI | Flatpak `eu.vcmi.VCMI` | Launcher has a built-in GOG import. |
| Wargus/Stratagus | Pinned upstream AppImage (3.3.2) | Not in Ubuntu or Flathub. |
| DOSBox | apt `dosbox-x` (universe) or DOSBox Staging Flatpak | For SC2000 (and the WC2 DOS fallback). |

**Bundleable free content:** OpenRCT2 OpenSFX and OpenMSX (in apt), OpenRA engine assets, and Stratagus engine. **No proprietary game data, demos or freeware ISOs** are bundled. RA1 freeware is fetched by OpenRA itself.

### Tier 2: Opt-in "Preview native engines" (install on demand from a curated list, pinned versions)

| Engine | Game | Artifact |
|---|---|---|
| Koprulu Sector 0.1.2 | StarCraft/BW | linux-x86_64 tar.gz. **Check the licence first.** |
| Open Work Work 0.21.1 / OpenRealm 0.0.12 / OpenWar3 0.4.58 | Warcraft III | AppImage / Flatpak bundle / AppImage |
| VERA20K 0.5.2 | RA2/YR | AppImage or .deb launcher |
| OpenSC2K 0.4.0 | SimCity 2000 | tar.gz |
| OpenSc3k 0.1.0 | SC3000U | zip |
| Simitone 0.8.22-forked | The Sims | zip |

Rationale: all are under ~2 months old (Simitone is older but incomplete). Pin SHA256 and version, refresh quarterly, and keep the Wine route for the same game available. Do not ship openage, aoe2-on-browser, starcraft-reasm, OpenKeeper or OpenRA-ra2 yet.

### Tier 3: Wine-only (launcher + prefix template + import helper)

| Game | Notes |
|---|---|
| Age of Empires II | AoK/AoC CD, or AoE2 HD/DE via Steam |
| Warcraft III classic | Also the default for anyone without 1.29.2 data |
| RA2/YR | With CnCNet |
| SimCity 3000 Unlimited | Also the Loki CD path as an expert option |
| SimCity 4 Deluxe | |
| The Sims | Legacy Collection / Complete Collection |
| Dungeon Keeper 2 | |
| StarCraft 1.16.1 | Fallback |

Ship apt `wine` + `winetricks` and one prefix per game under `~/.local/share/paneless/prefixes/<game>`. Use DXVK for D3D8/9/11 where it helps (WC3, AoE2 DE) and wined3d for SC4/DK2. Use a ddraw wrapper (cnc-ddraw, or CnCNet's) for 2D DirectDraw titles to get integer scaling. Steam itself is optional (Flatpak `com.valvesoftware.Steam`) for Proton titles.

### Import helper: `paneless-import-game`

- A Zenity/YAD GUI in Win2000 style.
- Steps:
  1. Pick the game.
  2. Pick the source: folder / GOG offline installer (.exe + .bin) / CD or ISO / Steam library path.
  3. Extract using `innoextract` (GOG), `unshield` (InstallShield CABs: RA2, SC3U, Sims), `7z`, or `wartool` (Wargus), or the engine's own importer (`vcmibuilder`, OpenRCT2 GOG import, `kp_convert`, OpenSC2K importer).
  4. Verify required files by name and size.
  5. Place them in the engine's XDG data dir. Flatpak paths go under `~/.var/app/<id>/data/...`.
  6. Unhide the game's .desktop entry.
- Desktop entries live in a "Games" Start-menu folder. Launchers for un-imported games show "Import game files…" instead of launching.
- Per-game defaults written at import time:
  - integer-friendly resolution: 1200x800 at 2x for free-resolution engines, 640x480 ×3 for DOSBox and StarCraft;
  - frame cap at 60 (30 on battery, via a small `on_ac_power` check in the launcher wrapper).

### Risks

- **Legal.** Never bundle Blizzard, EA, Microsoft, Ubisoft (HoMM3), GOG or freeware data. The RA1 freeware is downloaded by OpenRA at runtime. Reimplementations of active Blizzard/Microsoft IP (Koprulu, OWW, AoE2 recomp) carry takedown risk, which is another reason to keep them opt-in.
- **Abandonment.** Wargus (last release 2022) and Augustus (last tag 2023) are slow-moving but stable. The preview engines may vanish or change licence, so mirror the pinned artifacts in our own build cache. They are GPL/MIT where stated.
- **Build breakage.** Avoid building from source in the image pipeline. Use Flatpaks, upstream AppImages and pinned tarballs. Vanilla Conquer only publishes rolling "latest" CI zips, so snapshot one. Wine ABI drift across 26.04 point releases could break prefixes, so keep the prefix templates versioned.
- **apt vs Flatpak versions.** The Ubuntu 26.04 archive lags upstream (OpenRCT2 0.4.31 vs 0.5.8; VCMI 1.7.3 vs 1.7.5). Online multiplayer for OpenRCT2, VCMI and OpenRA requires version parity, so prefer Flatpak.

### Not verified (to recheck before freezing the image)

- Koprulu Sector's actual LICENSE file.
- Whether GOG's Warcraft II package contains DOS data usable by `wartool`.
- Legitimate availability of WC3 patch 1.29.2 data.
- SC4 on GOG.
- Simitone compatibility with Legacy Collection files.
- OpenSC2K feature completeness.
- Live ProtonDB tiers.
- Whether Ubuntu 26.04 wine is WOW64-by-default.
- cnc-ddraw licence and features.
- The Stratagus PPA for resolute.
