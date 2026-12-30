#!/usr/bin/env python3
"""Rewrite the live ISO's /boot/grub/grub.cfg or loopback.cfg into the
Windows 2000 NTLDR menu (theme: /boot/grub/themes/ntldr).

    apply-iso.py grub     IN_grub.cfg     OUT_grub.cfg
    apply-iso.py loopback IN_loopback.cfg OUT_loopback.cfg

Run it on the files build.sh has already edited: the kernel command lines
(including layerfs-path=...) are copied verbatim; we only add "$paneless_args"
before "---" and make the persistent tail after "---" switchable so
"Enable Boot Logging"/"Debugging Mode" can drop quiet/splash.

Resulting menu (NTLDR "Please select the operating system to start:"):
    Microsoft Windows 2000 Professional              <- Try or Install
    Microsoft Windows 2000 Professional [VGA mode]   <- safe graphics (nomodeset)
    Boot from next volume                            (EFI only, unchanged)
    UEFI Firmware Settings                           (EFI only, unchanged)
    (blank row)                                      <- F8 submenu "Windows 2000 Advanced Options Menu"
"""
import os, re, sys

MAIN_TITLE = "Microsoft Windows 2000 Professional"
VGA_TITLE = "Microsoft Windows 2000 Professional [VGA mode]"
# Blank by default (1:1 NTLDR); set PANELESS_F8_TITLE="Windows 2000 Advanced Options Menu"
# to get a clearly labelled row instead.
F8_TITLE = os.environ.get("PANELESS_F8_TITLE", " ")

# (mode, title, extra kernel args, verbose?)  -- None = separator row
ADVANCED = [
    ("safe", "Safe Mode",
     "systemd.unit=multi-user.target nomodeset systemd.mask=NetworkManager.service", True),
    ("safenet", "Safe Mode with Networking",
     "systemd.unit=multi-user.target nomodeset", True),
    ("safecmd", "Safe Mode with Command Prompt",
     "systemd.unit=rescue.target nomodeset systemd.setenv=SYSTEMD_SULOGIN_FORCE=1", True),
    None,
    ("bootlog", "Enable Boot Logging",
     "systemd.log_target=kmsg systemd.show_status=true printk.devkmsg=on", True),
    ("vga", "Enable VGA Mode", "nomodeset", False),
    ("lkg", "Last Known Good Configuration", "", False),        # live: = default entry
    ("dsrm", "Directory Services Restore Mode (Windows 2000 domain controllers only)", "", False),
    ("debug", "Debugging Mode", "debug systemd.log_level=debug", True),
    None,
]


def q(s):
    return "'" + s.replace("'", "'\\''") + "'"


def parse_entries(text):
    """Yield (title, body, start, end) for top-level menuentry blocks."""
    for m in re.finditer(r'^menuentry\s+(["\'])(.*?)\1[^{]*\{\n(.*?)^\}\n?', text, re.S | re.M):
        yield m.group(2), m.group(3), m.start(), m.end()


# Behind the logo nothing may be printed: the text screen is visible for a moment when the logo goes (seen on the real Pixelbook, whose
# drivers report errors while they start). All of it is still in the journal. The installer copies these words to the installed system.
SILENT = ("loglevel=1", "systemd.show_status=false", "vt.global_cursor_default=0")


def strip_quiet(tail):
    return " ".join(w for w in tail.split() if w not in ("quiet", "splash") + SILENT)


def silent(tail):
    words = tail.split()
    return " ".join(words + [w for w in SILENT if "splash" in words and w not in words])


def rewrite_body(body):
    """Make the linux line mode-aware; returns new body."""
    out = []
    for line in body.splitlines():
        m = re.match(r'^(\s*linux\s+\S+)(.*?)(\s---\s*)(.*)$', line)
        if m:
            head, pre, _, tail = m.groups()
            tail = tail.strip()
            indent = re.match(r'^\s*', line).group(0)
            out.append('%sif [ -n "$paneless_verbose" ]; then set paneless_tail=%s; else set paneless_tail=%s; fi'
                       % (indent, q(strip_quiet(tail)), q(silent(tail))))
            out.append('%s%s%s $paneless_args --- $paneless_tail' % (head, pre.rstrip(), ""))
        else:
            out.append(line)
    return "\n".join(out) + "\n"


# Win2K's boot menu never offers a shell or an entry editor. GRUB opens one on "c"/"e", and
# its command line also appears whenever a nested menu returns into an empty one. Setting
# `superusers` to a user that has no password makes every such path ask for a login that can
# never succeed ("Access denied", back to the menu); menu entries stay usable because each
# one is --unrestricted. Exported, so the F8 submenu and configfile re-entries keep the lock.
LOCK = ('# no GRUB command line / entry editor (Win2K has none): superuser without a password\n'
        'set superusers="paneless-locked"\nexport superusers\n')


# With the lock, leaving a *nested* menu (Esc in the F8 menu, or in the list shown after an F8
# choice) asks "Enter username:". `normal` shows a menu at GRUB's top nesting level, where Esc is
# ignored. Same fix as grubinst/ on the installed system. paneless_toplevel is not exported on
# purpose: every `configfile` re-entry starts without it.
TOPLEVEL = ('if [ -n "$paneless_back" -a -z "$paneless_toplevel" ]; then\n'
            '    set paneless_toplevel=1\n    normal "$ntldr_self"\nfi\n')


def lock(text):
    """Insert the lock before the first menu entry and mark every entry --unrestricted."""
    text = re.sub(r'^([ \t]*(?:menuentry|submenu)[ \t]+(["\']).*?\2)(?![^\n]*--unrestricted)',
                  r'\1 --unrestricted', text, flags=re.M)
    i = re.search(r'^[ \t]*function[ \t]|^[ \t]*(?:menuentry|submenu)[ \t]', text, re.M).start()
    return text[:i] + LOCK + "\n" + text[i:]


def main():
    kind, src, dst = sys.argv[1:4]
    assert kind in ("grub", "loopback")
    text = open(src).read()
    entries = list(parse_entries(text))
    linux_entries = [e for e in entries if re.search(r'^\s*linux\s', e[1], re.M)]
    assert linux_entries, "no linux menuentries found in %s" % src
    main_e = next(e for e in linux_entries if "nomodeset" not in e[1])
    vga_e = next((e for e in linux_entries if "nomodeset" in e[1] and e is not main_e), None)
    main_body = rewrite_body(main_e[1])

    # Everything after the last linux entry (EFI "next volume"/"firmware") is kept verbatim.
    rest = text[linux_entries[-1][3]:]

    o = []
    o.append("# PANELESS: Windows 2000 NTLDR boot menu (generated by grub/iso/apply-iso.py)\n")
    o.append(TOPLEVEL)
    if kind == "grub":
        o.append('if [ -z "$paneless_back" ]; then set timeout=30; else set timeout=-1; fi\n\n')
        o.append("loadfont unicode\n\n")
    else:
        o.append('if [ -n "$paneless_back" ]; then set timeout=-1; fi\n\n')
    o.append("set ntldr_dir=/boot/grub/themes/ntldr\n")
    o.append("set ntldr_self=/boot/grub/%s.cfg\n" % kind)
    o.append("export ntldr_self\n")
    o.append('if [ -f "$ntldr_dir/ntldr.cfg" ]; then source "$ntldr_dir/ntldr.cfg"; fi\n')
    o.append("set menu_color_normal=light-gray/black\nset menu_color_highlight=black/light-gray\n\n")
    o.append(
        "# F8 menu choice -> back to the OS list with the red mode footer, like NTLDR.\n"
        "# $1 mode  $2 extra kernel args  $3 non-empty = drop quiet/splash\n"
        "function paneless_select {\n"
        '    set paneless_mode="$1"\n    set paneless_args="$2"\n    set paneless_verbose="$3"\n'
        "    set paneless_back=1\n"
        "    export paneless_mode\n    export paneless_args\n    export paneless_verbose\n    export paneless_back\n"
        '    configfile "$ntldr_self"\n'
        "}\n\n")

    o.append("menuentry %s --id paneless-default {\n%s}\n" % (q(MAIN_TITLE), main_body))
    if vga_e:
        o.append("menuentry %s --id paneless-vgaentry {\n%s}\n" % (q(VGA_TITLE), rewrite_body(vga_e[1])))

    o.append(rest.rstrip("\n") + "\n\n")

    # F8 submenu.  GRUB has no hidden entries (menuentry/submenu silently take
    # "--hidden" as a positional arg), so it is the LAST row with a blank title:
    # invisible unless you arrow onto it, and F8 opens it from anywhere.
    o.append("# F8 = Windows 2000 Advanced Options Menu (blank last row; PANELESS_F8_TITLE to label it)\n")
    o.append("submenu %s --hotkey=f8 --id paneless-f8 {\n" % q(F8_TITLE))
    o.append('    if [ -n "$ntldr_ok" ]; then set theme="$ntldr_dir/$ntldr_res/advanced.txt"; fi\n')
    sep = 0
    for item in ADVANCED:
        if item is None:
            sep += 1
            o.append("    menuentry ' ' --id paneless-sep%d { true }\n" % sep)
            continue
        mode, title, args, verbose = item
        o.append("    menuentry %s --id paneless-%s { paneless_select %s %s %s }\n"
                 % (q(title), mode, mode, q(args), "1" if verbose else "''"))
    # Boot Normally: clear any mode and start the default entry right away.
    normal = ("        set paneless_mode=\n        set paneless_args=\n        set paneless_verbose=\n" +
              "\n".join("    " + l if l.strip() else l for l in main_body.splitlines()) + "\n")
    o.append("    menuentry 'Boot Normally' --id paneless-normal {\n%s    }\n" % normal)
    o.append("    menuentry 'Return to OS Choices Menu' --id paneless-return { paneless_select '' '' '' }\n")
    # show the entries just defined at top level (menu0.cfg holds only a comment), see TOPLEVEL
    o.append('    if [ -f "$ntldr_dir/menu0.cfg" ]; then normal "$ntldr_dir/menu0.cfg"; fi\n')
    o.append("}\n")
    open(dst, "w").write(lock("".join(o)))


if __name__ == "__main__":
    main()
