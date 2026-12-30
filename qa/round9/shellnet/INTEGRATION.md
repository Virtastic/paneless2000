# shellnet: how to merge

Tested on trial15 (live) and on an installed final12 with these files copied over it. The changed files are copies of the project's
files of this round; every patch applies alone and after the patches of cmdline, controlpanel and programs (tried in that order).

## 1. Patches first (`patch -p1` from the project folder)
| Patch | Module | What |
|---|---|---|
| 01-explorer | explorer | Sharing..., Security, drive Rename, Customize This Folder, network addresses, Shift+F10, drives dragged out |
| 02-map-drive | sweep | Map Network Drive: other user, reconnect, browse |
| 03-lan-properties | tray | File and Printer Sharing tick, Sharing page of a connection (ICS) |
| 04-applets | cpl2, branding | new names in `paneless-cpl2`; `paneless-drive-properties` only starts the new drive Properties |
| 05-workgroup | apps | Network Identification: workgroup |
| 06-shared-folders | toolsreal | Shared Folders with real shares, sessions, open files |
| 07-passwords | toolsreal, security, cpl2 | the share password follows the logon password |
| 08-wireless | network | Enter Credentials (802.1X), key box keeps the keyboard |
| 09-search | shell2 | Search for Computers; the window no longer freezes; icons |
| 10-desktop-menu | deskmenu | Sharing... for folders on the desktop, Find Computer |

`deskmenu/rootfs/usr/local/lib/paneless/deskmenu/libpaneless-deskmenu.so` is binary: copy it from `rootfs/` here (built in the build root).

## 2. New files
The 100 files of `rootfs/` that no module has yet: make a module `shellnet/` of them (without the files that the patches cover) and copy it
in `chroot-setup.sh` after `sweep` (it needs cpl2, explorer, shellfolders for `wizard97.py`, toolsreal):

    apt-get "${APT[@]}" install -y -qq --no-install-recommends samba smbclient >/dev/null || echo "  !! samba missing (no folder sharing)"
    systemctl disable smbd.service nmbd.service samba-ad-dc.service 2>/dev/null || true
    cp -a "$S/shellnet/rootfs/." /
    chmod 755 /usr/local/libexec/paneless-share-helper
    chown root:root /usr/local/libexec/paneless-share-helper /usr/share/polkit-1/actions/org.paneless.sharing.policy /etc/samba/smb.conf
    gtk-update-icon-cache -f -q /usr/share/icons/Win2K || true

- `smb.conf` must be written **after** the package, so that the package's own file is replaced and nothing asks during the build.
- `build.sh`: a line for `shellnet` like the one for `sweep`.
- `nmbd` stays off for good (NetBIOS is off in our `smb.conf`). `services.tsv` has both service names already.
- Machines that are already installed get samba through the update: there too, disable smbd and nmbd right after the package and before
  our `smb.conf`, or the package's defaults (home folders, port 139) run for a moment.

## 3. Package (needs the owner's yes)
`samba` and `smbclient` with samba-common, samba-common-bin and some libraries, all from Ubuntu: about 12.5 MB installed, 11 MB download.
Adds two services (smbd, nmbd: started by the package, switched off above), ports 139 and 445 (445 only while something is shared), no users.
What our settings do: no guests, no SMB 1, no NetBIOS, no home folder shares, no shares by users themselves, only accounts of this computer with
a password; every change asks for an administrator's password (`auth_admin`, no exceptions). No new sudoers entry, no group.

## 4. Behaviour of the whole system
`etc/systemd/logind.conf.d/50-paneless-logoff.conf` sets `KillUserProcesses=yes`: Log Off ends every program of the user, as in Windows.
`nohup` and `screen` in a console end too. Without it network drives and programs stayed after Log Off.

## 5. Check after the build
    ss -ltn | grep -E ':(139|445) '          # nothing
    systemctl is-enabled smbd nmbd           # disabled, disabled
    testparm -s                              # only [global]
Then share a folder with the pointer, and open `\\computer\share` from a second machine.

`tools/build_assets.py DLLDIR` makes the dialogs, icons and pictures again from the unpacked CD files (needs Pillow).
