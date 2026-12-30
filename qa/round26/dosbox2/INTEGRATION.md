# MS-DOS programs, part 2 (after qa/round26/dosbox)

## Files (whole under rootfs/, text files also as patches/, the two binaries have none; start from the tree of 2026-12-29)
1. wine/rootfs/usr/lib/paneless/ntvdm/VDM.COM and dosview.so (binary: copy; they belong together and to dosrun.py, never merge one alone)
2. wine/rootfs/usr/lib/paneless/wine/dosrun.py
3. wine/rootfs/usr/lib/paneless/wine/paneless-wine (shared; wine_env, your time stamp)
4. cmd/rootfs/usr/local/lib/paneless/cmd/cmdlang (shared; external(): no second ^C)
5. cmd/rootfs/usr/local/bin/paneless-console (shared; third field of the mark file: Alt+Enter belongs to the program)
Sources: src/ (replaces qa/round26/dosbox/src). No new packages.
Build: nasm -f bin vdm.asm -o VDM.COM
       gcc -O2 -Wall -Wextra -fPIC -shared -s -o dosview.so dosview.c -lX11 -lXext -lpthread -ldl

## What was wrong
- Empty lines before the first text: DOS's own output came back through int 10h/29h, so each line went into the scroll buffer twice.
- paneless-wine stopped with "DESKTOP_STARTUP_ID: unbound variable" whenever no start ID was set (seen with Open With and from a script):
  the program did not start. The line is in the merged tree now, in wine_env, so Windows programs are likely affected too (not tried).
- Ctrl+C in a program in its own window gave the "NTVDM CPU" box; a batch file did not ask "Terminate batch job (Y/N)?".
- Ending a program by End Task left the console on the wrong page.
- Printing to LPT1 or PRN made a file "LPT1". It goes to the default printer now; without a printer the program gets an error.
- EMS and XMS had rounded sizes; Always suspend did nothing for text programs; Alt+Enter off was not followed; minimized graphics
  programs opened in front; long output through int 21h/2 was slow; dot files and drives A:, B:, Z: were listed.

## Test after merging
1. Command Prompt: debug on a file (d100, r, u100, q), then edlin on a file: "End of input file" is the next line.
2. Explorer: right click a .txt, Open With, Choose Program, Other, a DOS editor: the file opens. Then the same from the submenu.
3. A batch file with a DOS program that waits: Ctrl+C asks "Terminate batch job (Y/N)?".
4. A Windows program and a 16-bit program by double click still come to the front.

## Turning on
Nothing to turn on. Updated machines: the files are replaced by the normal update; programs that are running keep the old ones.
