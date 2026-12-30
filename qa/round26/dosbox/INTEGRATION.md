# dosbox: MS-DOS and 16-bit programs (NTVDM)

Files: everything under `rootfs/`; changed files also as `patches/*.patch` (made against the tree after the merge of `cmd`, 12:23).

1. Take `patches/` in any order, then copy the files that are new. `cmdlang`, `wintools`: use the patch, not the whole file, when the tree
   has moved on. The patches also apply to the versions of `cmd`, `policy` and `access`.
2. Package `dosbox-x` in the package step of `chroot-setup.sh`, beside the Wine line (see packages.txt). Without it every MS-DOS program
   gives NTVDM's "An installation file required by NTVDM is missing" box; nothing else changes.
3. Modes: `wine/dosrun.py`, `wine/dosend` 755, `ntvdm/*` 644. After copying: icon caches of Win2K and hicolor.
4. `winapps/engine/rootfs/.../wine/dosrun.py` is an older copy that differs from `wine/`: build.sh does not take it; leave or remove it.
5. `guide/GUIDE.html`, `GUIDE.txt` are generated: run the guide's tool after `content.py` changed.

Rebuild of the binaries: `src/vdm.asm`, `src/mem.asm` (nasm -w-all -f bin), `src/dosview.c`
(gcc -O2 -Wall -Wextra -fPIC -shared -s ... -lX11 -lXext -lpthread -ldl; needs libsdl2-dev, libx11-dev, libxext-dev),
`src/mkdata.py` (icons, key table, words). `dosview.so` is tied to dosbox-x 2026.01.02: when that package is updated, run the tests below.

## How it works
`paneless-wine` asks `dosrun.py kind FILE` (file header). `dosrun.py` makes a folder in XDG_RUNTIME_DIR with links for the drives, starts
dosbox-x without a window; VDM.COM in it runs the program; dosview.so shows text in the console, graphics in a window of its own.
Settings of a program: the .pif beside it (`pif.py`), edited by `dospages.py` in Properties.

## Test after merging
- Command Prompt: `src/tests/*.asm` built with nasm: hello (exit code 7, `> file`, `&&`), `echo a | upper | more`, line, screen, gfx, loop + Ctrl+C.
- Double click on gfx.com, Alt+Enter, Alt+F4 (End Program box), Start > Run with arguments, a .pif with "Close on exit" off.
- Properties of a .com: Program, Font, Memory, Screen, Misc; Memory 9999 gives the message with 40 to 640; Apply writes NAME.pif.
- `mem`, `exe2bin /?`, `forcedos hello.com`; Properties of a Windows .exe still has Compatibility, not these tabs.
- `install-games`: the DOSBox entries start dosbox-x themselves as before (not changed).

## Turning on
Nothing to turn on: it works after installation.

## Updated machines
The update must install `dosbox-x`; until then the box of point 2 shows. No user data is moved. Existing .pif files are read as they are.
