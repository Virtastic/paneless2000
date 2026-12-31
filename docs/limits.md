<!-- written by guide/tools/make-docs.py: change guide/tools/content.py instead -->

# 7. Differences and untested parts

<a id="differences"></a>

## How it differs from the real Windows 2000

- **It is Linux underneath.** Drive letters, `C:\WINNT` and similar paths are only for show. Administrator work asks for your password.
- **Task Manager, Services and Event Viewer** show the Windows 2000 name of whatever does the job here. For example, `spoolsv.exe` is the Linux printing service. The entries are real, and so are Stop and End Process.
- **Administrators are asked for their password** before programs are installed, users changed or disks formatted. Windows 2000 never asked.
- **Some programs are look-alikes or restyled.** Internet Explorer is Firefox and Outlook Express is Thunderbird. Explorer, WordPad and many tools were rebuilt to match the originals.
- **Setup's advanced pages look modern.** The normal pages match Windows 2000; disk encryption and own partitions use Ubuntu's installer.
- **Wi-Fi:** the windows for wireless networks follow those of Windows 2000 Service Pack 4. The list of networks to choose from and the Bluetooth windows are our own design, made from Windows 2000 parts: the original had none.
- **Some items are only for show.** Directory Services Restore Mode in the F8 menu starts normally. `chkdsk` only reads.
- **Linux programs you install later** appear in the Start menu too.

<a id="faults"></a>

## Known faults in build dc219a3c

- **Office:** the New window lists LibreOffice's templates and designs: Office 2000's own are not ours to include. A grey setting or command is one that LibreOffice does not have. The menus inside a chart in Word are Excel's. After Merge Documents in Word, Undo does not go back behind the merge: save first. Help > What's This? is grey.
- **Colour schemes:** all of Windows 2000's schemes are there and can be changed. Internet Explorer, Outlook Express, Word, Excel and PowerPoint follow after you start them again.
- **Sharing folders:** checked between test computers only, not with a real Windows PC. Nothing is shared until you share something.
- **Log off and shut down:** Notepad and similar programs ask before unsaved text is lost. Not every program does, so save your work first.
- **Try-out from the stick:** the first Windows program or `.bat` file needs about 1.3 GB of memory. Install first if you want to use those.
- **Internet Explorer:** plain text boxes, buttons and lists on web pages look like Windows 2000, check boxes, sliders and date fields too. Fields for a month or a week are plain text boxes.
- **Backup:** in releases 6 to 22 the report of a backup could overwrite one of your own files. Make backups with release 23 or newer.
- **MS-DOS programs:** small programs were tested, large old games were not.
- **Going back from release 24 to 23:** a backup of encrypted files made with release 24 cannot be read by release 23. If you chose to restart later, Windows Update in release 23 calls the update cancelled; it is still installed at the next start.
- **Recording in Windows programs:** a Windows program that lists recording devices also shows "Monitor of" your sound card. It records what the computer plays.
- **Drive C:** shows EXT4 as its file system, because that is what it is.
- **Second monitor:** the page for several monitors and the choice of sound output were checked in test computers only, not with a real monitor.
- **Company networks:** wireless networks with user names or certificates (802.1X) were checked with a test access point only. The same settings for a cable were not tried.
- **Network:** a Wi-Fi network that hides its name is added with a right-click on the list, Add. The settings and certificates of an OpenVPN connection come from its .ovpn file and cannot be changed in its Properties.
- **Discs:** Windows Media Player shows the films on a home-made DVD as single files, without the disc's menus. Copy-protected DVDs do not play.
- **Left out:** Discord is not included any more: install it yourself, or use it in Internet Explorer.
- **Windows programs:** two installers can run at the same time, which Windows 2000 refuses. Programs that need a driver of their own do not run.
- **Updates of Wine** (the part that runs Windows programs) wait until we have rebuilt its Windows 2000 look. Old Outlook Express mail folders (`.dbx`) cannot be imported.
- **Games:** a few show a general icon until you import your files. The Heroes III map editor in **Game Engines** tells you which files are missing.

<a id="untested"></a>

## Not yet tested on a real Pixelbook

Everything that is special about the Pixelbook:

- Speakers: loudness, clarity and whether the protection works. Headphone switching and microphones.
- Whether Ubuntu's kernel includes the Pixelbook's sound driver and the charge control.
- Touch, pen pressure and side button. Touchpad feel.
- Tablet mode: direction of rotation, and whether the folded keys stay silent.
- Suspend and waking up, by menu and by lid.
- Every special key, screen brightness and the keyboard light.
- Battery life, speed and heat.
- Sharpness of every window on the 2400 × 1600 screen. We checked it only in a virtual machine.
- The internal disk. Our notes assume a fast NVMe disk. [Google told one reporter](https://www.aboutchromebooks.com/news/pixelbook-emmc-or-ssd-storage) that Core i5 models have slower eMMC storage, although [Google's own page](https://support.google.com/pixelbook/answer/7504948?hl=en) says NVMe for all. The installer should handle both.

<a id="untested-any"></a>

## Not tested anywhere

- UTM on a Mac.
- Disk encryption, installing next to another system, and Secure Boot. Leave Secure Boot off.
- Real game files, and playing the Wine and Steam games.
- Most Windows programs. 7-Zip, Notepad++, PuTTY, IrfanView and VLC were installed, used and removed in a test computer; everything else was tested with small programs that we made ourselves.
- Signing in to Gmail or Steam: that needs your own accounts. Printing on a real printer, and network folders on a real Windows PC.

---

[← Add the games](games.md) · [All pages](README.md) · [Programs, mail and updates →](programs.md)
