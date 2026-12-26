<!-- written by guide/tools/make-docs.py: change guide/tools/content.py instead -->

# 2. Make the USB stick

> [!CAUTION]
> **This erases the whole stick**
>
> Copy anything you want to keep off it first. Then unplug every other USB disk, so that you cannot pick the wrong one.

You need two files, kept in the same folder:

- `windows-2000-pixelbook-amd64.iso` (about 2.8 GB)
- `windows-2000-pixelbook-amd64.iso.sha256` (its checksum)

<a id="verify"></a>

## First, check the download

This proves that the file is complete and undamaged. Do it on the computer that will write the stick.

**Linux.** Go to the folder that holds the files, then run the check:

```bash
cd ~/Downloads/xubuntu-iso
sha256sum -c windows-2000-pixelbook-amd64.iso.sha256
```

**macOS** (Terminal, in the folder that holds the files):

```bash
shasum -a 256 -c windows-2000-pixelbook-amd64.iso.sha256
```

Both must answer with the file name followed by `OK`. If it says `FAILED`, copy the file again and do not use it.

**Windows** (PowerShell, in the folder that holds the files):

```bash
Get-FileHash .\windows-2000-pixelbook-amd64.iso
Get-Content .\windows-2000-pixelbook-amd64.iso.sha256
```

The two long codes must match. Capital or small letters make no difference.

<a id="write-etcher"></a>

## Write it from macOS or Windows

[balenaEtcher](https://etcher.io/) is the simplest choice. It runs on Windows 10 or newer, macOS 13 or newer and Linux, and checks the stick after writing.

1. Plug in the stick and open Etcher.
2. Choose the ISO file.
3. Choose the stick. **Check its name and size.**
4. Start, and wait until the check has finished too. Then eject the stick.

<details>
<summary><b>Windows: using Rufus instead</b></summary>

[Rufus](https://rufus.ie/en/) works as well. Select the stick, select the ISO and press Start. When it says that the image is an “ISOHybrid”, [Ubuntu's instructions](https://ubuntu.com/desktop/docs/en/latest/how-to/create-a-bootable-usb-stick/) say to confirm “Write in ISO Image mode”. If that stick does not start, write it again in **DD Image mode**, which makes an exact copy.

</details>

<a id="write-linux"></a>

## Write it from Linux

Etcher works here too. To use the command line, first find out which device is the stick.

1. With the stick **unplugged**, run the first command below.
2. Plug the stick in, wait a few seconds and run it again. The line that is new is your stick.
3. Check three things: the new line says `usb`, the size matches your stick, and it is **not** your computer's own disk.
4. Write down its name, for example `sda`. In the commands after that, replace `sdX` with that name. Use the whole disk (`sda`), not a partition (`sda1`).

```bash
lsblk -d -o NAME,SIZE,TRAN,MODEL
```

*Lists disks only. It changes nothing.*

Example:

```text
NAME      SIZE TRAN MODEL
sda      14.4G usb  Flash Drive
nvme0n1 476.9G nvme Internal SSD
```

*Here `sda` is the stick. `nvme0n1` is the computer's own disk, so never use that one. Yours will look different.*

> [!CAUTION]
> **The next command overwrites whatever you name**
>
> If you type the wrong name, `dd` destroys that disk without asking. Read the line twice before you press Enter.

```bash
cd ~/Downloads/xubuntu-iso
sudo umount /dev/sdX*
sudo dd if=windows-2000-pixelbook-amd64.iso of=/dev/sdX bs=4M conv=fsync status=progress
```

*“not mounted” from umount is fine.*

Optional: read the stick back and compare it with the file. It prints `SAME` if every byte matches.

```bash
sudo cmp -n $(stat -c %s windows-2000-pixelbook-amd64.iso) windows-2000-pixelbook-amd64.iso /dev/sdX && echo SAME
```

Prefer a window to a command? Ubuntu recommends the Disks app: Drive Options, then Restore Disk Image. [Ubuntu's page](https://ubuntu.com/desktop/docs/en/latest/how-to/create-a-bootable-usb-stick/) has the steps, and the `dd` steps for macOS.

> [!NOTE]
> **Not tested by us**
>
> In our tests the ISO was attached to a virtual machine as a CD. We have not started a computer from a written stick yet.

---

[← Before you start](before.md) · [All pages](README.md) · [Optional: try it on a Mac with UTM →](utm.md)
