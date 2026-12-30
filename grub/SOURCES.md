# grub/ sources and licences

## Font: `theme/ntldr/fonts/vga-*.pf2`

- **Source:** `/usr/share/kbd/consolefonts/default8x16.psfu.gz` from the **kbd** package
  (kbd 2.10.0 on the build host; https://kbd-project.org/, GPL-2.0-or-later).
  Its glyphs are the IBM PC VGA 8x16 ROM character set, the same bitmaps NTLDR
  drew in 80x25 text mode. It has a Unicode table, so ↑ (U+2191) and ↓ (U+2193)
  map to CP437 0x18/0x19, as on the real screen.
- **Conversion:** `tools/ntldr_gen.py` writes GRUB PF2 itself, so `grub-mkfont` isn't
  needed (the host doesn't have it). It rebuilds the 9th pixel column the way VGA
  hardware does: blank, except CP437 0xC0-0xDF, where column 8 is copied. That gives
  9x16 cells, then integer scaling: 8x16 (640x480), 9x16, 9x32, 18x32, 18x48,
  **27x64 (2400x1600 Pixelbook = 720x400 VGA scaled 3x4)**, 36x80.
- **Licence of the output:** these are bitmap conversions of the kbd font. Ship them
  under kbd's GPL-2.0-or-later, the same terms as the console font already in
  every Ubuntu image. Bitmap typefaces as such aren't copyrightable in the US. Put
  this file in `/usr/share/doc/paneless/` next to the theme.
- No font was downloaded. The Ultimate Oldschool PC Font Pack (CC BY-SA) was
  considered but isn't needed, since the kbd font is the same VGA ROM design and is
  already on the host.

## Theme, scripts, menu text

- `theme/ntldr/**`, `iso/*`, `rootfs/**`, `tools/*`: written for PANELESS (project licence).
- `select_c.jpg`: an 8x8 solid #AAAAAA JPEG (the inverse-video bar). It is JPEG, not
  PNG, because Ubuntu's signed `grubx64.efi` has the JPEG reader built in but not
  PNG. That matters under Secure Boot, where `insmod png` is refused.
- Screen wording and layout come from Microsoft's Windows 2000 Resource Kit text on
  learn.microsoft.com (archived TechNet):
  - "Selecting the Operating System" (cc976732): boot loader screen, countdown line,
    F8 line, `timeout=30`.
  - "Safe Mode" (cc976736): "Windows 2000 Advanced Options Menu", "Please select an
    option:", the item list, "Use ↑ and ↓ to move the highlight to your choice.",
    "Press Enter to choose.", and that after a choice the boot menu returns "with the
    words 'Safe Mode' displayed in red at the bottom".
  - "Return to OS Choices Menu" isn't in that TechNet list (it is in the XP-era menu
    and OEM manuals). It was added at the user's request.
  - The exact rows are a reconstruction. No licensable screenshot was found, and none
    was downloaded. See `screenshots/reference-*.png` for the intended 720x400 layout.

## Test inputs (not shipped)

`tools/qemu-test.py` and `tools/test-installed.sh` read the built ISO: `grubx64.efi`,
`/boot/grub` modules and fonts, `/casper/vmlinuz`, plus `grub-mkconfig_lib` and
`00_header` from `casper/minimal.squashfs`. They copy them into a temporary directory
that is deleted afterwards.
