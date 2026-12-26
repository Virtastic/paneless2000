<!-- written by guide/tools/make-docs.py: change guide/tools/content.py instead -->

# 3. Optional: try it on a Mac with UTM

> [!WARNING]
> **Slow on Apple silicon, and not tested on a Mac**
>
> The image is made for Intel processors. A Mac with an M-series chip has to imitate one in software, and that will be **very slow**. We have no Mac to try it on. With the settings below, the image started and worked in QEMU, the program that UTM is built on, with the processor imitated in software: the desktop took about 10 minutes to appear on our PC. Use it to look at the desktop, not to judge speed.

[UTM](https://getutm.app/) is a free download from its website, or a paid download from the Mac App Store. These settings are for UTM 5.0.9, which needs macOS 12 or newer. Press **+** and go through the pages in this order:

| | |
|---|---|
| **Start** | **Emulate** (“Slower, but can run other CPU architectures”) |
| **Operating system** | **Linux** |
| **Machine** | **Intel ICH9 based PC (2009, x86_64)** |
| **Memory** | **4096 MB**. Leave CPU cores at Default. |
| **Display output** | Leave **on**. Leave “hardware OpenGL acceleration” **off**. |
| **Boot image** | **Boot from ISO image**, then Browse and choose the ISO. This becomes the CD drive. |
| **Storage** | **40 GiB** or more. Our test disk was 40 GB. |
| **Shared directory** | Leave empty. |
| **Summary** | Tick **Open VM Settings**, then Save. |

Then check these in the settings window:

| | |
|---|---|
| **QEMU** | **UEFI Boot** must be ticked. It is by default for this machine type. |
| **Display** | Start with the default card. If the screen stays black, change “Emulated Display Card” to **VGA**, which is the type we tested with. Leave Retina Mode off. |
| **Drives** | The ISO should be listed as a CD/DVD (ISO) image. |

Press Run. A black menu appears first; it starts by itself after 30 seconds.

- **After installing in UTM:** UTM's guide warns that the restart may hang on a black screen. If so, stop the machine, clear the ISO from the CD drive and start it again.
- **On an Intel Mac**, choose **Virtualize** instead of Emulate. UTM can then use the processor directly, which is much faster.
- The Pixelbook features switch themselves off in a virtual machine, so you cannot test them here.

---

[← Make the USB stick](usb.md) · [All pages](README.md) · [Install it →](install.md)
