"""The paging file as every window counts it (Virtual Memory, Performance Options, System Information, Performance, dxdiag).

A paging file is room on a drive: /swap.img, or a swap partition. The compressed part of the memory (zram) is no file and is on no
drive; it counts only where Windows adds everything up (Task Manager's limit, Total Virtual Memory)."""
import os


def files():
    """[(path, KB, KB in use)] of the paging files in use"""
    try:
        with open('/proc/swaps') as f:
            rows = [l.split() for l in f.read().splitlines()[1:] if l.strip()]
    except OSError:
        return []
    return [(r[0], int(r[2]) + 4, int(r[3])) for r in rows if not os.path.basename(r[0]).startswith('zram') and r[0] != '/hiberfil.sys']      # + its first page


def total():
    """KB of all paging files"""
    return sum(kb for _p, kb, _u in files())


def used():
    return sum(u for _p, _kb, u in files())
