<!-- written by guide/tools/make-docs.py: change guide/tools/content.py instead -->

# 9. Windows 2000 features that are off at first

As in Windows 2000, these do nothing until you turn them on. All of them were tested in virtual machines only.

<a id="hibernate"></a>

## Hibernate

The laptop saves everything that is open to the disk and turns itself off. **Not yet tried on a real Pixelbook**, so save your work before the first try.

1. Open **Control Panel > Power Options > Hibernate**, tick **Enable hibernate support** and click **Apply**. It takes about half a minute and as much disk space as the laptop has memory.
2. Save your work and close your programs. Choose **Start > Shut Down > Hibernate**.
3. Press the power button. You see "Resuming Windows..." and then **Computer Locked**.

If it starts normally instead, or something does not work after waking, untick the box. Hibernating asks for no password; waking up does. While a second user is logged on, Windows uses standby instead, and a lid that is set to Hibernate only locks. **Leave it off in a virtual machine:** with some virtual USB controllers it stops at "Hibernating..." and never turns off. Then only a restart helps, and unsaved work is lost. If a real laptop ever stops there, hold the power button for 10 seconds; the disk is not harmed. If the battery is taken out or runs empty while the laptop is waking up, what was open is lost, but the disk is not harmed.

<a id="efs"></a>

## Encrypted files

1. Right-click a folder and choose **Properties > Advanced**. Tick **Encrypt contents to secure data** and click **OK** twice.
2. The first time, Windows makes a recovery certificate. **Save it on a USB stick and remember its password.**

> [!CAUTION]
> **Lost password and lost certificate**
>
> Then the encrypted files are gone for good. Nobody can bring them back.

Your files open by themselves after you log on; other users get "Access is denied.". Copies on a USB stick are not encrypted. An update cannot be removed while something is encrypted. With automatic logon, the key lies on the same disk and protects little.

<a id="briefcase"></a>

## Files on two computers

**Briefcase:** right-click the desktop and choose **New > Briefcase**. Drag files into it, move it to a USB stick and work on them elsewhere. Back home, choose **Briefcase > Update All**.

**Offline Files:** right-click a file or folder of another computer in My Network Places and choose **Make Available Offline**. It opens without the network too. Back at the network, click the small computer beside the clock, or use **Start > Programs > Accessories > Synchronize**. If both sides were changed, Windows asks which one to keep. The copies are not encrypted.

<a id="ime"></a>

## Japanese, Chinese and Korean

1. Open **Control Panel > Regional Options > Input Locales** and click **Add**. Choose the language and click **OK** twice.
2. **EN** appears beside the clock. Click it, or press Left Alt+Shift, to change the language.
3. Japanese: type the sound, press Space to choose and Enter to take it. Chinese: type the sound, then a number. Korean: Right Alt changes between Korean and English.
4. Log off and on once after adding the first one.

<a id="logon-rules"></a>

## Rules for logging on

- **Ctrl+Alt+Del before logon:** Control Panel > Users and Passwords > Advanced. On the Pixelbook press Ctrl+Alt+Backspace, or tap the box.
- **Password rules, lockout, a message before logon:** Administrative Tools > Local Security Policy.
- **A whole template at once:** in Local Security Policy, right-click Security Settings and choose **Import Policy**. `setup security` puts every setting back.
- **Disk space for each user:** My Computer, right-click C:, Properties > Quota.

Locked out? Wait until the time has passed, or restart. As a last way in, press F8 at the start, choose **Safe Mode with Command Prompt**, log on there with your name and password (the lock does not count there), and type this:

```bash
python3 -I /usr/local/lib/ment2k/security/acctpolicy.py off
```

<a id="fax"></a>

## Fax, telephone and dial-up

These need a USB fax modem and a telephone line. Tried with simulated modems only.

1. Plug in the modem. Open **Control Panel > Phone and Modem Options**, enter the country and area code, then **Modems > Add**.
2. Open **Control Panel > Fax**, fill in **User Information** and choose **Advanced Options > Add a Fax Printer**.
3. Send with **Start > Programs > Accessories > Communications > Fax > Send Cover Page Fax**, or print to **Fax** from any program.

Receiving is off, as in Windows 2000: turn it on in **Fax Service Management > Devices > Properties > Enable receive**. **Phone Dialer** is in the same menu. A dial-up connection is made with **Network and Dial-up Connections > Make New Connection**.

<a id="domain"></a>

## Joining a company domain

1. The network has to use the domain's own DNS server (TCP/IP Properties), and the clock has to be about right.
2. **My Computer > Properties > Network Identification > Properties**, choose **Domain**, type its name and click **OK**. **Network ID** is the wizard for the same thing.
3. Type this computer's administrator password, then a domain account that may join computers. Restart after "Welcome to the ... domain."
4. In Log On to Windows click **Options >>** and choose the domain or "(this computer)". Your own account keeps working, always.

To leave, choose **Workgroup** in the same window. Tried with a Samba domain controller only, not with a real Windows server. Most group policies and roaming profiles are not applied.

<a id="netmeeting"></a>

## NetMeeting and the camera

1. **Start > Programs > Accessories > Communications > NetMeeting**. Fill in your name and go through the Audio Tuning Wizard. A headset avoids echo.
2. Type the other computer's name or address and press Enter. The other side clicks **Accept**.
3. The four buttons at the bottom are Share Program, Chat, Whiteboard and Transfer Files. The button under the picture sends your camera.

It works between computers on one network. Over the Internet the other computer has to be reachable, for example through a VPN. Sound and picture are not encrypted. **Tools > Remote Desktop Sharing** lets you use this computer from another one, with a password of its own; it is off until you turn it on.

**Camera alone:** Control Panel > **Scanners and Cameras**, double-click the camera. The Pixelbook's own camera, microphone and speakers have not been tried with either program yet.

<a id="incoming"></a>

## Calling this computer over the Internet

1. **Network and Dial-up Connections > Make New Connection > Accept incoming connections**, then **Allow virtual private connections**.
2. Click **IPSec Settings** and type a preshared key of at least 20 characters. Tick the users who may call and type their logon passwords.
3. Your router has to pass UDP 500 and 4500 to this computer. The caller chooses L2TP and types the key, the user name and the password.

One caller at a time. Under **Networking > TCP/IP** you decide whether callers reach only this computer or your whole network. To switch it off, delete the icon **Incoming Connections**. Tried between two test computers only, not with a real Windows PC or telephone.

**VPN to somewhere else:** the same wizard, **Connect to a private network through the Internet**, offers PPTP, OpenVPN and WireGuard. **Hotspot:** open the Properties of the connection to the Internet, choose **Sharing**, and pick the wireless connection as the local network.

<a id="ups"></a>

## Uninterruptible power supply

Open **Control Panel > Power Options > UPS** and click **Select**. Choose the maker, the model and the port (USB for a USB cable), then click **Finish** and **Apply**. Checked with a simulated UPS only.

---

[← Programs, mail and updates](programs.md) · [All pages](README.md)
