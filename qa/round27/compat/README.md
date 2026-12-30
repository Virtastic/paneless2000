# Old data under the new name: how it was tested

Design: `update/DESIGN.md`, "The new name (release 24)". Old code for the comparisons: commit `ec854d29` (release 23).

| Test | Where | What |
|---|---|---|
| `tests/test_formats.py` | this computer or a VM | samples made by release 23's code, read by the new code, and back. The two encrypted-backup tests need python3-cryptography |
| `tests/test_carry_cuts.py HOME` | this computer | HOME: copy of a release 23 account. The change of an account's settings is cut before and after each step, 304 cuts |
| `tests/make-synthetic24.py TREE OUT` | this computer | a release 24 out of release 23's files and this tree, for `update/make-update 23 OUT` while there is no finished image. Delete the `update/releases/24.json.xz` that make-update writes from it |
| `tests/pam-order.py FRESH` | VM, release 24, root | every combination of our nine PAM profiles, with and without encrypted files: the same `common-*` files with old and new names |
| `tests/halfway.py USER PASSWORD [s]` | VM, root | the engine is killed again and again, after each kill the account logs on through PAM (login, lightdm) |
| `tests/half-package.py` | VM, root | killed while dpkg is half way with the package that changes its name, there and back |

`halfway.py` and `half-package.py` start after Setup's first part, with `systemctl stop paneless-update` and `systemctl mask paneless-update-resume`.
Real power cuts: turn the VM off (`t.sh NAME kill`) and on again. Type nothing on its serial line while it starts: the boot menu reads it and waits for a password.
