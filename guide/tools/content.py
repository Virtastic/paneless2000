# Content of the owner's guide. Edit this file, then run:  python3 guide/tools/make-guide.py
# It writes guide/GUIDE.html and guide/GUIDE.txt from the same text, so the two never differ.
#
# Inline marks: **bold**, `code`, [link text](url), [link text](#section-id)
# Blocks:
#   H3(title, id)            sub-heading
#   P(text)                  paragraph
#   UL([..]) / OL([..])      lists
#   STEPS(key, [..])         numbered steps with a tick box (ticks are remembered on the phone)
#   CMD(text[, note])        a command to type; one command per line
#   OUT(text[, note])        example output
#   BOX(kind, title, [..])   kind = stop | care | note
#   ROWS([(name, text)..])   label/value rows (stacks on a phone)
#   FIG(file, alt, caption)  picture from guide/tools/img
#   MORE(title, [blocks])    folded away in the page, printed in full in the .txt
#   CHECK(key, title, do, expect, fail, undo)   one hardware check

ISO = "windows-2000-pixelbook-amd64.iso"
BUILD = "dc219a3c"           # first 8 characters of the checksum of the build described here
UPDATED = "31 December 2026"


def H3(t, i=None): return ("h3", t, i)
def P(t): return ("p", t)
def UL(x): return ("ul", x)
def OL(x): return ("ol", x)
def STEPS(k, x): return ("steps", k, x)
def CMD(t, note=None): return ("cmd", t, note)
def OUT(t, note=None): return ("out", t, note)
def BOX(k, t, b): return ("box", k, t, b)
def ROWS(r): return ("rows", r)
def FIG(f, a, c): return ("fig", f, a, c)
def MORE(t, b): return ("more", t, b)
def CHECK(k, t, do, ex, fail, undo): return ("check", k, t, do, ex, fail, undo)


MCB = "https://docs.mrchromebox.tech/docs"

TITLE = "Windows 2000 on your Pixelbook"
SUBTITLE = "Owner's guide: from USB stick to desktop, for the Google Pixelbook 2017 (“eve”)"

INTRO = [
    P("This is Xubuntu Linux 26.04.1, restyled to look and behave like Windows 2000 Professional and tuned for "
      "the 2017 Pixelbook. This guide takes you from preparing the laptop to a working desktop."),
    BOX("care", "New on the real Pixelbook", [
        P("Since 23 December 2026 it has been installed and running on one real Pixelbook. What showed up there (cut-off start menu, tiny pointer, no battery icon) is corrected in this build, but the corrections, like most other tests, were only tried in a virtual machine on a Linux PC (QEMU/KVM). "
          "The other Pixelbook parts (speakers, pen, rotation, suspend and so on) were written from documentation and source code. "
          "So try it from the USB stick first, and follow the order in [section 5](#first-boot)."),
    ]),
    H3("The short version", "short"),
    OL([
        "Back up the Pixelbook. Everything on it will be erased.",
        "Check whether it already has MrChromebox UEFI firmware. If not, install that first. This is the hardest and "
        "riskiest part. [Section 1](#before)",
        "Check the ISO and write it to a USB stick of 8 GB or more. [Section 2](#usb)",
        "Start from the stick **without installing** and do the sound checks. [Section 5](#first-boot)",
        "Install. Setup took about 14 minutes in our virtual machine. [Section 4](#install)",
        "Repeat all the checks, then add your games. [Section 6](#games)",
    ]),
    BOX("note", "Which build is this guide for?", [
        P("It was written for the build whose checksum starts with `" + BUILD + "`. Your `.sha256` file shows yours. "
          "The image is still being improved, so a newer build may have fixed some of the faults listed in "
          "[section 7](#limits)."),
        P("This is a personal build. It contains original Microsoft artwork and sounds, so do not share the ISO publicly."),
    ]),
    H3("How to read the commands", "reading"),
    P("Things to type are in dark boxes, one command between each pair of lines. On a phone a long command continues on an "
      "indented line. A **shaded** piece is one word, even when it is split: type it without a space or a line break."),
]

SECTIONS = []


def section(num, sid, nav, title, blocks):
    SECTIONS.append((num, sid, nav, title, blocks))


# ------------------------------------------------------------------------------------------------ 1
section("1", "before", "Before", "Before you start", [
    H3("What you need", "need"),
    UL([
        "The Pixelbook and its 45 W USB-C charger.",
        "A USB stick of 8 GB or more, which will be erased. The Pixelbook has two USB-C ports and no USB-A, so an "
        "ordinary stick needs an adapter.",
        "A **second** USB stick for the firmware backup, if you still have to change the firmware.",
        "Wired headphones, for the sound checks.",
        "Another computer to make the stick, and your phone to read this.",
    ]),
    H3("Back up", "backup"),
    P("Copy everything you want to keep off the Pixelbook, to Google Drive or another disk. It gets wiped twice on the way: "
      "once when you turn on developer mode, and again when you install. Check that you can open the copies on another device."),
    P("If a school or employer manages the Pixelbook, stop here. MrChromebox says not to modify a managed device without "
      "written permission."),

    H3("Does the Pixelbook need new firmware?", "fw-need"),
    P("**Yes, unless it has been done already.** Google's original firmware is made to start ChromeOS, not an ordinary PC "
      "installer like this one. The image was designed for MrChromebox's **UEFI (Full ROM)** firmware, which turns the "
      "Pixelbook into a normal UEFI PC. MrChromebox [lists the 2017 Pixelbook (board name EVE) as supported]"
      "(" + MCB + "/supported-devices.html)."),
    P("MrChromebox also offers a milder option, RW_LEGACY, which keeps ChromeOS and needs no hardware work. We have not planned "
      "for it or tested it with this image."),

    H3("How to tell if it is already done", "fw-check"),
    P("Shut the Pixelbook down fully, turn it on and watch the first screen."),
    ROWS([
        ("ChromeOS starts, or a white screen says “OS verification is OFF”",
         "**Not done.** It has the original firmware (or RW_LEGACY). Read on."),
        ("A coreboot logo (a brown hare), and pressing `Esc` opens a menu that includes “Boot Menu”",
         "**Done.** Go to [section 2](#usb)."),
        ("Black screen with the text `Shell>`",
         "**Done**, but there is nothing to start from. Type `exit` and press Enter to reach the menu."),
        ("The menu or logo shows a version older than 2603",
         "**Update it first**, with the same Firmware Utility Script. With older versions the Wi-Fi card can disappear after the laptop has slept."),
        ("Still not sure",
         "MrChromebox's [Firmware Utility Script](" + MCB + "/fwscript.html) shows the firmware type and the write-protect "
         "state when it opens. Quit without choosing anything."),
    ]),

    H3("If it is not done: what is involved", "fw-do"),
    BOX("stop", "Read this before you decide", [
        UL([
            "Flashing firmware can leave the laptop unable to start (“bricked”). MrChromebox describes the risk as small, but "
            "repair needs extra hardware and some skill.",
            "It removes ChromeOS and its recovery mode completely.",
            "It is unsupported and may void a warranty.",
            "Going back needs the backup of your original firmware. MrChromebox's script can no longer restore ChromeOS firmware once a model passes "
            "Google's update end date. [Google's list](https://support.google.com/chrome/a/answer/6220366?hl=en) "
            "currently shows **Aug 2027** for the Pixelbook.",
        ]),
    ]),
    P("MrChromebox suggests allowing 1 to 3 hours. The steps below are only an overview. **Take the commands from the official "
      "pages, not from here**, because they change."),
    STEPS("fw", [
        "**Read** [Getting Started](" + MCB + "/getting-started.html) and the [FAQ](" + MCB + "/faq.html) from start to finish. "
        "Charge the battery above 50 % and keep the charger plugged in.",
        "**Turn on developer mode.** This erases the Pixelbook. In short: press `Esc` + `Refresh` + `Power` together, then `Ctrl` + `D`, then "
        "Enter. Official page: [Developer Mode](" + MCB + "/boot-modes/developer.html).",
        "**Turn off firmware write protection.** This is the hardware step; choose one of the two methods below. "
        "Official page: [Disabling write protect](" + MCB + "/firmware/wp/disabling.html).",
        "**Run the Firmware Utility Script** and choose the UEFI (Full ROM) option. Official page: "
        "[Flashing firmware](" + MCB + "/firmware/flashing-firmware.html).",
        "**Say yes when it offers to back up the original firmware.** Save it to the second USB stick, then copy it to another "
        "computer or to cloud storage as well.",
        "**If the script reports an error, do not shut down.** Use its menu to restore the backup, and keep the log file.",
        "**When it succeeds, power off** from the script's own menu. If you unplugged the battery, reconnect it now.",
        "**Be patient at the first start.** The screen can stay black for a minute. If nothing has happened after 2 minutes, "
        "press `Refresh` + `Power`.",
    ]),
    BOX("care", "Skip the Pixelbook touchpad option", [
        P("The script has an extra item that downgrades the Pixelbook's touchpad firmware. It is only for people installing the "
          "real Microsoft Windows. This image is Linux, whatever it looks like, so leave the touchpad firmware alone."),
    ]),
    H3("The two ways to turn off write protection", "fw-wp"),
    P("MrChromebox lists the Pixelbook as “CR50 (SuzyQ, battery)”, which means that either method works. The warnings about "
      "“Ti50” on those pages are for newer Chromebooks."),
    ROWS([
        ("Unplug the battery",
         "Open the case, unplug the battery from the main board, then run the laptop from a charger of at least 45 W while you flash. "
         "No special cable needed. iFixit's [back panel guide](https://www.ifixit.com/Guide/Google+Pixelbook+Battery+(Back+Panel)+Replacement/103036) "
         "rates opening it as moderate: T3 and T5 Torx screwdrivers, 20 screws, and rubber covers that must be prised off first. "
         "The battery is glued to the back panel, so do not try to separate the two. Shut down and unplug the charger before you "
         "touch the connector."),
        ("Use a SuzyQable",
         "A special USB debug cable that lets you turn protection off without opening the case. It needs developer mode and "
         "typed commands from the official page. It is also the tool that can later help rescue a laptop that will not start, "
         "if you prepare for that *before* flashing; the official page explains how."),
    ]),
])

# ------------------------------------------------------------------------------------------------ 2
section("2", "usb", "USB stick", "Make the USB stick", [
    BOX("stop", "This erases the whole stick", [
        P("Copy anything you want to keep off it first. Then unplug every other USB disk, so that you cannot pick the wrong one."),
    ]),
    P("You need two files, kept in the same folder:"),
    UL(["`" + ISO + "` (about 2.9 GB)", "`" + ISO + ".sha256` (its checksum)"]),

    H3("First, check the download", "verify"),
    P("This proves that the file is complete and undamaged. Do it on the computer that will write the stick."),
    P("**Linux.** Go to the folder that holds the files, then run the check:"),
    CMD("cd ~/Downloads/xubuntu-iso\nsha256sum -c " + ISO + ".sha256"),
    P("**macOS** (Terminal, in the folder that holds the files):"),
    CMD("shasum -a 256 -c " + ISO + ".sha256"),
    P("Both must answer with the file name followed by `OK`. If it says `FAILED`, copy the file again and do not use it."),
    P("**Windows** (PowerShell, in the folder that holds the files):"),
    CMD("Get-FileHash .\\" + ISO + "\nGet-Content .\\" + ISO + ".sha256"),
    P("The two long codes must match. Capital or small letters make no difference."),

    H3("Write it from macOS or Windows", "write-etcher"),
    P("[balenaEtcher](https://etcher.io/) is the simplest choice. It runs on Windows 10 or newer, macOS 13 or newer and Linux, "
      "and checks the stick after writing."),
    STEPS("etcher", [
        "Plug in the stick and open Etcher.",
        "Choose the ISO file.",
        "Choose the stick. **Check its name and size.**",
        "Start, and wait until the check has finished too. Then eject the stick.",
    ]),
    MORE("Windows: using Rufus instead", [
        P("[Rufus](https://rufus.ie/en/) works as well. Select the stick, select the ISO and press Start. When it says that the image is an "
          "“ISOHybrid”, [Ubuntu's instructions](https://ubuntu.com/desktop/docs/en/latest/how-to/create-a-bootable-usb-stick/) "
          "say to confirm “Write in ISO Image mode”. If that stick does not start, write it again in **DD Image mode**, which makes "
          "an exact copy."),
    ]),

    H3("Write it from Linux", "write-linux"),
    P("Etcher works here too. To use the command line, first find out which device is the stick."),
    STEPS("dd", [
        "With the stick **unplugged**, run the first command below.",
        "Plug the stick in, wait a few seconds and run it again. The line that is new is your stick.",
        "Check three things: the new line says `usb`, the size matches your stick, and it is **not** your computer's own disk.",
        "Write down its name, for example `sda`. In the commands after that, replace `sdX` with that name. Use the whole disk "
        "(`sda`), not a partition (`sda1`).",
    ]),
    CMD("lsblk -d -o NAME,SIZE,TRAN,MODEL", "Lists disks only. It changes nothing."),
    OUT("NAME      SIZE TRAN MODEL\nsda      14.4G usb  Flash Drive\nnvme0n1 476.9G nvme Internal SSD",
        "Here `sda` is the stick. `nvme0n1` is the computer's own disk, so never use that one. Yours will look different."),
    BOX("stop", "The next command overwrites whatever you name", [
        P("If you type the wrong name, `dd` destroys that disk without asking. Read the line twice before you press Enter."),
    ]),
    CMD("cd ~/Downloads/xubuntu-iso\nsudo umount /dev/sdX*\nsudo dd if=" + ISO + " of=/dev/sdX bs=4M conv=fsync status=progress",
        "“not mounted” from umount is fine."),
    P("Optional: read the stick back and compare it with the file. It prints `SAME` if every byte matches."),
    CMD("sudo cmp -n $(stat -c %s " + ISO + ") " + ISO + " /dev/sdX && echo SAME"),
    P("Prefer a window to a command? Ubuntu recommends the Disks app: Drive Options, then Restore Disk Image. "
      "[Ubuntu's page](https://ubuntu.com/desktop/docs/en/latest/how-to/create-a-bootable-usb-stick/) has the steps, and the "
      "`dd` steps for macOS."),
    BOX("note", "Not tested by us", [
        P("In our tests the ISO was attached to a virtual machine as a CD. We have not started a computer from a written stick yet."),
    ]),
])

# ------------------------------------------------------------------------------------------------ 3
section("3", "utm", "Try on a Mac", "Optional: try it on a Mac with UTM", [
    BOX("care", "Slow on Apple silicon, and not tested on a Mac", [
        P("The image is made for Intel processors. A Mac with an M-series chip has to imitate one in software, and that will be "
          "**very slow**. We have no Mac to try it on. With the settings below, the image started and worked in QEMU, the program "
          "that UTM is built on, with the processor imitated in software: the desktop took about 10 minutes to appear on our PC. "
          "Use it to look at the desktop, not to judge speed."),
    ]),
    P("[UTM](https://getutm.app/) is a free download from its website, or a paid download from the Mac App Store. These settings "
      "are for UTM 5.0.9, which needs macOS 12 or newer. Press **+** and go through the pages in this order:"),
    ROWS([
        ("Start", "**Emulate** (“Slower, but can run other CPU architectures”)"),
        ("Operating system", "**Linux**"),
        ("Machine", "**Intel ICH9 based PC (2009, x86_64)**"),
        ("Memory", "**4096 MB**. Leave CPU cores at Default."),
        ("Display output", "Leave **on**. Leave “hardware OpenGL acceleration” **off**."),
        ("Boot image", "**Boot from ISO image**, then Browse and choose the ISO. This becomes the CD drive."),
        ("Storage", "**40 GiB** or more. Our test disk was 40 GB."),
        ("Shared directory", "Leave empty."),
        ("Summary", "Tick **Open VM Settings**, then Save."),
    ]),
    P("Then check these in the settings window:"),
    ROWS([
        ("QEMU", "**UEFI Boot** must be ticked. It is by default for this machine type."),
        ("Display", "Start with the default card. If the screen stays black, change “Emulated Display Card” to **VGA**, which is the "
                    "type we tested with. Leave Retina Mode off."),
        ("Drives", "The ISO should be listed as a CD/DVD (ISO) image."),
    ]),
    P("Press Run. A black menu appears first; it starts by itself after 30 seconds."),
    UL([
        "**After installing in UTM:** UTM's guide warns that the restart may hang on a black screen. If so, stop the machine, "
        "clear the ISO from the CD drive and start it again.",
        "**On an Intel Mac**, choose **Virtualize** instead of Emulate. UTM can then use the processor directly, which is much faster.",
        "The Pixelbook features switch themselves off in a virtual machine, so you cannot test them here.",
    ]),
])

# ------------------------------------------------------------------------------------------------ 4
section("4", "install", "Install", "Install it", [
    BOX("stop", "Installing erases the Pixelbook's disk", [
        P("Nothing is erased until you click **Install** on the “Erase the Disk” page. Before that you can stop at any time. "
          "Until then you are only trying the system from the stick, and changes you make are lost at restart."),
    ]),
    H3("Start from the stick", "boot-usb"),
    STEPS("boot", [
        "Turn the Pixelbook off. Plug in the charger, the USB stick and your **headphones**. Keep the headphones out of your ears: "
        "they are there to keep the speakers quiet (see [section 5](#first-boot)).",
        "Turn it on and press `Esc` when the coreboot logo appears.",
        "Choose **Boot Menu**, then the USB stick. If it is not listed, go back to the main menu, take the stick out, put it in again, "
        "wait about 3 seconds and look again. Try the other port too.",
        "A black menu says “Please select the operating system to start”. Press Enter on the first line, or wait 30 seconds.",
        "If the screen then stays blank, start again and choose the second line, **[VGA mode]**.",
        "The Windows 2000 start-up picture appears, and then the desktop. No password is needed. If anything ever asks, the user name "
        "is `xubuntu` and the password is empty.",
    ]),
    FIG("boot-menu.webp", "Black text menu: Please select the operating system to start, with Microsoft Windows 2000 Professional highlighted",
        "The first menu from the USB stick."),
    BOX("note", "Room for trying things out", [
        P("Started from the stick, the system keeps everything in memory, about half of it. Large programs such as Steam do not fit: windows then "
          "stop answering. Install those only after you have installed the system."),
    ]),
    BOX("care", "Do not install yet", [
        P("Do checks 1 to 5 in [section 5](#first-boot) now, while nothing has been changed. If the sound protection, "
          "the keyboard or Wi-Fi does not work here, installing will not fix it."),
    ]),

    H3("Go through Setup", "setup"),
    P("These are the pages in order. **Back** returns to the page before, as long as nothing has been erased."),
    STEPS("setup", [
        "On the desktop, double-click **Windows 2000 Setup**.",
        "**Welcome to the Windows 2000 Setup Wizard:** click Next. Setup then looks at your devices for a moment.",
        "**Regional Settings:** the first **Customize** button changes the language and region, the second one the keyboard.",
        "**Networking Settings:** click **Wireless** and choose your Wi-Fi network. Setup then installs updates as well. Without a "
        "connection, just click Next; you can update later.",
        "**Personalize Your Software:** type your name.",
        "**Computer Name and Password:** check the computer name and user name, and type a password twice. You need this password to log on "
        "and for every `sudo` command. Do not lose it.",
        "**Date and Time Settings:** choose your time zone.",
        "**Select a Disk:** pick the disk inside the Pixelbook. Go by the size. The USB stick you started from is not in the list. With "
        "more than one disk, none is chosen for you.",
        "**Erase the Disk:** this is your last chance to stop. Check the name and size of the disk, then click **Install**. Pressing Enter "
        "here goes back, on purpose.",
        "Wait. Setup shows a few slides, then a list of final tasks. It took about 14 minutes in our virtual machine, updates included. Keep "
        "the charger in.",
        "**Completing the Windows 2000 Setup Wizard:** click **Finish**, and pull the stick out as soon as the screen goes dark.",
    ]),
    FIG("disk.webp", "Select a Disk page of Windows 2000 Setup with a list of disks and an Advanced button",
        "Choosing the disk. Your disk will have another name and size."),
    FIG("review.webp", "Erase the Disk page with the name and size of the disk and a caution that all data will be lost",
        "The last page before anything is erased."),
    BOX("note", "When Setup shows modern pages", [
        P("The **Advanced** button on the disk page opens Ubuntu's own installer pages, for disk encryption or for keeping another system. "
          "Setup also changes to those pages by itself if something is not as it expects, and tells you so first. Nothing has been erased at that "
          "point. We did not test encryption or a second system."),
    ]),

    H3("The first start from the disk", "first-start"),
    UL([
        "You should see the start-up picture, then **Log On to Windows**. Type your password and press OK.",
        "The desktop opens with a Getting Started window. A balloon may tell you that updates are available. That is normal.",
        "The network icon can take about a minute to appear beside the clock.",
        "If the USB stick's menu comes up again, turn the laptop off, remove the stick and start it.",
        "If you land on `Shell>` or the firmware menu, choose **Boot Menu** and then the internal disk or the Ubuntu entry.",
    ]),
    FIG("logon.webp", "Log On to Windows dialog with user name and password",
        "The log-on window. “test” was our test account."),
])

# ------------------------------------------------------------------------------------------------ 5
section("5", "first-boot", "First boot", "First boot on the Pixelbook", [
    P("Do checks 1 to 5 from the USB stick before you install. After installing, do them all again, in this order."),
    BOX("stop", "Sound comes first, and quietly", [
        P("On ChromeOS, special software protects the Pixelbook's small speakers from overload. Linux does not have it. The image "
          "replaces it with fixed low limits on the amplifier and a guard that puts them back if anything raises them. This has "
          "**never been heard on a real Pixelbook**. If it fails, loud sound could damage the speakers for good."),
        UL([
            "Windows' log-on sound plays **by itself** when the desktop appears. For the first start, have headphones plugged in "
            "(not on your ears), so that sound should go there and not to the speakers.",
            "Press the **Mute** key as soon as the desktop is there. It is the eighth key in the top row.",
            "Play nothing through the speakers until checks 1 and 2 have passed.",
            "**If you hear buzzing, crackling or distortion, mute at once.**",
            "Never raise “Speaker Volume” or similar amplifier controls in a mixer such as alsamixer.",
            "Do not run Chromebook audio scripts from other guides. The image is already set up, and the general Chromebook "
            "speaker profile is louder than the one chosen here.",
        ]),
    ]),
    P("Most checks use the Command Prompt: **Start > Programs > Accessories > Command Prompt**. It looks like Windows, but Linux "
      "commands work in it. Capital and small letters matter."),

    CHECK("c1", "Health report",
          [P("Run the built-in report. It only reads and changes nothing."),
           CMD("pixelbook-check"),
           P("To keep a copy as a text file in your own folder:"),
           CMD("pixelbook-check --no-color > ~/pbc.txt"),
           P("On the USB stick that file is lost at restart, so photograph the screen instead."),
           P("Two more quick checks of the start-up:"),
           CMD("journalctl -b | grep -i 'ordering cycle'\nsystemctl is-active systemd-udev-trigger")],
          [UL(["**No `[FAIL]` lines.** The Summary at the end counts failures and warnings.",
               "`DMI product is EVE` and `pixelbook-setup has run`.",
               "In Audio: `snd_soc_avs loaded`, `gains within safe limits`, `pixelbook-amp-guard watcher active`, and a speaker card "
               "that uses `Google-Eve-1.0.conf`.",
               "The first start-up check prints nothing; the second says `active`.",
               "**Write down the card number** on the line with `driver=avs_max98927`, for example `card 1`. You need it in check 2."])],
          [P("If a `[FAIL]` line is about **audio, speakers or the amplifier, stop here with sound.** Leave it muted and use the rest of "
             "the laptop. Most fail lines include the command that should repair them."),
           P("If there is no speaker card at all, the speakers simply will not work. We could not tell beforehand whether Ubuntu's "
             "kernel includes the right driver.")],
          [P("Nothing to undo.")]),

    CHECK("c2", "Speaker guard (silent test)",
          [P("Make sure that **nothing is playing**. This test raises the amplifier setting on purpose and checks that the guard puts it back. "
             "Replace `N` with the card number from check 1."),
           CMD("amixer -c N cset name='Left Speaker Volume' 6\namixer -c N cget name='Left Speaker Volume'")],
          [P("The second command shows `values=3` within a second: the guard has pulled it back from 6. The guard also writes a line "
             "about it in its log, which you can read with `journalctl -t pixelbook-amp-guard`.")],
          [P("If it still says 6, put it back yourself and **do not use the speakers**:"),
           CMD("amixer -c N cset name='Left Speaker Volume' 3"),
           P("Use Bluetooth headphones or a monitor with sound for now. To switch the built-in sound off completely, see "
             "“Built-in sound driver” in the [undo list](#undo).")],
          [P("The guard resets the value itself. Do not turn the guard off while you use the speakers.")]),

    CHECK("c3", "Speakers, headphones and microphone",
          [P("Only if checks 1 and 2 passed. Unplug the headphones, click the speaker icon beside the clock and set the volume to "
             "about **20 %**. Unmute, then play a short test noise (a soft hiss, left and then right):"),
           CMD("speaker-test -c 2 -t pink -l 1"),
           P("Then play some music. Raise the volume in small steps and listen each time. Next, plug the headphones in. "
             "Last, record five seconds and play the file `t.wav` from your own folder:"),
           CMD("arecord -D default -c 4 -f S16_LE -r 48000 -d 5 ~/t.wav"),
           P("If you use a monitor with speakers over USB-C, try its sound too.")],
          [P("Clean sound from both sides. Sound moves to the headphones when you plug them in and returns when you unplug them. "
             "The recording is audible, though it may be quiet.")],
          [P("**Any buzz or distortion:** mute at once and stay below that volume. If it only distorts near 100 %, lower the limit "
             "(on the installed system):"),
           CMD("sudo sed -i 's/MAX_SPK=3/MAX_SPK=2/' /usr/local/sbin/pixelbook-amp-guard\nsudo systemctl restart pixelbook-amp-guard"),
           P("**Quiet microphone:** raise the recording level in the volume settings.")],
          [P("To undo the lower limit, run the same two commands with `MAX_SPK=2/MAX_SPK=3` in the first one.")]),

    CHECK("c4", "Wi-Fi",
          [P("Double-click the network icon beside the clock (two small monitors). In “Connect to Wireless "
             "Network”, click your network and type its password twice. Then open Internet Explorer, which is really Firefox, and load a page.")],
          [P("The icon loses its red X and pages load.")],
          [P("Wait a minute after logging on, because the icon appears late. Then try with the charger plugged in: Wi-Fi power saving "
             "is on only on battery. If it is bad only on battery, turn that saving off:"),
           CMD("sudo sed -i '/WIFI_PWR_ON_BAT/s/=on/=off/' /etc/tlp.d/91-pixelbook-eve.conf\nsudo tlp start"),
           P("If Wi-Fi does not work at all, use a USB-C network adapter to get online.")],
          [P("Run the same two commands with `=off/=on` instead of `=on/=off`.")]),

    CHECK("c5", "Touch screen and touchpad",
          [P("Tap and drag on the screen with a finger. On the touchpad, try a one-finger tap (click), a two-finger tap (right click) "
             "and two-finger scrolling.")],
          [P("Everything lands where you touch. Scrolling goes the classic way, not the “natural” way.")],
          [P("Look for the `WCOM` (screen) and `18D1:5028` (touchpad) lines in the health report. If they are missing, the device was "
             "not found. A USB mouse will do for now.")],
          [P("To go back to standard touchpad behaviour, run this, then log off and on:"),
           CMD("sudo rm /etc/X11/xorg.conf.d/40-pixelbook-touchpad.conf")]),

    CHECK("c6", "Pixelbook Pen",
          [P("Hover the pen, tap with it, then draw in a program that supports pressure, such as Paint. Hold the side button and tap.")],
          [P("The pointer follows the pen, harder strokes look stronger, and the side button works as a right click. With an external "
             "monitor connected, pen and finger stay on the built-in screen.")],
          [P("The pen uses the same sensor as touch, so check that touch works first.")],
          [P("The side button is `pen_button` in the tablet settings file. See “Tablet settings” in the [undo list](#undo).")]),

    CHECK("c7", "Tablet mode and rotation",
          [P("Fold the screen all the way back. Turn the laptop to each side. Press some of the folded-back keys, then the volume "
             "buttons on the side.")],
          [P("The screen turns with you, the touchpad switches off. The folded keys type nothing; "
             "the volume buttons still work. Unfold it, and everything goes back. To type on the screen, start **Start > Programs > Accessories > Accessibility > On-Screen Keyboard** yourself; it never opens on its own.")],
          [P("Ask the tablet program what it sees:"),
           CMD("pixelbook-tablet --status"),
           P("**It turns the wrong way:** swap `map_left_up` and `map_right_up` in the tablet settings file. "
             "**It turns when you don't want it to:** use “Screen Rotation Lock” in the Start menu.")],
          [P("Turn off rotation, or let the on-screen keyboard open by itself when you fold the screen (`osk = true`). See “Tablet settings” in the [undo list](#undo).")]),

    CHECK("c8", "Suspend (Stand by)",
          [P("Save your work. Choose **Start > Shut Down > Stand by**, wait a minute and wake it with a key. Then do the same by closing "
             "the lid. Afterwards run:"),
           CMD("cat /sys/power/suspend_stats/fail")],
          [P("It wakes within a few seconds and the number is `0`. Wi-Fi, touch, sound and the keyboard light still work. "
             "**Repeat check 2 after waking**, before you play any sound.")],
          [P("If it does not wake, hold the power button until it turns off, then start it again. Until this is solved, shut down "
             "instead of closing the lid. In tablet mode, brushing the folded touchpad may wake it.")],
          [P("The image changes nothing here, so there is nothing to undo. Hibernate is separate, see [section 9](#hibernate).")]),

    CHECK("c9", "Keyboard keys",
          [P("Try each of these:"),
           ROWS([
               ("Top row", "Back, Refresh, Full screen, Window overview, Brightness down and up, Play, Mute, Volume down and up"),
               ("`Search` tapped alone", "Start menu"),
               ("`Search` + top row", "`F1` to `F10`"),
               ("`Search` + arrows", "Left = Home, Right = End, Up = Page Up, Down = Page Down"),
               ("`Search` + `Backspace`", "Delete"),
               ("`Alt` + brightness keys", "Keyboard light"),
               ("`Ctrl` + `Alt` + `Backspace`", "Windows Security, the `Ctrl` + `Alt` + `Del` screen"),
           ])],
          [P("Each one does what the list says.")],
          [P("See what a key sends (press `Ctrl` + `C` to stop):"), CMD("sudo keyd monitor")],
          [P("See “Keyboard layout” in the [undo list](#undo). The top row then sends plain F1 to F10.")]),

    CHECK("c10", "Battery and heat",
          [P("Look at “Power, suspend, battery” in the health report. Use the laptop on battery for an evening."),
           P("Optional: stop charging at 80 % to spare the battery. It works only while the system is running, and only if the "
             "Pixelbook's controller supports it:"),
           CMD("sudo systemctl enable --now pixelbook-charge-limit")],
          [P("The battery line shows the charge, the health and the number of cycles. The report warns below 70 % health. The Pixelbook has "
             "no fan, so getting warm is normal. With the limit on, charging pauses at 80 % and starts again at 75 %.")],
          [P("If battery life or speed is poor, note what the report says about TLP and thermald.")],
          [P("To let it charge to 100 % again:"),
           CMD("sudo systemctl disable --now pixelbook-charge-limit")]),

    CHECK("c11", "After the first updates",
          [P("Install the updates from **Start > Windows Update**, or type:"),
           CMD("sudo apt update\nsudo apt upgrade"),
           P("Restart, then run the health report again.")],
          [P("Still no `[FAIL]` lines, and the speaker card still uses `Google-Eve-1.0.conf`.")],
          [P("If a line says that the speaker profile was modified, keep the sound muted and run:"),
           CMD("sudo apt install --reinstall alsa-ucm-conf\nsudo pixelbook-setup --ucm-only"),
           P("If the laptop no longer starts properly, use “Last Known Good Configuration” ([below](#rescue)).")],
          [P("Updates cannot be taken back as a whole. “Last Known Good Configuration” starts the previous kernel.")]),

    H3("If it does not start properly", "rescue"),
    P("The start-up menu is normally hidden. It appears by itself for 30 seconds after a failed start. Otherwise press `Esc` "
      "**once** just after the coreboot logo has gone. At the menu press `F8`, which should be the **Mute** key because the top row sends "
      "F1 to F10 at this stage. Choose an item, press Enter, then press Enter again to start."),
    ROWS([
        ("Enable VGA Mode", "Basic graphics. For a black or broken picture."),
        ("Last Known Good Configuration", "Starts the previous kernel. For trouble after an update."),
        ("Safe Mode", "Asks for the user name and password of an administrator, then opens Ubuntu's recovery menu."),
        ("Safe Mode with Networking", "Text only, with network. Log on with your user name and password."),
        ("Safe Mode with Command Prompt", "Asks for the user name and password of an administrator, then opens a text screen with full administrator rights. Type EXIT instead of a name to restart."),
    ]),
    P("Keep your password safe: without it these modes do not open, and the computer can only be repaired from the installation stick."),
    P("If you end up at a `grub>` prompt (this can happen when `Esc` is pressed several times), hold the power button to turn "
      "the laptop off and start again."),

    H3("Undo list", "undo"),
    P("Each change can be undone by itself on the installed system. Type the commands in the Command Prompt."),
    MORE("Show all undo commands", [
        P("**Keyboard layout.** The top row then sends plain F1 to F10."),
        CMD("sudo systemctl disable --now keyd\nsudo rm /etc/keyd/cros.conf"),
        P("**Keyboard key table:**"),
        CMD("sudo rm /etc/udev/hwdb.d/61-pixel*-keyboard.hwdb /etc/udev/hwdb.d/62-paneless-eve-keyboard.hwdb\nsudo systemd-hwdb update\n"
            "sudo udevadm trigger -s input"),
        P("**Built-in sound driver.** Afterwards only a monitor connected by USB-C can play sound; the speakers stay silent. Restart after it."),
        CMD("sudo rm /etc/modprobe.d/snd-avs.conf"),
        P("**Volume limit at 100 %.** This is part of the speaker protection, so leave it in place if you use the speakers."),
        CMD("sudo rm /etc/wireplumber/wireplumber.conf.d/5{1,2}-*.conf\nsystemctl --user restart wireplumber"),
        P("**Speaker guard.** Do not turn it off while you use the speakers. For a short, silent test only:"),
        CMD("sudo systemctl stop pixelbook-amp-guard"),
        P("**Power settings for the Pixelbook.** Afterwards it is slower on battery."),
        CMD("sudo rm /etc/tlp.d/91-pixelbook-eve.conf\nsudo tlp start"),
        P("**Touchpad settings.** Log off and on afterwards."),
        CMD("sudo rm /etc/X11/xorg.conf.d/40-pixelbook-touchpad.conf"),
        P("**Tablet settings.** Make your own copy of the settings file and open it. Set `auto_rotate` or `disable_touchpad` to `false`, "
          "or `osk` to `true` if the on-screen keyboard should open by itself when you fold the screen. Save, then log off and on."),
        CMD("mkdir -p ~/.config\ncp /usr/share/pixelbook-kit/paneless/pixelbook-tablet.conf.example ~/.config/pixelbook-tablet.conf\n"
            "notepad ~/.config/pixelbook-tablet.conf"),
        P("**Small memory and disk tuning:**"),
        CMD("sudo systemctl disable pixelbook-tune"),
        P("**Charge limit:**"),
        CMD("sudo systemctl disable --now pixelbook-charge-limit"),
        P("**Services we turned off** because the Pixelbook does not need them:"),
        CMD("sudo systemctl enable --now ModemManager gpu-manager fwupd-refresh.timer snapd snapd.seeded snapd.apparmor"),
        P("**Start over with the Pixelbook setup.** This does the opposite: it applies all the image's settings again at the next "
          "restart. Use it if you removed too much."),
        CMD("sudo rm /var/lib/pixelbook-kit/done"),
        P("The log of that setup is `/var/lib/pixelbook-kit/setup.log`."),
    ]),
    P("**Going back to ChromeOS** is a separate job: restore the original firmware from your backup, then use a ChromeOS recovery "
      "stick. See MrChromebox's [Reverting to stock](" + MCB + "/reverting/)."),
])

# ------------------------------------------------------------------------------------------------ 6
RTS = [
    ("Age of Empires II", "Installed copy from CD, GOG or Steam. Needs `empires2.exe`."),
    ("StarCraft", "Installed copy from CD or Blizzard's free version. Needs `StarDat.mpq` and `StarCraft.exe`."),
    ("Warcraft III", "Classic CD install, patched to 1.26–1.29. Needs `War3.mpq`. Reforged does not work."),
    ("Red Alert 2", "CD, Steam or EA. Needs `ra2.mix`."),
    ("Warcraft II", "DOS CD, Battle.net Edition or GOG. Needs `REZDAT.WAR` or `INSTALL.MPQ`."),
    ("C&C Red Alert", "**Nothing.** It downloads the free game files itself."),
]
CITY = [
    ("SimCity 2000", "GOG Special Edition or DOS CD. Needs `SC2000.EXE`."),
    ("SimCity 3000 Unlimited", "CD, Steam or EA. Needs `Apps\\SC3U.exe`."),
    ("SimCity 4", "Deluxe from CD, Steam or EA. Needs `Apps\\SimCity 4.exe`. Heavy for this laptop."),
    ("RollerCoaster Tycoon 2", "GOG, Steam or CD. Needs `Data\\g1.dat`."),
    ("Caesar III", "GOG, Steam or CD, patched to 1.0.1.0. Needs `c3.eng`."),
    ("The Sims", "Complete Collection from CD. Needs `Sims.exe`."),
    ("Dungeon Keeper 2", "GOG, EA or CD. Needs `DKII-DX.exe` or `DKII.exe`."),
]
TBS = [
    ("Heroes of Might and Magic III", "Shadow of Death or Complete, from GOG or CD. The game's own launcher imports it."),
    ("Alpha Centauri", "GOG or Steam Planetary Pack. Needs `terranx.exe`."),
    ("Civilization II", "Multiplayer Gold or Test of Time CD. Needs `civ2.exe`."),
    ("Civilization III", "Complete, from GOG or Steam. Needs `Civ3Conquests.exe` or `Civilization3.exe`."),
    ("X-COM: UFO Defense", "GOG, Steam or CD. Needs `GEODATA\\WORLD.DAT`."),
]
RPG = [
    ("Diablo", "GOG or CD. Needs `DIABDAT.MPQ`. A free demo works without it."),
    ("Diablo II", "With Lord of Destruction, patched to 1.14d. Needs `d2data.mpq`."),
    ("Baldur's Gate II", "Classic version, not Enhanced Edition. Needs `chitin.key`."),
    ("Fallout 2", "GOG, Steam or CD. Needs `master.dat` and `critter.dat`."),
    ("Morrowind", "GOG, Steam or CD. The game's own wizard imports it."),
]
FPS = [
    ("Half-Life", "Buy and install it in Steam. Nothing to import."),
    ("Counter-Strike 1.6", "Buy and install it in Steam. Nothing to import."),
    ("Deus Ex", "Game of the Year, from GOG or Steam. Needs `System\\DeusEx.exe`."),
    ("Quake III Arena", "CD, Steam or GOG. Needs `baseq3\\pak0.pk3`. OpenArena is a free alternative."),
    ("Doom", "GOG or Steam. Needs `DOOM.WAD`. The shareware version works without it."),
]

section("6", "games", "Games", "Add the games", [
    P("The image comes ready for 28 classic games and Pinball, but without the game files. First you install the engines once. "
      "Then each game asks for **your own copy** the first time you open it."),
    H3("Install the engines", "engines"),
    STEPS("games", [
        "Connect to Wi-Fi and plug in the charger. It downloads several gigabytes; our test took about 8 to 10 minutes.",
        "Open **Start > Programs > Accessories > Command Prompt**, type the command below and enter your "
        "password.",
        "Wait for the summary. If something failed, it prints the exact command to try again. Running the whole thing again is safe.",
        "Log off and on once. The games are then in **Start > Programs > Games** and in the **Games** folder on the desktop.",
    ]),
    CMD("install-games"),
    P("Afterwards our test disk had about 14 GB in use: the system plus every engine, without any game files. To see the list or "
      "install only some of the games:"),
    CMD("install-games --list\ninstall-games doom xcom"),

    H3("Import your own game", "import"),
    STEPS("import", [
        "Have your copy ready: a GOG installer (`setup_….exe`, with its `.bin` parts in the same folder), the game CD in a USB drive, or "
        "a folder copied from a PC where the game is installed.",
        "Open the game from the Start menu. A window says that Setup cannot find the files.",
        "Choose where your copy is, press OK and select the file or folder.",
        "Setup copies the files, takes the game's own icon and starts the game.",
    ]),
    FIG("import.webp", "Age of Empires II Setup window offering GOG installer, installed folder or CD, CD Setup, and opening the game folder",
        "The window you get the first time you open a game."),
    UL([
        "Files go to `C:\\home\\<you>\\Games\\<Genre>\\<Game>`. You can also copy them there yourself.",
        "It also accepts CD images (`.iso`, `.cue`), archives (`.zip`, `.7z`), Linux GOG installers and a whole Steam library folder.",
        "If a CD holds only a `SETUP.EXE`, choose “Run Setup from the game CD”. That is for the games that run through Wine.",
        "Pinball needs a Windows 2000 or XP CD (the `I386` folder). It is in Start > Programs > Accessories > Games.",
    ]),
    P("Useful commands. The game names are the ones from `--list` above."),
    CMD("paneless-game --list\npaneless-game doom --import", "Shows which games are ready; imports one again."),
    P("Logs are in `~/.local/share/paneless-games/logs/`."),

    H3("What each game needs", "game-list"),
    MORE("Real-time strategy", [ROWS(RTS)]),
    MORE("City builders, sims and tycoons", [ROWS(CITY)]),
    MORE("Turn-based and 4X strategy", [ROWS(TBS)]),
    MORE("RPGs and dungeon crawlers", [ROWS(RPG)]),
    MORE("Shooters and immersive sims", [ROWS(FPS)]),
    BOX("care", "What we tested, and what we did not", [
        P("All 28 games and Pinball installed without errors in our virtual machine, and the import windows opened. "
          "We have **not** imported real game files, played any of the games that run through Wine, or signed in to Steam. Expect some "
          "games to need a second try."),
        P("If a Wine game shows a black or odd picture, start it from the Command Prompt with this in front, to turn off the "
          "full-screen scaler:"),
        CMD("PANELESS_GAMESCOPE=0 paneless-game aoe2"),
    ]),
])

# ------------------------------------------------------------------------------------------------ 7
section("7", "limits", "Limits", "Differences and untested parts", [
    H3("How it differs from the real Windows 2000", "differences"),
    UL([
        "**It is Linux underneath.** Drive letters, `C:\\WINNT` and similar paths are only for show. Administrator work asks for your "
        "password.",
        "**Task Manager, Services and Event Viewer** show the Windows 2000 name of whatever does the job here. For example, `spoolsv.exe` is "
        "the Linux printing service. The entries are real, and so are Stop and End Process.",
        "**Administrators are asked for their password** before programs are installed, users changed or disks formatted. Windows 2000 never asked.",
        "**Some programs are look-alikes or restyled.** Internet Explorer is Firefox and Outlook Express is Thunderbird. Explorer, "
        "WordPad and many tools were rebuilt to match the originals.",
        "**Setup's advanced pages look modern.** The normal pages match Windows 2000; disk encryption and own partitions use Ubuntu's installer.",
        "**Wi-Fi:** the windows for wireless networks follow those of Windows 2000 Service Pack 4. The list of networks to choose from and the Bluetooth "
        "windows are our own design, made from Windows 2000 parts: the original had none.",
        "**Some items are only for show.** Directory Services Restore Mode in the F8 menu starts normally. `chkdsk` only reads.",
        "**Linux programs you install later** appear in the Start menu too.",
    ]),
    H3("Known faults in build " + BUILD, "faults"),
    UL([
        "**Office:** the New window lists LibreOffice's templates and designs: Office 2000's own are not ours to include. A grey setting or command is one "
        "that LibreOffice does not have. The menus inside a chart in Word are Excel's. After Merge Documents in Word, Undo does not go back behind the merge: save first. Help > What's This? is grey.",
        "**Colour schemes:** all of Windows 2000's schemes are there and can be changed. Internet Explorer, Outlook Express, Word, Excel and PowerPoint follow after you start them again.",
        "**Sharing folders:** checked between test computers only, not with a real Windows PC. Nothing is shared until you share something.",
        "**Log off and shut down:** Notepad and similar programs ask before unsaved text is lost. Not every program does, so save your work first.",
        "**Try-out from the stick:** the first Windows program or `.bat` file needs about 1.3 GB of memory. Install first if you want to use those.",
        "**Internet Explorer:** plain text boxes, buttons and lists on web pages look like Windows 2000, check boxes, sliders and date fields too. Fields for a month or a week are plain text boxes.",
        "**Backup:** in releases 6 to 22 the report of a backup could overwrite one of your own files. Make backups with release 23 or newer.",
        "**MS-DOS programs:** small programs were tested, large old games were not.",
        "**Going back from release 24 to 23:** a backup of encrypted files made with release 24 cannot be read by release 23. If you chose to restart later, Windows Update in release 23 "
        "calls the update cancelled; it is still installed at the next start.",
        "**Recording in Windows programs:** a Windows program that lists recording devices also shows \"Monitor of\" your sound card. It records what the computer plays.",
        "**Drive C:** shows EXT4 as its file system, because that is what it is.",
        "**Second monitor:** the page for several monitors and the choice of sound output were checked in test computers only, not with a real monitor.",
        "**Company networks:** wireless networks with user names or certificates (802.1X) were checked with a test access point only. "
        "The same settings for a cable were not tried.",
        "**Network:** a Wi-Fi network that hides its name is added with a right-click on the list, Add. The settings and certificates of an OpenVPN connection come from its .ovpn file and cannot be changed in its Properties.",
        "**Discs:** Windows Media Player shows the films on a home-made DVD as single files, without the disc's menus. "
        "Copy-protected DVDs do not play.",
        "**Left out:** Discord is not included any more: install it yourself, or use it in Internet Explorer.",
        "**Windows programs:** two installers can run at the same time, which Windows 2000 refuses. Programs that need a driver of their own do not run.",
        "**Updates of Wine** (the part that runs Windows programs) wait until we have rebuilt its Windows 2000 look. Old Outlook Express mail folders (`.dbx`) cannot be imported.",
        "**Games:** a few show a general icon until you import your files. The Heroes III map editor in **Game Engines** tells you which files are missing.",
    ]),
    H3("Not yet tested on a real Pixelbook", "untested"),
    P("Everything that is special about the Pixelbook:"),
    UL([
        "Speakers: loudness, clarity and whether the protection works. Headphone switching and microphones.",
        "Whether Ubuntu's kernel includes the Pixelbook's sound driver and the charge control.",
        "Touch, pen pressure and side button. Touchpad feel.",
        "Tablet mode: direction of rotation, and whether the folded keys stay silent.",
        "Suspend and waking up, by menu and by lid.",
        "Every special key, screen brightness and the keyboard light.",
        "Battery life, speed and heat.",
        "Sharpness of every window on the 2400 × 1600 screen. We checked it only in a virtual machine.",
        "The internal disk. Our notes assume a fast NVMe disk. "
        "[Google told one reporter](https://www.aboutchromebooks.com/news/pixelbook-emmc-or-ssd-storage) that Core i5 models have slower "
        "eMMC storage, although [Google's own page](https://support.google.com/pixelbook/answer/7504948?hl=en) says NVMe for all. "
        "The installer should handle both.",
    ]),
    H3("Not tested anywhere", "untested-any"),
    UL([
        "UTM on a Mac.",
        "Disk encryption, installing next to another system, and Secure Boot. Leave Secure Boot off.",
        "Real game files, and playing the Wine and Steam games.",
        "Most Windows programs. 7-Zip, Notepad++, PuTTY, IrfanView and VLC were installed, used and removed in a test computer; everything else was tested "
        "with small programs that we made ourselves.",
        "Signing in to Gmail or Steam: that needs your own accounts. Printing on a real printer, and network folders on a real Windows PC.",
    ]),
])

# ------------------------------------------------------------------------------------------------ 8
section("8", "programs", "Programs", "Programs, mail and updates", [
    H3("Windows programs", "wine"),
    P("Double-click a `.exe` or `.msi` file, as in Windows. The first one takes a moment while Windows prepares itself. Installed programs appear in "
      "**Start > Programs** and in **Control Panel > Add/Remove Programs**, where you also remove them. 32-bit and 64-bit programs can work, except those with "
      "copy protection or their own drivers."),
    P("**Older programs:** if one refuses to run because of the Windows version, right-click it, choose **Properties > Compatibility** and pick Windows 95, 98 or "
      "NT 4.0. MS-DOS programs run too, in the Command Prompt or in a window of their own."),
    P("**Visual Basic and MFC programs:** the files that programs written in Visual Basic 5 and 6 and Visual C++ 6 expect are included. "
      "Scripts (`.vbs` and `.js`) run when you double-click them, so open only those you trust."),
    H3("Linux programs", "linux-apps"),
    P("Double-click a `.deb`, AppImage, Flatpak or Snap file. A Setup window opens and asks for your password. Add/Remove Programs lists these too."),
    H3("Word, Excel and PowerPoint", "office"),
    P("They are in **Start > Programs** and are LibreOffice with the look of Office 2000. They open and save `.doc`, `.xls` and `.ppt`."),
    P("Your own templates: save a document as a template in your template folder (**Tools > Options > File Locations** in Word shows where it is). It then "
      "appears under **File > New**. A folder that you make there becomes a tab of its own."),
    H3("Mail with Gmail", "mail"),
    STEPS("mail", [
        "Open **Outlook Express**. The Internet Connection Wizard asks for your name and your address.",
        "For a Gmail address, Google's own sign-in page opens in a window. Type your password only there, never in a window of the wizard.",
        "Allow access. Your folders appear after the first download.",
    ]),
    H3("Windows Update", "updates"),
    P("**Start > Windows Update** shows the real updates of Xubuntu and installs them. The Windows 2000 look is put back by itself after every update."),
    H3("A newer version of this Windows 2000, without installing again", "rollup"),
    P("Improvements come as one file, for example `Windows2000-Update-24.deb`. It works on every older version. Your documents, programs, accounts, passwords and "
      "settings stay, and you don't need the USB stick."),
    P("Update 8 also takes off Discord and the Snap packages that nothing here uses, about 1 GB. If you installed a Snap yourself, all Snaps stay. "
      "The other small programs that are missing from the new image stay on your computer until you remove them in Add/Remove Programs."),
    STEPS("rollup", [
        "Copy the file to the desktop, or open the stick it is on in My Computer. Plug in the charger and close your programs.",
        "Double-click the file. If **Windows 2000 Update Setup** opens first, click **Next**, then **Install**. Type your password when you are asked.",
        "In the wizard, for example **Windows 2000 Service Pack 8**, click **Next**, leave **Archive Files** selected and click **Next** again. It takes one to three minutes.",
        "Click **Finish**. The computer restarts. Coming from release 23 or older, the start screen then says **Please wait while Windows updates your files...** for a few minutes, "
        "and the computer restarts once more by itself. Leave the charger plugged in.",
    ]),
    P("If the power fails meanwhile, start the computer again: Setup finishes its work before you can log on. To remove the update, use **Control Panel > Add/Remove "
      "Programs**. The latest update can be removed if **Archive Files** was selected."),
    P("Security updates still come through Windows Update. This file does not replace them."),
    P("**Service packs in Windows Update:** a newer version that has been published also appears there as a service pack, under Critical Updates and Service Packs. You can always open the file yourself instead."),
])

# ------------------------------------------------------------------------------------------------ 9
section("9", "extras", "Extras", "Windows 2000 features that are off at first", [
    P("As in Windows 2000, these do nothing until you turn them on. All of them were tested in virtual machines only."),
    H3("Hibernate", "hibernate"),
    P("The laptop saves everything that is open to the disk and turns itself off. **Not yet tried on a real Pixelbook**, so save your work before the first try."),
    STEPS("hibernate", [
        "Open **Control Panel > Power Options > Hibernate**, tick **Enable hibernate support** and click **Apply**. It takes about half a minute and as much disk space as the laptop has memory.",
        "Save your work and close your programs. Choose **Start > Shut Down > Hibernate**.",
        "Press the power button. You see \"Resuming Windows...\" and then **Computer Locked**.",
    ]),
    P("If it starts normally instead, or something does not work after waking, untick the box. Hibernating asks for no password; waking up does. While a second user is logged on, Windows uses standby instead, also when you close a lid that is set to Hibernate. **In a virtual machine** with some virtual USB controllers Windows says that it cannot hibernate and stays on. If a real laptop ever stops there, hold the power button for 10 seconds; the disk is not harmed. If the battery is taken out or runs empty while the laptop is waking up, what was open is lost, but the disk is not harmed."),
    H3("Encrypted files", "efs"),
    STEPS("efs", [
        "Right-click a folder and choose **Properties > Advanced**. Tick **Encrypt contents to secure data** and click **OK** twice.",
        "The first time, Windows makes a recovery certificate. **Save it on a USB stick and remember its password.**",
    ]),
    BOX("stop", "Lost password and lost certificate", [P("Then the encrypted files are gone for good. Nobody can bring them back.")]),
    P("Your files open by themselves after you log on; other users get \"Access is denied.\". Copies on a USB stick are not encrypted. An update cannot be removed while something is encrypted. "
      "With automatic logon, the key lies on the same disk and protects little."),
    H3("Files on two computers", "briefcase"),
    P("**Briefcase:** right-click the desktop and choose **New > Briefcase**. Drag files into it, move it to a USB stick and work on them elsewhere. Back home, choose **Briefcase > Update All**."),
    P("**Offline Files:** right-click a file or folder of another computer in My Network Places and choose **Make Available Offline**. It opens without the network too. "
      "Back at the network, click the small computer beside the clock, or use **Start > Programs > Accessories > Synchronize**. If both sides were changed, Windows asks which one to keep. The copies are not encrypted."),
    H3("Japanese, Chinese and Korean", "ime"),
    STEPS("ime", [
        "Open **Control Panel > Regional Options > Input Locales** and click **Add**. Choose the language and click **OK** twice.",
        "**EN** appears beside the clock. Click it, or press Left Alt+Shift, to change the language.",
        "Japanese: type the sound, press Space to choose and Enter to take it. Chinese: type the sound, then a number. Korean: Right Alt changes between Korean and English.",
        "Log off and on once after adding the first one.",
    ]),
    H3("Rules for logging on", "logon-rules"),
    UL([
        "**Ctrl+Alt+Del before logon:** Control Panel > Users and Passwords > Advanced. On the Pixelbook press Ctrl+Alt+Backspace, or tap the box.",
        "**Password rules, lockout, a message before logon:** Administrative Tools > Local Security Policy.",
        "**A whole template at once:** in Local Security Policy, right-click Security Settings and choose **Import Policy**. `setup security` puts every setting back.",
        "**Disk space for each user:** My Computer, right-click C:, Properties > Quota.",
    ]),
    P("Locked out? Wait until the time has passed, or restart. As a last way in, press F8 at the start, choose **Safe Mode with Command Prompt**, log on there with your name and password (the lock does not count there), and type this:"),
    CMD("python3 -I /usr/local/lib/paneless/security/acctpolicy.py off"),
    H3("Fax, telephone and dial-up", "fax"),
    P("These need a USB fax modem and a telephone line. Tried with simulated modems only."),
    STEPS("fax", [
        "Plug in the modem. Open **Control Panel > Phone and Modem Options**, enter the country and area code, then **Modems > Add**.",
        "Open **Control Panel > Fax**, fill in **User Information** and choose **Advanced Options > Add a Fax Printer**.",
        "Send with **Start > Programs > Accessories > Communications > Fax > Send Cover Page Fax**, or print to **Fax** from any program.",
    ]),
    P("Receiving is off, as in Windows 2000: turn it on in **Fax Service Management > Devices > Properties > Enable receive**. **Phone Dialer** is in the same menu. "
      "A dial-up connection is made with **Network and Dial-up Connections > Make New Connection**."),
    H3("Joining a company domain", "domain"),
    STEPS("domain", [
        "The network has to use the domain's own DNS server (TCP/IP Properties), and the clock has to be about right.",
        "**My Computer > Properties > Network Identification > Properties**, choose **Domain**, type its name and click **OK**. **Network ID** is the wizard for the same thing.",
        "Type this computer's administrator password, then a domain account that may join computers. Restart after \"Welcome to the ... domain.\"",
        "In Log On to Windows click **Options >>** and choose the domain or \"(this computer)\". Your own account keeps working, always.",
    ]),
    P("To leave, choose **Workgroup** in the same window. Tried with a Samba domain controller only, not with a real Windows server. Most group policies and roaming profiles are not applied."),
    H3("NetMeeting and the camera", "netmeeting"),
    STEPS("netmeeting", [
        "**Start > Programs > Accessories > Communications > NetMeeting**. Fill in your name and go through the Audio Tuning Wizard. A headset avoids echo.",
        "Type the other computer's name or address and press Enter. The other side clicks **Accept**.",
        "The four buttons at the bottom are Share Program, Chat, Whiteboard and Transfer Files. The button under the picture sends your camera.",
    ]),
    P("It works between computers on one network. Over the Internet the other computer has to be reachable, for example through a VPN. Sound and picture are not encrypted. "
      "**Tools > Remote Desktop Sharing** lets you use this computer from another one, with a password of its own; it is off until you turn it on."),
    P("**Camera alone:** Control Panel > **Scanners and Cameras**, double-click the camera. The Pixelbook's own camera, microphone and speakers have not been tried with either program yet."),
    H3("Calling this computer over the Internet", "incoming"),
    STEPS("incoming", [
        "**Network and Dial-up Connections > Make New Connection > Accept incoming connections**, then **Allow virtual private connections**.",
        "Click **IPSec Settings** and type a preshared key of at least 20 characters. Tick the users who may call and type their logon passwords.",
        "Your router has to pass UDP 500 and 4500 to this computer. The caller chooses L2TP and types the key, the user name and the password.",
    ]),
    P("One caller at a time. Under **Networking > TCP/IP** you decide whether callers reach only this computer or your whole network. To switch it off, delete the icon **Incoming Connections**. "
      "Tried between two test computers only, not with a real Windows PC or telephone."),
    P("**VPN to somewhere else:** the same wizard, **Connect to a private network through the Internet**, offers PPTP, OpenVPN and WireGuard. "
      "**Hotspot:** open the Properties of the connection to the Internet, choose **Sharing**, and pick the wireless connection as the local network."),
    H3("Uninterruptible power supply", "ups"),
    P("Open **Control Panel > Power Options > UPS** and click **Select**. Choose the maker, the model and the port (USB for a USB cable), then click **Finish** and **Apply**. Checked with a simulated UPS only."),
])

# ------------------------------------------------------------------------------------------- sources
SOURCES = [
    ("MrChromebox: Supported devices", MCB + "/supported-devices.html"),
    ("MrChromebox: Getting started", MCB + "/getting-started.html"),
    ("MrChromebox: Firmware types", MCB + "/firmware/types.html"),
    ("MrChromebox: Developer mode", MCB + "/boot-modes/developer.html"),
    ("MrChromebox: Recovery mode", MCB + "/boot-modes/recovery.html"),
    ("MrChromebox: Firmware write protect", MCB + "/firmware/wp/"),
    ("MrChromebox: Disabling write protect", MCB + "/firmware/wp/disabling.html"),
    ("MrChromebox: Firmware Utility Script", MCB + "/fwscript.html"),
    ("MrChromebox: Flashing firmware", MCB + "/firmware/flashing-firmware.html"),
    ("MrChromebox: Booting your OS", MCB + "/firmware/booting.html"),
    ("MrChromebox: Known issues", MCB + "/known-issues.html"),
    ("MrChromebox: FAQ", MCB + "/faq.html"),
    ("MrChromebox: Reverting to stock", MCB + "/reverting/"),
    ("iFixit: Pixelbook back panel and battery", "https://www.ifixit.com/Guide/Google+Pixelbook+Battery+(Back+Panel)+Replacement/103036"),
    ("Google: Auto-update end dates", "https://support.google.com/chrome/a/answer/6220366?hl=en"),
    ("Google: Pixelbook specifications", "https://support.google.com/pixelbook/answer/7504948?hl=en"),
    ("Gentoo wiki: Google Pixelbook (2017)", "https://wiki.gentoo.org/wiki/Google_Pixelbook_(2017)"),
    ("About Chromebooks: Pixelbook storage", "https://www.aboutchromebooks.com/news/pixelbook-emmc-or-ssd-storage"),
    ("Chrultrabook: Installing Linux", "https://docs.chrultrabook.com/docs/installing/installing-linux.html"),
    ("Ubuntu: Create a bootable USB stick", "https://ubuntu.com/desktop/docs/en/latest/how-to/create-a-bootable-usb-stick/"),
    ("balenaEtcher", "https://etcher.io/"),
    ("Rufus", "https://rufus.ie/en/"),
    ("Rufus FAQ (ISO and DD modes)", "https://github.com/pbatard/rufus/wiki/FAQ"),
    ("Microsoft: Get-FileHash", "https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/get-filehash"),
    ("macOS shasum", "https://ss64.com/mac/shasum.html"),
    ("lsblk manual", "https://man7.org/linux/man-pages/man8/lsblk.8.html"),
    ("cmp manual", "https://man7.org/linux/man-pages/man1/cmp.1.html"),
    ("UTM", "https://getutm.app/"),
    ("UTM: Installing on macOS", "https://docs.getutm.app/installation/macos/"),
    ("UTM: System settings", "https://docs.getutm.app/settings-qemu/system/"),
    ("UTM: QEMU settings", "https://docs.getutm.app/settings-qemu/qemu/"),
    ("UTM: Display settings", "https://docs.getutm.app/settings-qemu/devices/display/"),
    ("UTM: Drive settings", "https://docs.getutm.app/settings-qemu/drive/drive/"),
    ("UTM: Ubuntu guide", "https://docs.getutm.app/guides/ubuntu/"),
    ("UTM 5.0.9 release and source code", "https://github.com/utmapp/UTM/releases/tag/v5.0.9-2"),
]
