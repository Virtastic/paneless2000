#!/usr/bin/env python3
"""popups/l10n/*.po -> rootfs/usr/share/locale/en_US/LC_MESSAGES/*.mo (same mechanism as branding/tools/build_l10n.py: an
en_US catalog holding only the changed texts). The keyring and SSH prompts are not here: gnome-keyring-daemon and gcr-ssh-agent
never set a gettext domain, so no catalog can reach them; libpaneless-prompt.so rewords those. The .po files are written from the table below."""
import os, subprocess
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRINTER = {                                                 # the window that opens by itself when a print job fails
    'Print Error': 'Printers Folder',
    "There was a problem sending document `%s' (job %d) to the printer.":
        'There was an error found when printing the document "%s" (job %d) to the printer.',
    "There was a problem processing document `%s' (job %d).": 'There was an error found when preparing the document "%s" (job %d).',
    "There was a problem printing document `%s' (job %d): `%s'.":
        'There was an error found when printing the document "%s" (job %d).  %s',
    "The printer called `%s' has been disabled.": 'The printer "%s" has been paused.',
    '_Diagnose': '_Troubleshoot', 'Printer added': 'Printer installed',
    'Document Print Status (%s)': '%s', 'my jobs': 'Printers', 'all jobs': 'Printers', 'my jobs on %s': '%s', 'Job': 'Job ID',
    '1 document queued': '1 document(s) pending', '%d documents queued': '%d document(s) pending', 'No documents queued': '0 document(s) pending',
    'processing / pending:   %d / %d': 'Printing: %d    Waiting: %d',
    'User': 'Owner', 'Document': 'Document Name', 'Time submitted': 'Submitted', 'Processing': 'Printing', 'Pending': 'Spooling',
    'Stopped': 'Error', 'Canceled': 'Deleting', 'Aborted': 'Error', 'Completed': 'Printed', 'Held': 'Paused',
    'Authentication required for printing document `%s\' (job %d)': 'Type your user name and password to print the document "%s" (job %d).',
}
VPN = {'Authenticate VPN': 'Connect Virtual Private Connection', 'You need to authenticate to access the Virtual Private Network “%s”.': 'Type your password to connect to "%s".'}
T = {'gcr': {'_Cancel': 'Cancel', 'Continue': 'OK', '_Continue': 'OK', '_Unlock': 'OK', 'Passwords do not match.': 'The passwords do not match. Please retype them.',
             'Confirm:': 'Confirm password:'},
     'system-config-printer': PRINTER,
     # the windows nm-applet opens when a network or VPN wants its password (network/ has its own windows for connecting by hand)
     'libnma': {'Wi-Fi Network Authentication Required': 'Wireless Network Connection', 'Authentication required by Wi-Fi network': 'Wireless Network Connection',
                'Passwords or encryption keys are required to access the Wi-Fi network “%s”.':
                    'The network "%s" requires a network key. Type the key, and then click Connect.',
                '_Password': 'Network _key:', 'Sho_w password': '_Show network key', 'Sho_w passwords': '_Show password', 'C_onnect': '_Connect', '_Cancel': 'Cancel'},
     'NetworkManager-openvpn': VPN, 'NetworkManager-pptp': VPN,
     'onboard': {'Onboard': 'On-Screen Keyboard'}}   # the title of the keyboard's window and of its questions


# Texts of two programs whose catalogs branding/ already ships: the windows they open by themselves. branding's catalog and these
# lines are joined, so popups/ must be copied after branding/, and this tool run again when branding/l10n/ changes.
JOIN = {
    'xfce4-power-manager': {
        'An application is currently disabling the automatic sleep. Doing this action now may damage the working state of this application.\n'
        'Are you sure you want to hibernate the system?':
            'A program has asked Windows not to go on standby or hibernate. If you continue, you may lose unsaved work in that program.\n\n'
            'Do you want to continue?',
        'None of the screen lock tools ran successfully, the screen will not be locked.': 'This computer could not be locked.',
        'None of the screen lock tools ran successfully, the screen will not be locked.\nDo you still want to continue to suspend the system?':
            'This computer could not be locked. Do you want it to go on standby anyway?'},
    'xfce4-session': {
        'Failed to suspend session': 'The computer could not go on standby.', 'Failed to hibernate session': 'The computer could not hibernate.',
        'Failed to hybrid sleep session': 'The computer could not go on standby.', 'Failed to switch user': 'Windows could not switch to another user.',
        'Shutdown Failed': 'Windows could not shut down', 'Received error while trying to log out': 'Windows could not log you off.',
        'Session Manager Error': 'Windows', 'Session Save Error': 'Windows', 'Unable to save the session': 'Windows could not save your settings.',
        'Saving Session': 'Saving your settings...', 'Try again': 'Retry', 'Continue anyway': 'Ignore',
        'Your session is being saved.  If you do not wish to wait, you may close this window.':
            'Windows is saving your settings.  If you do not want to wait, you may close this window.'},
}


def q(s):
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n') + '"'


for dom, t in {**T, **JOIN}.items():
    po = os.path.join(HERE, 'l10n', dom + '.po')
    with open(po, 'w') as f:
        f.write('# PANELESS: Windows 2000 wording (popups/tools/build_l10n.py)\nmsgid ""\nmsgstr "Content-Type: text/plain; charset=UTF-8\\n"\n')
        for k, v in t.items():
            f.write('\n%smsgid %s\nmsgstr %s\n' % ('#, c-format\n' if '%' in k else '', q(k), q(v)))
    mo = os.path.join(HERE, 'rootfs/usr/share/locale/en_US/LC_MESSAGES', dom + '.mo')
    os.makedirs(os.path.dirname(mo), exist_ok=True)
    if dom in JOIN:
        full = subprocess.run(['msgcat', '--use-first', po, os.path.join(HERE, '../branding/l10n', dom + '.po')], check=True, capture_output=True).stdout
        subprocess.run(['msgfmt', '--check-format', '-o', mo, '-'], input=full, check=True)
        print(dom, len(t), 'joined with branding/l10n')
        continue
    subprocess.run(['msgfmt', '--check-format', '-o', mo, po], check=True)
    print(dom, len(t))
