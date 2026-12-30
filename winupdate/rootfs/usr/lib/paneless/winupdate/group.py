# PANELESS Windows Update - turns hundreds of packages into a few dozen understandable entries.
# Packages are grouped by source package and then by the part of the system they belong to. The real
# package names, versions and changelogs stay available in each entry's details.
import re


class Update:
    """One line of the list. kind: apt | snap | flatpak | firmware | oe | svcpack"""
    def __init__(self, id, kind, title, desc, category, size=0, items=(), selected=False, restart=False):
        self.id, self.kind, self.title, self.desc, self.category = id, kind, title, desc, category
        self.size, self.items, self.selected, self.restart = size, list(items), selected, restart
        self.security = False
        self.exclusive = False              # a service pack: installed separately from all other updates
        self.first = []                     # "Read this first"
        self.needs, self.drops = [], []     # new packages / removed packages (names)
        self.eula = ''                      # licence text that must be accepted first
        self.note = ''
        self.reads = []                     # (package, arch, old, new, source, [packages]) for "Read more..."
        self.sources = []


# (key, what it is called, what it does, category when it is not a security update, restart, sources)
FAMILIES = [
    ('kernel', 'Windows 2000 Kernel', 'the core of the operating system and its built-in device drivers', 'windows', True,
     r'linux|linux-meta.*|linux-signed.*|linux-restricted.*|linux-hwe.*|linux-oem.*|linux-base'),
    ('firmware', 'Device Firmware Files', 'the firmware files that wireless, graphics, audio and other devices load when they start', 'driver', True,
     r'linux-firmware.*|firmware-.*|intel-microcode|amd64-microcode|sof-.*|wireless-regdb'),
    ('ie', 'Internet Explorer', 'the program you use to browse the Web', 'windows', False, r'firefox.*'),
    ('oe', 'Outlook Express', 'the program you use for e-mail and news', 'windows', False, r'thunderbird.*'),
    ('office', 'Microsoft Office', 'Word, Excel, PowerPoint and the parts they share', 'windows', False,
     r'libreoffice.*|libvisio|libcdr|libmspub|libwp[dgs]|libetonyek|libfreehand|libpagemaker|libodfgen|librevenge|hunspell.*|mythes.*|hyphen.*'),
    ('web', 'Web Browser Control', 'the component that programs use to show Web pages and HTML mail', 'windows', False, r'webkit2gtk|wpewebkit|libwpe|yelp.*'),
    ('display', 'Display Adapter Drivers', 'the display drivers, OpenGL and the window display system', 'driver', True,
     r'mesa|libdrm|libva.*|vulkan-loader|intel-media-driver.*|intel-vaapi-driver.*|xorg-server.*|xwayland|xserver-xorg-video-.*|libglvnd|libepoxy|libx(?!ml|slt|fce|kbcommon|s-).*|xorg|xcb.*|pixman|spirv.*|intel-gmmlib|nvidia.*'),
    ('sound', 'Sound Card Drivers', 'the sound drivers and the Windows sound system', 'driver', False, r'alsa-.*|pipewire.*|wireplumber|pulseaudio.*|rtkit|libpulse.*|pavucontrol'),
    ('bt', 'Bluetooth Drivers', 'the drivers and services for Bluetooth devices', 'driver', False, r'bluez.*|blueman'),
    ('input', 'Keyboard, Mouse and Pen Drivers', 'the drivers for keyboards, touchpads, touch screens and pens', 'driver', False,
     r'libinput|xserver-xorg-input-.*|libwacom|libevdev|xkeyboard-config|libxkbcommon|keyd'),
    ('camera', 'Digital Camera and Scanner Drivers', 'the drivers for digital cameras and scanners', 'driver', False, r'libgphoto2|gphoto2|sane-.*|libcamera|v4l-utils|v4l2loopback|simple-scan'),
    ('printer', 'Printers and Printing', 'the print spooler and the printer drivers', 'driver', False, r'cups.*|hplip|libcupsfilters|libppd|ghostscript|foomatic.*|splix|gutenprint|ipp-usb|system-config-printer|braille.*'),
    ('hw', 'System Hardware Support', 'the programs that manage firmware, temperature and other hardware of this computer', 'driver', False,
     r'fwupd.*|flashrom|dmidecode|thermald|tlp.*|ubuntu-drivers-common|libsmbios|tpm.*|usbutils|pciutils|hwdata|upower|iio-sensor-proxy|power-profiles-daemon|sg3-utils|libusb.*|modemmanager|usb-modeswitch.*'),
    ('time', 'Windows 2000 Time Zones', 'the time zone and daylight saving time rules', 'windows', False, r'tzdata.*'),
    ('crypto', 'Windows 2000 Cryptographic Services', 'the components that encrypt information and check certificates and digital signatures', 'windows', False,
     r'openssl|gnutls.*|nss|nspr|libgcrypt.*|libgpg-error|gnupg2|gpgme.*|krb5|cyrus-sasl2|ca-certificates|libssh2?|openssh|python-cryptography|libauthen-sasl-perl|p11-kit|libtasn1.*|nettle|libsodium|libksba|gnome-keyring|libsecret|gcr.*|openldap|libtirpc|lasso|libassuan'),
    ('logon', 'Windows 2000 Logon and User Accounts', 'the components that log you on and check administrator rights', 'windows', False,
     r'pam|shadow|policykit.*|polkit.*|sudo|rust-sudo-rs|accountsservice|lightdm.*|libpwquality|cracklib2|light-locker|adduser|passwd'),
    ('sharing', 'File and Printer Sharing', 'the components that connect to shared folders on other computers', 'windows', False, r'samba|cifs-utils|gvfs|talloc|tdb|tevent|ldb|libnfs|nfs-utils|wsdd|sshfs.*'),
    ('net', 'Windows 2000 Networking', 'the components that connect this computer to networks and the Internet', 'windows', False,
     r'network-manager.*|curl|libsoup.*|nghttp[23]|ngtcp2|wget2?|bind9.*|dnsmasq|avahi|openvpn|netplan\.io|net-snmp|libpcap|rsync|librabbitmq|python-urllib3|requests|python-oauthlib|pyjwt|wpa|iptables|nftables|iproute2|iputils|ppp|libproxy|glib-networking|c-ares|libpsl|libidn.*|rtmpdump|ethtool|tcpdump|inetutils|netcat.*|isc-dhcp|ufw|libevent|libmnl|libndp|libnma|transmission|hexchat|python-certifi|python-httplib2|httpcore|httpx'),
    ('media', 'Windows Media Components', 'the components that play and record sound and video', 'windows', False,
     r'gst.*|ffmpeg|aom|dav1d|lame|speex.*|libsndfile|x26[45]|libvpx|opus.*|flac|libvorbis|libogg|svt-av1|rav1e|libmad|mpg123|twolame|libtheora|rhythmbox|parole|libdvd.*|libbluray|soundtouch|libsamplerate|libcanberra|taglib|libmatroska|libebml|libass|zvbi|openal-soft|openh264|sdl.*|libsdl.*'),
    ('imaging', 'Windows 2000 Graphics Components', 'the components that open and display pictures and documents', 'windows', False,
     r'tiff|libpng.*|jpeg-xl|libheif|libde265|openjpeg2|libgd2|librsvg.*|pillow|glycin|libcaca|djvulibre|poppler.*|libwebp|libjpeg.*|giflib|cairo.*|gdk-pixbuf.*|imagemagick|lcms2|libexif|exiv2|gimp.*|gegl|babl|openexr|imath|ristretto|atril|libspectre|tumbler|libavif|jbig2dec|graphite2|libraw'),
    ('text', 'Windows 2000 Fonts and Text Services', 'the components that display text and let you type other languages', 'windows', False,
     r'freetype|pango.*|harfbuzz|fontconfig|icu|libeot|ibus.*|fcitx.*|im-config|fribidi|fonts-.*|gucharmap|enchant.*|aspell.*|libdatrie|libthai|language-.*'),
    ('ui', 'Windows 2000 User Interface', 'the components that draw windows, menus and buttons', 'windows', False,
     r'gtk.*|gtk\+.*|libadwaita.*|glib2\.0|xdg-.*|xfce.*|xfconf|libxfce.*|thunar.*|garcon|exo|mate-.*|marco|gnome-.*|gsettings.*|dconf|at-spi.*|libnotify|notify.*|adwaita.*|xubuntu.*|vte.*|gobject-introspection|pygobject|gjs|mozjs.*|colord.*|libwnck.*|desktop-.*|shared-mime-info|atkmm.*|gtkmm.*|glibmm.*|qt.*|kf.*|libhandy.*|mutter'),
    ('disk', 'Disk Management and File Systems', 'the components that manage disks, partitions and removable media', 'windows', False,
     r'udisks2|parted|libblockdev|e2fsprogs|zfs-linux|ntfs-3g|dosfstools|btrfs-.*|xfsprogs|exfat.*|lvm2|mdadm|cryptsetup|gparted|fuse.*|bolt|multipath.*|open-iscsi|smartmontools|nvme.*|f2fs.*|libatasmart|squashfs.*|libisoburn|libburn|libisofs|xfburn|thin-.*'),
    ('zip', 'Compressed Folders', 'the components that open and make compressed files', 'windows', False,
     r'bzip2|xz-utils|zlib|zlib-ng|zip|unzip|libarchive|brotli|libzstd|zstd|tar|cpio|lz4|lzo2|gzip|p7zip|7zip|engrampa|file-roller|lzip|unrar.*'),
    ('data', 'Microsoft Data Access and XML Components', 'the components that programs use to store data and read XML', 'windows', False,
     r'sqlite3|libxml2|libxslt|expat|protobuf.*|pcre2?3?|libyaml|json-.*|jansson|yajl|db5\.3|gdbm|lmdb|jq|popt|slang2|readline.*|ncurses|raptor2|rasqal|redland|tinyxml.*|pugixml|mysql.*|mariadb.*|postgresql.*|libical.*'),
    ('script', 'Windows Script', 'the script engines that many programs and system tools use', 'windows', False,
     r'python(?!-apt).*|perl|lib.*-perl|setuptools|wheel|pip|ruby.*|lua.*|tcl.*|tk8.*|guile.*|gawk|mawk|nodejs|cython|distro-info|numpy|six'),
    ('installer', 'Windows Installer and Windows Update', 'the components that install, update and remove programs', 'windows', False,
     r'apt.*|dpkg|debconf|packagekit|python-apt|snapd|software-properties|ubuntu-.*|unattended-upgrades|update-.*|distro-info-data|appstream|gdebi|flatpak|ostree|bubblewrap|debianutils|base-passwd|command-not-found|libdebian.*|synaptic|xdelta.*'),
    ('vm', 'Virtual Machine Additions', 'the components used when Windows runs in a virtual machine', 'windows', False, r'spice-.*|open-vm-tools|qemu.*|cloud-.*|virtualbox.*|libvirt.*|hyperv.*|seabios|edk2'),
    ('tools', 'Windows 2000 Command-Line Tools', 'the text editor and other command-line programs', 'windows', False,
     r'vim|nano|binutils|patch|lintian|make.*|gdb|strace|less|man-db|groff|manpages|git|diffutils|findutils|grep|sed|bash.*|time|tree|htop|screen|tmux|ed|bc|file|elfutils|cmake|autoconf|automake.*|libtool|gettext|bison|flex|m4|pkgconf|openjdk.*|java-.*'),
    ('core', 'Windows 2000 System Files', 'the files that every program needs to run', 'windows', True,
     r'glibc|gcc-.*|coreutils|rust-coreutils|systemd.*|util-linux|dbus.*|base-files|acl|attr|audit|libcap.*|libselinux|libsepol|apparmor|libseccomp|init-system-helpers|dracut.*|initramfs-tools|kmod|procps|psmisc|rsyslog|cron|anacron|at|logrotate|grub2.*|shim.*|efi.*|plymouth|console-setup|kbd|lsb.*|sysvinit|hostname|libbsd|libmd|gmp|mpfr.*|llvm.*|z3|boost.*'),
]
_FAM = [(k, t, d, c, r, re.compile('(?:%s)$' % p)) for k, t, d, c, r, p in FAMILIES]
_BY = {f[0]: f for f in _FAM}
# after installing these the computer has to restart before the new version is used
RESTART = re.compile(r'(linux-image-.*|linux-generic.*|libc6|systemd|dbus|dbus-daemon|intel-microcode|linux-firmware.*|xserver-xorg-core|mesa-libgallium|libgl1-mesa-dri|libssl.*)$')
FIRST = {'kernel': -9, 'ie': -8, 'oe': -7, 'core': -6, 'crypto': -5, 'net': -4}


def family(source):
    for f in _FAM:
        if f[5].match(source):
            return f
    return None


def group_apt(info):
    """aptinfo's JSON -> (list of Update, dict of what is not offered now: phased / held / kept)."""
    sources = {}
    aside = {'phased': [], 'held': [], 'kept': []}
    for p in info.get('packages', ()):
        why = 'held' if p.get('held') else 'phased' if p.get('phased') else 'kept' if p.get('kept') else None
        if why:
            aside[why].append(p)
        else:
            sources.setdefault(p['source'], []).append(p)
    buckets = {}
    for src, pk in sources.items():
        sec = any(p['security'] for p in pk)
        f = family(src)
        if f:
            key = f[0]
        else:
            key = 'app:' + src if any(a.get('name') for p in pk for a in p.get('apps', ())) else 'other'
        buckets.setdefault((key, sec), []).append((src, pk))
    new = {n['name']: n['size'] for n in info.get('new', ())}
    out = []
    for (key, sec), group in buckets.items():
        pk = [p for _, ps in group for p in ps]
        if key.startswith('app:'):
            app = next(a['name'] for p in pk for a in p['apps'] if a.get('name'))
            does = (pk[0]['summary'] or 'a program on this computer').rstrip('.')
            what, cat, restart = app[:1].upper() + app[1:], 'windows', False
        elif key == 'other':
            what, does, cat, restart = 'Other Windows 2000 Components', 'components that several programs share', 'windows', False
        else:
            _, what, does, cat, restart, _ = _BY[key]
        restart = restart and any(RESTART.match(p['name']) for p in pk)
        if sec:
            title = 'Security Update for ' + what
            desc = 'Security issues have been identified in %s. You can help protect your computer by installing this update.' % does
        else:
            title = 'Update for ' + what
            desc = 'This update fixes problems and improves reliability in %s. Install it to keep these components up to date.' % does
        if key.startswith('app:'):
            desc = ('Security issues have been identified in %s (%s). You can help protect your computer by installing this update.' if sec
                    else 'This update fixes problems in %s (%s).') % (what, does)
        if key == 'time':
            title = 'Time Zone Update for Windows 2000'; desc = 'This update brings the time zone and daylight saving time rules up to date, so that the clock and calendar stay correct in every region.'
        if restart:
            desc += ' After you install this item, you will have to restart your computer.'
        u = Update('apt:%s:%s' % (key, 'sec' if sec else 'rec'), 'apt', title, desc, 'critical' if sec else cat, sum(p['size'] for p in pk),
                   [(p['name'], p['arch'], p['old'], p['ver'], p['summary']) for p in pk], sec, restart)
        u.security = sec; u.sources = [s for s, _ in group]
        u.needs = sorted({n for p in pk for n in p.get('needs', ())}); u.drops = sorted({n for p in pk for n in p.get('drops', ())})
        u.size += sum(new.get(n, 0) for n in u.needs)
        for s, ps in group:     # one changelog per source package
            best = next((p for p in ps if p['name'] == s), ps[0])
            u.reads.append((best['name'], best['arch'], best['old'], best['ver'], s, [p['name'] for p in ps]))
        out.append(u)
    order = {f[0]: i for i, f in enumerate(_FAM)}
    out.sort(key=lambda u: (FIRST.get(u.id.split(':')[1], order.get(u.id.split(':')[1], 99)), u.title))
    return out, aside


def size_text(n):
    if n >= 1000 * 1048576:
        return '%.2f GB' % (n / 1073741824.0)
    if n >= 1048576 * 0.95:
        return '%.1f MB' % (n / 1048576.0)
    return '%d KB' % max(1, round(n / 1024.0))
