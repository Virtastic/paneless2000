<!-- written by guide/tools/make-docs.py: change guide/tools/content.py instead -->

# 8. Programs, mail and updates

<a id="wine"></a>

## Windows programs

Double-click a `.exe` or `.msi` file, as in Windows. The first one takes a moment while Windows prepares itself. Installed programs appear in **Start > Programs** and in **Control Panel > Add/Remove Programs**, where you also remove them. 32-bit and 64-bit programs can work, except those with copy protection or their own drivers.

**Older programs:** if one refuses to run because of the Windows version, right-click it, choose **Properties > Compatibility** and pick Windows 95, 98 or NT 4.0. MS-DOS programs run too, in the Command Prompt or in a window of their own.

**Visual Basic and MFC programs:** the files that programs written in Visual Basic 5 and 6 and Visual C++ 6 expect are included. Scripts (`.vbs` and `.js`) run when you double-click them, so open only those you trust.

<a id="linux-apps"></a>

## Linux programs

Double-click a `.deb`, AppImage, Flatpak or Snap file. A Setup window opens and asks for your password. Add/Remove Programs lists these too.

<a id="office"></a>

## Word, Excel and PowerPoint

They are in **Start > Programs** and are LibreOffice with the look of Office 2000. They open and save `.doc`, `.xls` and `.ppt`.

Your own templates: save a document as a template in your template folder (**Tools > Options > File Locations** in Word shows where it is). It then appears under **File > New**. A folder that you make there becomes a tab of its own.

<a id="mail"></a>

## Mail with Gmail

1. Open **Outlook Express**. The Internet Connection Wizard asks for your name and your address.
2. For a Gmail address, Google's own sign-in page opens in a window. Type your password only there, never in a window of the wizard.
3. Allow access. Your folders appear after the first download.

<a id="updates"></a>

## Windows Update

**Start > Windows Update** shows the real updates of Xubuntu and installs them. The Windows 2000 look is put back by itself after every update.

<a id="rollup"></a>

## A newer version of this Windows 2000, without installing again

Improvements come as one file, for example `Windows2000-Update-24.deb`. It works on every older version. Your documents, programs, accounts, passwords and settings stay, and you don't need the USB stick.

Update 8 also takes off Discord and the Snap packages that nothing here uses, about 1 GB. If you installed a Snap yourself, all Snaps stay. The other small programs that are missing from the new image stay on your computer until you remove them in Add/Remove Programs.

1. Copy the file to the desktop, or open the stick it is on in My Computer. Plug in the charger and close your programs.
2. Double-click the file. If **Windows 2000 Update Setup** opens first, click **Next**, then **Install**. Type your password when you are asked.
3. In the wizard, for example **Windows 2000 Service Pack 8**, click **Next**, leave **Archive Files** selected and click **Next** again. It takes one to three minutes.
4. Click **Finish**. The computer restarts. Coming from release 23 or older, the start screen then says **Please wait while Windows updates your files...** for a few minutes, and the computer restarts once more by itself. Leave the charger plugged in.

If the power fails meanwhile, start the computer again: Setup finishes its work before you can log on. To remove the update, use **Control Panel > Add/Remove Programs**. The latest update can be removed if **Archive Files** was selected.

Security updates still come through Windows Update. This file does not replace them.

**Service packs in Windows Update:** a newer version that has been published also appears there as a service pack, under Critical Updates and Service Packs. You can always open the file yourself instead.

---

[← Differences and untested parts](limits.md) · [All pages](README.md) · [Windows 2000 features that are off at first →](extras.md)
