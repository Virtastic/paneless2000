# update/: one file that brings an installed machine up to date
What it does and why: `DESIGN.md`. What was tested: `REPORT.md`. Merging into the image: `INTEGRATION.md`. Updates over the Internet (plan): `ONLINE.md`.

## After each release
1. Before the build: raise the number in `update/RELEASE` by one (the image carries it, see INTEGRATION.md). Never use a number twice for images that went to a machine.
2. Build and test the image as always.
3. Make the update from all releases that may still be on a machine; the lists of old ones are in `releases/`, their ISOs are not needed any more:

       update/make-update --out Windows2000-Update-4.deb 1 2 3 NEW.iso

   It takes a minute, needs no root, and also writes `releases/4.json.xz`: keep that file with the project.
   Read its output. `!!` lines need attention; `--list` prints every path with its class.
4. Settings that first-logon scripts give a new account, but an old account keeps: add a line to `user-steps.json` (below).
5. Try it: `tests/vm/` (an installed older release in a VM; `REPORT.md` tells the order).
6. Give out the `.deb` and its SHA-256.

For images without a number (made before this was merged): `--release N` for the new one, `--old-release N` once per old ISO.

## When something is special
- A new kind of file that belongs to Setup or to one machine only: `rules.json`, first match wins (`never`, `cache`, `live`, `state`, `config`, `art`, `program`).
- Packages: found by comparing the package lists. The `.deb` is taken from the project's `*/debs` when it is exactly the build in the image, else packed again from the image. "a file was replaced": give the folder of the original with `--debs`.
- Files that `pixelbook-setup` copies on the Pixelbook's first start: `eve-copies.json`. If a release needs all of `pixelbook-setup` again, put its number into `rerun`.
- Account settings: files in `/etc/skel` and xfconf defaults in `/etc/xdg` are found by themselves. Others in `user-steps.json`, with the release that brings them:

      {"release": 4, "kind": "xfconf", "channel": "xfce4-panel", "key": "/plugins/plugin-3/sort-order", "old": [["uint", "4"]], "new": ["uint", "0"]}
      {"release": 4, "kind": "gsettings", "schema": "org.mate.peripherals-mouse", "key": "cursor-size", "old": ["24"], "new": "32"}
      {"release": 4, "kind": "run", "argv": ["some-program"]}

  `old` lists the earlier defaults; a value the owner chose himself is not in it and stays. `"new": null` takes the setting away.

## Size
Release 1 or 2 to 3: 4.8 MB. The packages we build ourselves decide it (marco, xfce4-panel, xfdesktop: 3.4 MB); they do not compress further. Each file that differs from *any* supported release is in it whole,
so big art (a sound scheme, a font) counts fully once. No binary differences: they would save perhaps 2 MB and need the old file to be untouched.
