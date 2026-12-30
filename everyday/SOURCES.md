# Sources of the original Windows 2000 assets (everyday/)

Personal build: these are authentic Microsoft files, authorized by the owner for this
image only. Do not redistribute.

## Origin
archive.org item `windows-2000-professional_202210`, file "Windows 2000 Professional.ISO"
(Windows 2000 Professional, SP4 slipstream). Single files were fetched from inside the
ISO by archive.org's ISO browsing:
`https://archive.org/download/windows-2000-professional_202210/Windows%202000%20Professional.ISO/I386/<FILE>`
Reproduce: `tools/fetch_win2k_assets.sh <workdir>` then
`<python with Pillow> -I tools/build_assets.py <workdir> rootfs` (cabextract required).

## SHA-256 of the downloaded (compressed) files
```
9c86ada0e139a0516881546ebbd2b8d73d2a075bdf9d678a933624d6b7f64f50  BLULAC16.BM_
0a0b3aad5e82f0e732d87a73350b0f5ecf4189aa73a39de0f6ef62d80a8856be  BUBBLES.BM_
7cbafa89ff372b7c9ba2322ed69a0dfacea02a9b04c3629ca64c7b3c30481aae  COFFEEBN.BM_
5a3cbf62c105dbc7345e46615b199f099deed61320e90eea80d6ed42ecf2af5b  FEATHER.BM_
a753dfb897538a6e7dc811799a83468b2a7792244e52fe38c426db5c086be7f2  GONEFISH.BM_
1d89a7585a4e45c59d56b2c5b61438ed2cfcaa26d3b1a09212610a94cddefa1d  GRNSTONE.BM_
ebdeb0d2710e3eb53e20c82e5cfcc71a2b4e3e2420a55593105c7b1167b8109d  PRAIRIE.BM_
fd9a7939b6a1b41d98b4f9822e01034505a783f13d75c7d80fdaac4ee271c4f1  RHODY.BM_
1abe8a871eec6221a227fdc60723f2213611ffdc2f0ab4b68a32228e0b9e4073  RVRSUMID.BM_
c257592fc75897831805b012d906c2b0f32c0c9f2ba18d75f1ee19adb7f2d121  SANTAFE.BM_
c3762f5630d62da00d72da4af3fc69f7b29b072e8aa79c4f2b9a034553fef382  ZAPOTEC.BM_
672e510552547045b8926d782785368c306c4e4c30387b7420c88e3a60108a23  WELCOME.EX_
309b106a99c665c6ac94da612a87d961c9ad9495482d8bf715a45dacf6abc739  WEBVW.DL_
19b99520fbf12210213e448d61aec4835c913368c5e93227a3dd6485a73d5146  SNDVOL32.EX_
a9a74dea579c7e7477ab6ed0b660259b3dcc0528084511cb67e33e1ac3a26aa4  BATMETER.DL_
04920d9f0a8a6f008179ef7e340a6fb47150e8da222eba029afd6d8e072a0222  HHCTRL.OC_
7109d79b55ddc0f87661bc614c04af72e1b2973d6e6701172fb52a1a28d0e858  POWERCFG.CP_
```

## What comes from where
| Output (rootfs/) | Original |
|---|---|
| usr/share/paneless/welcome/banner.png, wm-*.png, tip0-4.png | welcome.exe BITMAP 1, 3-6, 20/22-25 (+ masks 30/32-35 as alpha) |
| Getting Started texts | welcome.exe string table (ids 1300-1305 etc.) |
| usr/share/paneless/help/tb/*.png | hhctrl.ocx BITMAP 512/513 (20 px toolbar strip) |
| usr/share/paneless/help/tree/*.png | hhctrl.ocx BITMAP 108 (16 px book/page images) |
| usr/share/paneless/help/topics/images/w2klogo.png | crop of the welcome.exe banner |
| usr/share/paneless/tray/bat-*, plug*, bolt* | batmeter.dll BITMAP 300 (32 px) / 301 (16 px) |
| usr/share/paneless/tray/sndvol32*, speaker* | sndvol32.exe icons 300-304 |
| Volume popup / Volume Control / Power Meter geometry | dialog templates: sndvol32.exe 106, 101/102; powercfg.cpl "Power Meter"; batmeter.dll 100, 126 (dumped with tools/peres.py) |
| usr/share/backgrounds/win2k/*.bmp | the 11 tiled wallpapers in I386 (*.BM_), original bytes, long names from LAYOUT.INF |
| usr/share/backgrounds/win2k/*.jpg | the 12 JPEG wallpapers embedded in webvw.dll (resource type "Wallpaper") |
| usr/share/paneless/samples/Sample.jpg | 13th JPEG in webvw.dll (athlete; installed as My Pictures\Sample.jpg by Win2K) |

## Wallpaper list check
- LAYOUT.INF lists exactly these tiles: Blue Lace 16, Coffee Bean, FeatherTexture, Gone
  Fishing, Greenstone, Prairie Wind, Rhododendron, River Sumida, Santa Fe Stucco, Soap
  Bubbles, Zapotec (plus the "Windows 2000" logo bitmaps winnt/winnt256, not shipped).
- webvw.dll contains, in order: Solar Eclipse, Ocean Wave, Snow Trees, Boiling Point,
  Chateau, Fall Memories, Fly Away, Gold Petals, Paradise, Purple Sponge, Water Color,
  Windows 2000, and Sample.jpg. All 13 were decoded and checked with Pillow.
- "Snakeskin" (sometimes listed online) is not a Windows 2000 wallpaper and is not included.
- Win2K default: no wallpaper (HIVEDEF.INF), solid #3A6EA5 desktop. PANELESS keeps that default.

## Text
- Windows Update welcome sentence ("Windows Update is the online extension of Windows...")
  from the archived site: https://web.archive.org/web/20000815092441/http://windowsupdate.microsoft.com/
- Windows Update v4 layout/colours measured from https://en.wikipedia.org/wiki/File:Win_Update_ME.png
- Help topics are new text written for this system in the Win2K Help style.
- Alt+Tab metrics: ReactOS win32ss/user/user32/controls/appswitch.c (reimplementation of
  the Win2K/XP CoolSwitch); marco widget tree from mate-desktop/marco src/ui/tabpopup.c.
