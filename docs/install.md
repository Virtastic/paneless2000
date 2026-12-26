<!-- written by guide/tools/make-docs.py: change guide/tools/content.py instead -->

# 4. Install it

> [!CAUTION]
> **Installing erases the Pixelbook's disk**
>
> Nothing is erased until you click **Install** on the “Erase the Disk” page. Before that you can stop at any time. Until then you are only trying the system from the stick, and changes you make are lost at restart.

<a id="boot-usb"></a>

## Start from the stick

1. Turn the Pixelbook off. Plug in the charger, the USB stick and your **headphones**. Keep the headphones out of your ears: they are there to keep the speakers quiet (see [section 5](first-boot.md)).
2. Turn it on and press `Esc` when the coreboot logo appears.
3. Choose **Boot Menu**, then the USB stick. If it is not listed, go back to the main menu, take the stick out, put it in again, wait about 3 seconds and look again. Try the other port too.
4. A black menu says “Please select the operating system to start”. Press Enter on the first line, or wait 30 seconds.
5. If the screen then stays blank, start again and choose the second line, **[VGA mode]**.
6. The Windows 2000 start-up picture appears, and then the desktop. No password is needed. If anything ever asks, the user name is `xubuntu` and the password is empty.

<img src="img/boot-menu.webp" width="600" alt="Black text menu: Please select the operating system to start, with Microsoft Windows 2000 Professional highlighted">

*The first menu from the USB stick.*

> [!NOTE]
> **Room for trying things out**
>
> Started from the stick, the system keeps everything in memory, about half of it. Large programs such as Steam do not fit: windows then stop answering. Install those only after you have installed the system.

> [!WARNING]
> **Do not install yet**
>
> Do checks 1 to 5 in [section 5](first-boot.md) now, while nothing has been changed. If the sound protection, the keyboard or Wi-Fi does not work here, installing will not fix it.

<a id="setup"></a>

## Go through Setup

These are the pages in order. **Back** returns to the page before, as long as nothing has been erased.

1. On the desktop, double-click **Windows 2000 Setup**.
2. **Welcome to the Windows 2000 Setup Wizard:** click Next. Setup then looks at your devices for a moment.
3. **Regional Settings:** the first **Customize** button changes the language and region, the second one the keyboard.
4. **Networking Settings:** click **Wireless** and choose your Wi-Fi network. Setup then installs updates as well. Without a connection, just click Next; you can update later.
5. **Personalize Your Software:** type your name.
6. **Computer Name and Password:** check the computer name and user name, and type a password twice. You need this password to log on and for every `sudo` command. Do not lose it.
7. **Date and Time Settings:** choose your time zone.
8. **Select a Disk:** pick the disk inside the Pixelbook. Go by the size. The USB stick you started from is not in the list. With more than one disk, none is chosen for you.
9. **Erase the Disk:** this is your last chance to stop. Check the name and size of the disk, then click **Install**. Pressing Enter here goes back, on purpose.
10. Wait. Setup shows a few slides, then a list of final tasks. It took about 14 minutes in our virtual machine, updates included. Keep the charger in.
11. **Completing the Windows 2000 Setup Wizard:** click **Finish**, and pull the stick out as soon as the screen goes dark.

<img src="img/disk.webp" width="600" alt="Select a Disk page of Windows 2000 Setup with a list of disks and an Advanced button">

*Choosing the disk. Your disk will have another name and size.*

<img src="img/review.webp" width="600" alt="Erase the Disk page with the name and size of the disk and a caution that all data will be lost">

*The last page before anything is erased.*

> [!NOTE]
> **When Setup shows modern pages**
>
> The **Advanced** button on the disk page opens Ubuntu's own installer pages, for disk encryption or for keeping another system. Setup also changes to those pages by itself if something is not as it expects, and tells you so first. Nothing has been erased at that point. We did not test encryption or a second system.

<a id="first-start"></a>

## The first start from the disk

- You should see the start-up picture, then **Log On to Windows**. Type your password and press OK.
- The desktop opens with a Getting Started window. A balloon may tell you that updates are available. That is normal.
- The network icon can take about a minute to appear beside the clock.
- If the USB stick's menu comes up again, turn the laptop off, remove the stick and start it.
- If you land on `Shell>` or the firmware menu, choose **Boot Menu** and then the internal disk or the Ubuntu entry.

<img src="img/logon.webp" width="600" alt="Log On to Windows dialog with user name and password">

*The log-on window. “test” was our test account.*

---

[← Optional: try it on a Mac with UTM](utm.md) · [All pages](README.md) · [First boot on the Pixelbook →](first-boot.md)
