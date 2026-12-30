<!-- written by guide/tools/make-docs.py: change guide/tools/content.py instead -->

# 6. Add the games

The image comes ready for 28 classic games and Pinball, but without the game files. First you install the engines once. Then each game asks for **your own copy** the first time you open it.

<a id="engines"></a>

## Install the engines

1. Connect to Wi-Fi and plug in the charger. It downloads several gigabytes; our test took about 8 to 10 minutes.
2. Open **Start > Programs > Accessories > Command Prompt**, type the command below and enter your password.
3. Wait for the summary. If something failed, it prints the exact command to try again. Running the whole thing again is safe.
4. Log off and on once. The games are then in **Start > Programs > Games** and in the **Games** folder on the desktop.

```bash
install-games
```

Afterwards our test disk had about 14 GB in use: the system plus every engine, without any game files. To see the list or install only some of the games:

```bash
install-games --list
install-games doom xcom
```

<a id="import"></a>

## Import your own game

1. Have your copy ready: a GOG installer (`setup_….exe`, with its `.bin` parts in the same folder), the game CD in a USB drive, or a folder copied from a PC where the game is installed.
2. Open the game from the Start menu. A window says that Setup cannot find the files.
3. Choose where your copy is, press OK and select the file or folder.
4. Setup copies the files, takes the game's own icon and starts the game.

<img src="img/import.webp" width="600" alt="Age of Empires II Setup window offering GOG installer, installed folder or CD, CD Setup, and opening the game folder">

*The window you get the first time you open a game.*

- Files go to `C:\home\<you>\Games\<Genre>\<Game>`. You can also copy them there yourself.
- It also accepts CD images (`.iso`, `.cue`), archives (`.zip`, `.7z`), Linux GOG installers and a whole Steam library folder.
- If a CD holds only a `SETUP.EXE`, choose “Run Setup from the game CD”. That is for the games that run through Wine.
- Pinball needs a Windows 2000 or XP CD (the `I386` folder). It is in Start > Programs > Accessories > Games.

Useful commands. The game names are the ones from `--list` above.

```bash
paneless-game --list
paneless-game doom --import
```

*Shows which games are ready; imports one again.*

Logs are in `~/.local/share/paneless-games/logs/`.

<a id="game-list"></a>

## What each game needs

<details>
<summary><b>Real-time strategy</b></summary>

| | |
|---|---|
| **Age of Empires II** | Installed copy from CD, GOG or Steam. Needs `empires2.exe`. |
| **StarCraft** | Installed copy from CD or Blizzard's free version. Needs `StarDat.mpq` and `StarCraft.exe`. |
| **Warcraft III** | Classic CD install, patched to 1.26–1.29. Needs `War3.mpq`. Reforged does not work. |
| **Red Alert 2** | CD, Steam or EA. Needs `ra2.mix`. |
| **Warcraft II** | DOS CD, Battle.net Edition or GOG. Needs `REZDAT.WAR` or `INSTALL.MPQ`. |
| **C&C Red Alert** | **Nothing.** It downloads the free game files itself. |

</details>

<details>
<summary><b>City builders, sims and tycoons</b></summary>

| | |
|---|---|
| **SimCity 2000** | GOG Special Edition or DOS CD. Needs `SC2000.EXE`. |
| **SimCity 3000 Unlimited** | CD, Steam or EA. Needs `Apps\SC3U.exe`. |
| **SimCity 4** | Deluxe from CD, Steam or EA. Needs `Apps\SimCity 4.exe`. Heavy for this laptop. |
| **RollerCoaster Tycoon 2** | GOG, Steam or CD. Needs `Data\g1.dat`. |
| **Caesar III** | GOG, Steam or CD, patched to 1.0.1.0. Needs `c3.eng`. |
| **The Sims** | Complete Collection from CD. Needs `Sims.exe`. |
| **Dungeon Keeper 2** | GOG, EA or CD. Needs `DKII-DX.exe` or `DKII.exe`. |

</details>

<details>
<summary><b>Turn-based and 4X strategy</b></summary>

| | |
|---|---|
| **Heroes of Might and Magic III** | Shadow of Death or Complete, from GOG or CD. The game's own launcher imports it. |
| **Alpha Centauri** | GOG or Steam Planetary Pack. Needs `terranx.exe`. |
| **Civilization II** | Multiplayer Gold or Test of Time CD. Needs `civ2.exe`. |
| **Civilization III** | Complete, from GOG or Steam. Needs `Civ3Conquests.exe` or `Civilization3.exe`. |
| **X-COM: UFO Defense** | GOG, Steam or CD. Needs `GEODATA\WORLD.DAT`. |

</details>

<details>
<summary><b>RPGs and dungeon crawlers</b></summary>

| | |
|---|---|
| **Diablo** | GOG or CD. Needs `DIABDAT.MPQ`. A free demo works without it. |
| **Diablo II** | With Lord of Destruction, patched to 1.14d. Needs `d2data.mpq`. |
| **Baldur's Gate II** | Classic version, not Enhanced Edition. Needs `chitin.key`. |
| **Fallout 2** | GOG, Steam or CD. Needs `master.dat` and `critter.dat`. |
| **Morrowind** | GOG, Steam or CD. The game's own wizard imports it. |

</details>

<details>
<summary><b>Shooters and immersive sims</b></summary>

| | |
|---|---|
| **Half-Life** | Buy and install it in Steam. Nothing to import. |
| **Counter-Strike 1.6** | Buy and install it in Steam. Nothing to import. |
| **Deus Ex** | Game of the Year, from GOG or Steam. Needs `System\DeusEx.exe`. |
| **Quake III Arena** | CD, Steam or GOG. Needs `baseq3\pak0.pk3`. OpenArena is a free alternative. |
| **Doom** | GOG or Steam. Needs `DOOM.WAD`. The shareware version works without it. |

</details>

> [!WARNING]
> **What we tested, and what we did not**
>
> All 28 games and Pinball installed without errors in our virtual machine, and the import windows opened. We have **not** imported real game files, played any of the games that run through Wine, or signed in to Steam. Expect some games to need a second try.
>
> If a Wine game shows a black or odd picture, start it from the Command Prompt with this in front, to turn off the full-screen scaler:
>
> ```bash
> PANELESS_GAMESCOPE=0 paneless-game aoe2
> ```

---

[← First boot on the Pixelbook](first-boot.md) · [All pages](README.md) · [Differences and untested parts →](limits.md)
