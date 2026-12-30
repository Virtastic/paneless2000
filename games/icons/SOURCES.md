# Pre-import launcher icons: sources

These PNGs are what the Start menu and `~/Games` shortcuts show **before** you import a game.
They are installed as `/usr/share/icons/hicolor/<size>/apps/paneless-game-<id>.png`.

Once you import your own copy, `paneless-game` extracts the exact icon from the game's own
`.exe` (`wrestool` + `icotool`: the 32x32 and 48x48 frames with the most colours, plus a 64x64 made
by doubling the 32x32 pixels) into `~/.local/share/icons/hicolor/`. That icon overrides the one below.

## How these were made (2026-12-22)

- **Source.** Each game's Steam client icon (`common.clienticon`), looked up with
  `https://api.steamcmd.net/v1/info/<appid>`. It was downloaded as the original multi-size `.ico` from
  Steam's CDN, `https://cdn.cloudflare.steamstatic.com/steamcommunity/public/images/apps/<appid>/<hash>.ico`.
  For older games this `.ico` is usually the game's own executable icon. For remastered or re-released
  editions it is the new edition's icon; the Fidelity column below says which.
- **Sizes.** For each size, the frame with exactly that size and the most colours was taken. If there was no
  such frame, a larger frame was scaled down (Lanczos), or a smaller one was enlarged by an integer
  factor (nearest neighbour), so the pixel art stays crisp.
- **Tool.** `magick` (ImageMagick 7). The helper script is `icons/ico2png.sh`; its logic is the same as the
  frame picking in `paneless-game`.
- **Not used.** GOG's product icons (`api.gog.com/products/<id>` → `images.icon`) are round Galaxy avatars, not
  executable icons. Wikipedia/Commons, PCGamingWiki and icon archives had no faithful exe icons for the
  missing titles.

## Per game

| id | Icon source (original file) | Fidelity |
|---|---|---|
| aoe2 | https://cdn.cloudflare.steamstatic.com/steamcommunity/public/images/apps/221380/ab157f4ccec5803629762c1a42be8fd7372fb31a.ico | AoE II HD (2013) icon, the same helmet artwork as the AoK/AoC exe; replaced on import |
| ra2 | https://cdn.cloudflare.steamstatic.com/steamcommunity/public/images/apps/2229850/135217fca2b93dd86abcaebcb101476a3b1c50f9.ico | RA2 + Yuri's Revenge (EA/Steam 2023) icon, original artwork |
| redalert | https://cdn.cloudflare.steamstatic.com/steamcommunity/public/images/apps/1213210/a09b84f776a781c61aeb65961eb40e8a5e457edc.ico | C&C Remastered Collection icon; there is no exe for OpenRA, so this one stays |
| simcity3000 | https://cdn.cloudflare.steamstatic.com/steamcommunity/public/images/apps/2741560/8c9f9715add2be847abae799e8a746d80646cb1c.ico | SC3U (EA 2024 re-release) icon |
| simcity4 | https://cdn.cloudflare.steamstatic.com/steamcommunity/public/images/apps/24780/58d704ac8309f9363ced1bd1b87c7c38b01cb128.ico | SimCity 4 Deluxe icon, the original tower artwork |
| rct2 | https://cdn.cloudflare.steamstatic.com/steamcommunity/public/images/apps/285330/37b9ab17aed61ee21b1c3c7275394f6d183077cb.ico | RCT2 Triple Thrill Pack icon (32x32 only; 48 scaled, 64 pixel-doubled) |
| caesar3 | https://cdn.cloudflare.steamstatic.com/steamcommunity/public/images/apps/517790/e0a3212cfff44264e24cc0b0250b767dc297a2d7.ico | Caesar 3 original exe icon (32x32; 48 scaled, 64 pixel-doubled) |
| thesims | https://cdn.cloudflare.steamstatic.com/steamcommunity/public/images/apps/3314060/4b7ae69359c307967f66c04e1567b5537a853826.ico | The Sims Legacy Collection icon, not the 2000 exe icon; replaced on import |
| dk2 | https://cdn.cloudflare.steamstatic.com/steamcommunity/public/images/apps/2616460/1759e8391e359e9cac4a26125ed0912000c846a9.ico | Dungeon Keeper 2 (EA 2024 re-release) icon; replaced on import |
| homm3 | https://www.gog.com/upload/forum/2021/03/fec148e4a96eea142375dd68cdafad95a0751e4c.png (GOG forum, thread "original non-gog desktop icons", 2021: "extracted from the game .exe") | the gryphon shield of Heroes3.exe: 64x64, 70 colours, as posted; 48 and 32 scaled (Lanczos). Replaces the HD Edition icon (2026-12-24); replaced on import |
| smac | https://cdn.cloudflare.steamstatic.com/steamcommunity/public/images/apps/2204130/7aaeeab85c64f9cf6bd9670566d49b73fa3651b4.ico | SMAC Planetary Pack (2K re-release) icon; replaced on import |
| xcom | https://cdn.cloudflare.steamstatic.com/steamcommunity/public/images/apps/7760/57274ccf10558f92a4c11fe440253eae182b4347.ico | X-COM: UFO Defense (Steam) icon |
| bg2 | https://cdn.cloudflare.steamstatic.com/steamcommunity/public/images/apps/257350/e6d260a8108da8748b03ca55027bdddd67849c58.ico | BG2: Enhanced Edition icon; replaced on import (BGMain.exe) |
| fallout2 | https://cdn.cloudflare.steamstatic.com/steamcommunity/public/images/apps/38410/d5729a08544e28eaed2f48d7bae0f89a84cd1df0.ico | Fallout 2 original icon |
| morrowind | https://cdn.cloudflare.steamstatic.com/steamcommunity/public/images/apps/22320/6db49c87ce494fbc4115a8f1b21cfd177849ef78.ico | Morrowind original exe icon |
| halflife | https://cdn.cloudflare.steamstatic.com/steamcommunity/public/images/apps/70/d991f95d96e1c76d2acb944bb09447628cd96caa.ico | Half-Life original icon (Steam game; stays) |
| deusex | https://cdn.cloudflare.steamstatic.com/steamcommunity/public/images/apps/6910/f6b79a089396957a96e06d6a46da59bbe8d6fe60.ico | Deus Ex GOTY original exe icon |
| quake3 | https://cdn.cloudflare.steamstatic.com/steamcommunity/public/images/apps/2200/33e7c1cd5244bcff29e737e2888895108033eecd.ico | Quake III Arena original icon |
| cs16 | https://cdn.cloudflare.steamstatic.com/steamcommunity/public/images/apps/10/f16b5951eed02e3c3516389031374e95268d9ce7.ico | Counter-Strike original icon (Steam game; stays) |
| doom | https://cdn.cloudflare.steamstatic.com/steamcommunity/public/images/apps/2280/cce0c6d1657c07bc7a65fe3d85b3cbdef98a5c46.ico | DOOM + DOOM II (2024 KEX) icon; replaced on import if DOOM.EXE is present |
| civ3 | https://cdn.cloudflare.steamstatic.com/steamcommunity/public/images/apps/3910/9cc953317dabd7b8e39690472872b37104b5e625.jpg | Steam community icon (32x32 JPEG, no transparency); replaced on import |
| starcraft | Lutris game icon https://lutris.net/games/icon/starcraft.png (128x128) | an exact 4x nearest-neighbour enlargement of a 32x32, 49-colour exe-style frame; 32 recovered by 1/4 sampling, 48 Lanczos, 64 pixel-doubled. Matches the period StarCraft.exe icon (grey Terran ship) but was not checked against an original exe; replaced on import |
| warcraft3 | https://lutris.net/games/icon/warcraft-iii-reign-of-chaos.png | exact 4x of a 32x32 frame: the framed orc grunt of Warcraft III.exe (Reign of Chaos). Frozen Throne.exe has the framed Arthas icon instead; replaced on import |
| diablo | https://lutris.net/games/icon/diablo.png | exact 4x of a 16-colour 32x32 frame (red demon head, the Diablo.exe icon); replaced on import |
| diablo2 | https://lutris.net/games/icon/diablo-ii.png | exact 4x of a 32x32 frame; differs from Diablo's by 2 pixels (the D2 exe reuses the demon head); replaced on import |
| simcity2000 | https://lutris.net/games/icon/simcity-2000.png | 2x of a 64x64 image (grey tower). Not an exe frame (the DOS game has none); 32 box-scaled, 48 Lanczos. Best available, not verified |
| warcraft2 | https://gamesdb-images.launchbox-app.com/r2_6d931629-627f-4649-80c3-21aa4c760551.png (LaunchBox Games Database, Warcraft II: Battle.net Edition, type "Icon", 281x281) | an enlargement of a 32x32 frame in the 16 Windows colours (crossed sword and axe); recovered by sampling the middle of its 32x32 squares: every colour is exactly one of the 16. 48 Lanczos, 64 pixel-doubled. Not checked against an original exe (2026-12-24); replaced on import |
| civ2 | none found (not sold digitally; no icon on Steam, GOG or Lutris; LaunchBox has none; SteamGridDB only a new white "II"; CivFanatics only tells how to take it from civ2.exe; looked again 2026-12-24) | generic icon until import (civ2.exe) |

Lutris sources (the 128 px originals) and their sha256 sums are in `games2/icons/source/` of the project tree.

## generic-game.png

`generic-game.png`, and `<size>/generic-game.png`, is a Windows 2000-style "application window"
program icon drawn for PANELESS with ImageMagick: a navy-to-blue title bar on a 3D grey frame.
It is original artwork and not copied from Windows.
