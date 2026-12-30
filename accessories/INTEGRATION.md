# accessories/ — integration notes

The Win2K Accessories and Games are pixel-measured **GTK3 Python replicas**:
- Calculator (Standard + Scientific)
- Minesweeper
- Solitaire
- FreeCell
- Paint
- Sound Recorder
- Windows Media Player 6.4
- Character Map

They are drawn in logical pixels, so at GDK_SCALE=2 they double crisply. WordPad, Imaging and HyperTerminal are mapped to archive packages.

Every screen was compared side by side with a real Windows capture: `screenshots/compare-*.png` (ours on the left, real on the right). The references and their URLs are in `refs/SOURCES.md`.

## Files (`rootfs/` → `/`)
| Path | What |
|---|---|
| `usr/lib/paneless-accessories/w2k/*.py` | The apps, plus `common.py` (Win2K drawing helpers, menus, dialogs, ini files in `~/.config/paneless/<app>/`), `calcengine.py` (48-digit Decimal engine) and `cards.py` (card renderer) |
| `usr/local/bin/paneless-{calc,winmine,sol,freecell,mspaint,sndrec32,mplayer2,charmap}` | Launchers. `PANELESS_ACC_LIB` overrides the library dir |
| `usr/local/bin/paneless-import-cards` | Imports the real card art from the **user's own** `cards.dll` (pure-Python PE `RT_BITMAP` extractor → `~/.local/share/paneless/cards/N.png`; `--system` writes to `/usr/share/paneless/cards`). Nothing is downloaded or shipped |
| `usr/share/paneless-accessories/mspaint-tools.png` | The 16 authentic Paint tool glyphs (16x16, 16-colour), extracted from a real Win2K screenshot with `tools/paintglyphs.py` |
| `usr/share/applications/paneless-*.desktop` | Start menu entries (below) |

## Packages (verified against the resolute indexes: main/universe/multiverse Packages)
| Package | Component / version | Toolkit | Why |
|---|---|---|---|
| python3-gi, python3-gi-cairo, python3-cairo | main 3.56.2 | — | Runtime for the replicas |
| gir1.2-gtk-3.0 | main 3.24.52 | GTK3 | — |
| gir1.2-gdkpixbuf-2.0, gir1.2-pango-1.0 | main | — | — |
| gir1.2-gstreamer-1.0, gir1.2-gst-plugins-base-1.0 | main 1.28.2 | — | Sound Recorder and WMP |
| gstreamer1.0-plugins-base, gstreamer1.0-plugins-good | main 1.28.2 | — | — |
| gstreamer1.0-gtk3 | main 1.28.2 | GTK3 | `gtksink`, used for WMP video |
| gstreamer1.0-pipewire | main 1.6.2 | — | `autoaudiosrc`/`autoaudiosink` on PipeWire |
| gstreamer1.0-libav | universe | — | WMA/WMV/MP3/AAC playback in WMP |
| gnome-session-canberra | main 0.30 | GTK3 | `canberra-gtk-play`, for Minesweeper sounds |
| abiword | universe 3.0.8 | GTK3 | **WordPad** |
| ristretto | universe 0.13.4 | GTK3 | **Imaging** |
| gtkterm | universe 1.3.1 | GTK3 | **HyperTerminal** (serial terminal) |
| gucharmap | universe 16.0.2 | GTK3 | Optional fallback only; the replica replaces it |

Checked and rejected:
- **GTK4/libadwaita:** gnome-mines, gnome-characters, gnome-sound-recorder, celluloid, pavucontrol.
- **Qt6/KF6:** kpat, kmines, kcalc, kcharselect, kolourpaint.
- **Not in resolute:** pinta, space-cadet-pinball, kdegames-card-data-kf6, pysol-cardsets.

### chroot-setup.sh
```sh
apt-get install -y --no-install-recommends python3-gi python3-gi-cairo python3-cairo gir1.2-gtk-3.0 \
  gir1.2-gdkpixbuf-2.0 gir1.2-pango-1.0 gir1.2-gstreamer-1.0 gir1.2-gst-plugins-base-1.0 \
  gstreamer1.0-plugins-base gstreamer1.0-plugins-good gstreamer1.0-gtk3 gstreamer1.0-pipewire \
  gstreamer1.0-libav gnome-session-canberra abiword ristretto gtkterm
cp -a accessories/rootfs/. /
chmod 755 /usr/local/bin/paneless-calc /usr/local/bin/paneless-winmine /usr/local/bin/paneless-sol \
  /usr/local/bin/paneless-freecell /usr/local/bin/paneless-mspaint /usr/local/bin/paneless-sndrec32 \
  /usr/local/bin/paneless-mplayer2 /usr/local/bin/paneless-charmap /usr/local/bin/paneless-import-cards
python3 -m compileall -q /usr/lib/paneless-accessories
# Hide the stock launchers. The Start menu shows ours; the packages stay usable as MIME handlers
mkdir -p /usr/local/share/applications
for d in abiword org.xfce.ristretto gtkterm gucharmap; do
  [ -f /usr/share/applications/$d.desktop ] && { sed '/^NoDisplay=/d' /usr/share/applications/$d.desktop; echo NoDisplay=true; } \
    > /usr/local/share/applications/$d.desktop
done
update-desktop-database -q /usr/share/applications || true
```
In the `for` loop, `NoDisplay` is appended at the end of the file. If a stock file has extra `[Desktop Action]` groups, put `NoDisplay` into `[Desktop Entry]` with sed instead.

### Default applications (`/etc/xdg/mimeapps.list`, or whoever owns that file)
```
[Default Applications]
image/bmp=paneless-mspaint.desktop
audio/x-wav=paneless-mplayer2.desktop
audio/mpeg=paneless-mplayer2.desktop
video/x-msvideo=paneless-mplayer2.desktop
video/mp4=paneless-mplayer2.desktop
application/rtf=paneless-wordpad.desktop
image/png=paneless-imaging.desktop
image/jpeg=paneless-imaging.desktop
image/tiff=paneless-imaging.desktop
```

### gsettings / per-user
None needed. Settings live in `~/.config/paneless/<app>/<app>.ini`:
- Calculator starts in Standard view, like Win2K.
- Minesweeper starts on Beginner (8x8).

Optional line for `paneless-session-setup`: if the user has a cards.dll in `~/`, run `paneless-import-cards ~/cards.dll`.

## Desktop-file IDs for the Start menu
The `X-PANELESS-StartMenu` key in each file names its folder.
| ID | Name | Folder (Programs/…) | Icon |
|---|---|---|---|
| paneless-calc.desktop | Calculator | Accessories | accessories-calculator |
| paneless-mspaint.desktop | Paint | Accessories | image-viewer |
| paneless-wordpad.desktop | WordPad (abiword) | Accessories | x-office-document |
| paneless-imaging.desktop | Imaging (ristretto) | Accessories | org.xfce.ristretto |
| paneless-charmap.desktop | Character Map | Accessories/System Tools | accessories-character-map |
| paneless-sndrec32.desktop | Sound Recorder | Accessories/Entertainment | audio-input-microphone |
| paneless-mplayer2.desktop | Windows Media Player | Accessories/Entertainment | multimedia-video-player |
| paneless-hypertrm.desktop | HyperTerminal (gtkterm) | Accessories/Communications | utilities-terminal |
| paneless-winmine.desktop | Minesweeper | Accessories/Games | gnome-mines |
| paneless-sol.desktop | Solitaire | Accessories/Games | sgt-solo |
| paneless-freecell.desktop | FreeCell | Accessories/Games | aisleriot |

Other Accessories entries:
- **Notepad and Command Prompt** belong to apps/ and cmd/.
- **Address Book, Synchronize, Phone Dialer:** skipped. Nothing in the archive maps to them sensibly, and Evolution is too heavy and not Win2K-like.
- **Pinball** (Accessories/Games): `space-cadet-pinball` is not in resolute. Add it to the games package instead:
  - build it from https://github.com/k4zmu2a/SpaceCadetPinball (SDL2);
  - the user imports their own `PINBALL.DAT` and the other data files into `~/.local/share/SpaceCadetPinball/`. Don't ship the data.
  - Suggested ID: `paneless-pinball.desktop` with `TryExec=SpaceCadetPinball`.

## Notes for other parts
- **icons/:** the Win2K dump has no `sndrec32.exe` icon, no WordPad application icon (only the document icon, 154) and no `kodakimg.exe` icon.
  - We therefore use `audio-input-microphone`, `x-office-document` and `org.xfce.ristretto` (which shows the Paint icon).
  - If you can extract those three icons, map them to new names and we'll switch.
- **fonts/:** our test setup needed the Tahoma strike snapping (Pango asks for 10.667px, but the 11ppem bitmap is drawn, so "CE" collided).
  - Your `54-paneless-win2k-rendering.conf` covers this, so we ship no fontconfig file of our own.
  - All screenshots here were taken with an equivalent rounding rule.
- **branding/:**
  - Our Help > About boxes call `winver --app <App> --icon <icon>`; the built-in fallback is used if winver is missing.
  - On a 32 GB machine, the memory figure overlaps its label in winver ("…Windows32,650,200 KB"); see `screenshots/compare-about.png`. Right-align the value or widen the label column.
- **PANELESS theme:** the menubar is 20px, but Win2K's is 19px. We fix it per app with `menubar > menuitem { min-height: 19px; }` (see `common.APP_CSS`). Consider fixing it in the theme.

## Known gaps (honest list)
- **Cards:** without an imported cards.dll, the faces are procedural. Pips and indices are close, but the court cards are stylized, not the original art, and the default back is a crosshatch rather than the robot/fish art. Run `paneless-import-cards` to get the 1:1 art.
- **Calculator Scientific view:** no real Win2K capture could be found, so it is built from the Standard-view measurements and is unverified.
- **Character Map:** the only reference has a later Windows title bar. The client layout matches, but there is no Win2K-titled capture.
- **WMP:** when idle, the video area is plain black; the real one shows the "Windows Media" logo, an asset we don't have. The Radio/Music/Media Guide glyphs are theme icons, not the originals. Favorites and Go have no functions.
- **Paint:** the default new image is 400x300 (`PANELESS_PAINT_W/H`); the real default depends on the screen.
- **Sound Recorder:** recording and playback go through GStreamer `autoaudiosrc`/`playbin`. They were tested only offline (load, effects, save); no live microphone test, to stay off the host's speakers. Format: 22.05 kHz, 16-bit mono.
- **Solitaire, FreeCell, Minesweeper references:** these come from winhistory.de's games section (German UI), labelled "winme" in the file names.
- **WordPad** is stock AbiWord (GTK3, themed by PANELESS). Its toolbar and ruler differ from WordPad's (see `refs/gbg-texteditor.png`); there is no replica.
