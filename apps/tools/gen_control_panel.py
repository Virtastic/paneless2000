#!/usr/bin/env python3
"""Generate the Windows 2000 Control Panel / Administrative Tools launcher folders.

usage: python3 -I gen_control_panel.py <rootfs dir>

Writes, under <rootfs>/usr/share/paneless/:
  Control Panel/*.desktop             the 22 applets of a clean Win2K Pro SP4 Control Panel,
                                      exact names, original icons (reference: GUIdebook
                                      "Settings menu (Control Panel)" screenshot, 22 object(s))
  Control Panel/.allsettings.desktop  Xfce's own Settings Manager; a dot file, so it is hidden
                                      like Win2K (Ctrl+H in Thunar shows it)
  Control Panel/.paneless-folder.json   machine-readable folder description for the Explorer
                                      replacement (web-view pane text, links, status bar, items)
  Administrative Tools/...            same, for the tools that exist on this system

Thunar 4.20 shows a trusted .desktop file by its Name= and Icon= and sorts by that name, so
the file names only need to be unique. Every command exists in the Xubuntu 26.04
minimal/standard squashfs or is shipped by PANELESS (paneless-cpl, paneless-control-panel).
"""
import json, os, sys

ROOT = sys.argv[1]
BASE = '/usr/share/paneless'
CP = os.path.join(ROOT, BASE.lstrip('/'), 'Control Panel')
AT = os.path.join(ROOT, BASE.lstrip('/'), 'Administrative Tools')


def sheet(title, icon, cmd):
    return 'paneless-cpl sheet --title "%s" --icon %s -- %s' % (title, icon, cmd)


# file, Name (exact Win2K applet name), Win2K description (web-view pane / tooltip), Icon, Exec
CONTROL_PANEL = [
    ('access', 'Accessibility Options', 'Customizes accessibility features for your computer',
     'preferences-desktop-accessibility',
     sheet('Accessibility Options', 'preferences-desktop-accessibility', 'xfce4-accessibility-settings')),
    ('hdwwiz', 'Add/Remove Hardware', 'Installs, removes, and troubleshoots hardware',
     'paneless-hdwwiz', 'paneless-cpl devmgr'),
    ('appwiz', 'Add/Remove Programs', 'Installs and removes programs and Windows components',
     'system-software-install', 'synaptic-pkexec'),
    ('admintools', 'Administrative Tools', 'Configures administrative settings for your computer',
     'applications-administration', 'paneless-control-panel "%s/Administrative Tools"' % BASE),
    ('timedate', 'Date/Time', 'Sets the date, time, and time zone for your computer',
     'preferences-system-time', 'time-admin'),
    ('desk', 'Display', 'Customizes your desktop display and screen saver',
     'preferences-desktop-display', 'paneless-cpl display'),
    ('folders', 'Folder Options', 'Customizes the display of files and folders, changes file associations, '
     'and makes network files available offline', 'paneless-folder-options', 'paneless-folderoptions'),
    ('fonts', 'Fonts', 'Displays and manages fonts on your computer',
     'preferences-desktop-font', 'gnome-font-viewer'),
    ('fax', 'Fax', 'Changes your personal Fax options', 'paneless-fax', 'paneless-cpl2 fax'),
    ('joy', 'Game Controllers', 'Adds, removes, and configures game controller hardware such as joysticks and gamepads',
     'input-gaming', 'paneless-cpl joy'),
    ('inetcpl', 'Internet Options', 'Configures your Internet display and connections settings',
     'paneless-inetcpl', 'paneless-inetcpl'),
    ('keyboard', 'Keyboard', 'Customizes your keyboard settings, such as the cursor blink rate and the '
     'character repeat rate.', 'input-keyboard',
     'paneless-cpl keyboard'),
    ('mouse', 'Mouse', 'Customizes your mouse settings, such as the button configuration, double-click '
     'speed, mouse pointers, and motion speed.', 'input-mouse',
     'paneless-cpl mouse'),
    ('ncpa', 'Network and Dial-up Connections', 'Connects to other computers, networks, and the Internet',
     'paneless-ncpa-folder', 'nm-connection-editor'),
    ('telephon', 'Phone and Modem Options', 'Configures your telephone dialing rules and modem properties',
     'phone', 'paneless-cpl telephon'),
    ('powercfg', 'Power Options', 'Configures energy-saving settings for your computer',
     'preferences-system-power',
     sheet('Power Options Properties', 'preferences-system-power', 'xfce4-power-manager-settings')),
    ('printers', 'Printers', 'Adds, removes, and configures local and network printers',
     'paneless-printers', 'system-config-printer'),
    ('intl', 'Regional Options', 'Customizes settings for display of languages, numbers, times, and dates',
     'preferences-desktop-locale', 'gnome-language-selector'),
    ('sticpl', 'Scanners and Cameras', 'Configures installed scanners and cameras',
     'paneless-scanners', 'simple-scan'),
    ('schedtasks', 'Scheduled Tasks', 'Schedules computer tasks to run automatically',
     'paneless-schedtasks', 'paneless-cpl schedtasks'),
    ('mmsys', 'Sounds and Multimedia', 'Assigns sounds to events and configures sound devices',
     'paneless-sounds', 'paneless-cpl sounds'),
    ('sysdm', 'System', 'Provides system information and changes environment settings',
     'paneless-sysdm', 'paneless-cpl system'),
    ('users', 'Users and Passwords', 'Manages users and passwords for this computer',
     'system-users', 'users-admin'),
]
HIDDEN = [
    ('.allsettings', 'All Settings', 'Shows every Xfce settings dialog in one window.',
     'preferences-system', 'xfce4-settings-manager'),
]

ADMIN_TOOLS = [
    ('compmgmt', 'Computer Management', 'Manages disks and provides access to other tools to manage local '
     'and remote computers.', 'org.gnome.DiskUtility', 'paneless-cpl compmgmt'),
    ('eventvwr', 'Event Viewer', 'Displays monitoring and troubleshooting messages from Windows and other '
     'programs.', 'paneless-eventvwr', 'paneless-cpl eventvwr'),
    ('perfmon', 'Performance', 'Displays graphs of system performance and configures data logs and alerts.',
     'paneless-perfmon', 'paneless-cpl perfmon'),
    ('services', 'Services', 'Starts and stops services.', 'paneless-services', 'paneless-cpl services'),
]

FOLDERS = {
    CP: {
        'title': 'Control Panel',
        'icon': 'preferences-system',
        'description': 'Use the settings in Control Panel to personalize your computer.',
        'hint': 'Select an item to view its description.',
        'links': [
            # exec = PANELESS tool (everyday/), fallback_exec = stock Xubuntu program
            {'text': 'Windows Update', 'exec': 'paneless-windowsupdate', 'fallback_exec': 'update-manager'},
            {'text': 'Windows 2000 Support', 'exec': 'paneless-help', 'fallback_exec': 'yelp'},
        ],
        'items': CONTROL_PANEL, 'hidden': HIDDEN,
    },
    AT: {
        'title': 'Administrative Tools',
        'icon': 'applications-administration',
        'description': '',
        'hint': 'Select an item to view its description.',
        'links': [],
        'items': ADMIN_TOOLS, 'hidden': [],
    },
}


def write_desktop(d, fn, name, comment, icon, exe):
    p = os.path.join(d, fn + '.desktop')
    with open(p, 'w') as fh:
        fh.write('[Desktop Entry]\nVersion=1.0\nType=Application\n'
                 f'Name={name}\nComment={comment}\nIcon={icon}\nExec={exe}\n'
                 'Terminal=false\nStartupNotify=true\n')
    os.chmod(p, 0o755)


for d, spec in FOLDERS.items():
    os.makedirs(d, exist_ok=True)
    for f in os.listdir(d):
        if f.endswith('.desktop') or f == '.paneless-folder.json':
            os.remove(os.path.join(d, f))
    for item in spec['items'] + spec['hidden']:
        write_desktop(d, *item)
    items = sorted(spec['items'], key=lambda i: i[1].lower())
    meta = {
        'schema': 'paneless-folder/1',
        'path': os.path.join(BASE, os.path.basename(d)),
        'title': spec['title'],                       # window title + address bar text
        'address': spec['title'],
        'icon': spec['icon'],                         # 16px in title/address bar, 32px banner
        'view': 'large-icons',
        'sort': 'name',
        'webview': {                                  # Win2K left pane ("Web view")
            'title': spec['title'],
            'description': spec['description'],
            'hint': spec['hint'],                     # replaced by "<b>Name</b><br>Comment" on selection
            'links': spec['links'],
        },
        'statusbar': '{count} object(s)',
        'statusbar_selected': '{comment}',
        'items': [{'file': fn + '.desktop', 'name': name, 'description': comment, 'icon': icon, 'exec': exe}
                  for fn, name, comment, icon, exe in items],
        'hidden_items': [{'file': fn + '.desktop', 'name': name, 'description': comment, 'icon': icon,
                          'exec': exe} for fn, name, comment, icon, exe in spec['hidden']],
    }
    with open(os.path.join(d, '.paneless-folder.json'), 'w') as fh:
        json.dump(meta, fh, indent=2, ensure_ascii=False)
        fh.write('\n')
    print(d, len(spec['items']), 'items +', len(spec['hidden']), 'hidden')
