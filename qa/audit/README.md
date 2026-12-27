# Tests of the security audit (2026-12-27)

Run them as root in a throw-away machine only: they make and delete accounts and switch encryption on.

- `efs-race.py HELPER`: a program of the user exchanges the key folder for a link while root writes the recovery key. Must say `0 of 30`
  (the helper of release 21 before the audit: 30 of 30).
- `efs-cuts.py`: the encryption is switched on and cut off again and again, then once to the end.
- `packages.sh`: an icon or program that is a link to a file only root may read; a package exchanged after Setup has shown it.
- `accounts.sh`: a deleted account's folder is closed; a new account with the same name gets a folder of its own.
