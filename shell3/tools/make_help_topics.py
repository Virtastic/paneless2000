#!/usr/bin/env python3
"""make_help_topics.py OUT: writes the shell3 topics of Windows Help (own wording, only things that exist in this system)."""
import os, re, sys
OUT = sys.argv[1]
CSS = '<link rel="stylesheet" href="w2khelp.css">'
def b(t): return re.sub(r'\*([^*]+)\*', r'<b>\1</b>', t)
def steps(*s): return '<ol>' + '\n'.join('<li>%s</li>' % b(x) for x in s) + '</ol>\n'
def notes(*s): return '<h2>Notes</h2>\n<ul class="note">' + '\n'.join('<li>%s</li>' % b(x) for x in s) + '</ul>\n'
def h(t): return '<h2>%s</h2>\n' % t
def p(t): return '<p>%s</p>\n' % b(t)
def table(rows): return '<table class="keys">\n' + '\n'.join('<tr><td><b>%s</b></td><td>%s</td></tr>' % (a, b(c)) for a, c in rows) + '\n</table>\n'
def rel(f): return '<p class="related"><a href="%s">Related Topics</a></p>\n' % f
def topic(fn, title, keys, *body):
    with open(os.path.join(OUT, fn), 'w', encoding='utf-8') as f:
        f.write('<html><head><meta charset="utf-8"><title>%s</title><meta name="keywords" content="%s">%s</head><body>\n<h1>%s</h1>\n%s</body></html>\n'
                % (title, keys, CSS, title, ''.join(body)))
PRN = 'Click *Start*, point to *Settings*, and then click *Printers*.'
CP = 'Click *Start*, point to *Settings*, and then click *Control Panel*.'
SYS = 'Click *Start*, point to *Programs*, point to *Accessories*, point to *System Tools*, and then click *%s*.'
CAD = 'Press CTRL+ALT+DEL. On the Pixelbook, press CTRL+ALT+BACKSPACE.'

# ---- Printing
topic('printer-add.htm', 'Installing a printer', 'printers, installing;Add Printer;printing;default printer',
      p('Connect the printer to the computer or to your network, and turn it on. Many network and USB printers then appear in the *Printers* folder by themselves.'),
      h('To add a printer yourself'), steps(PRN, 'Double-click *Add Printer*, and then follow the instructions on the screen.'),
      h('To choose the printer that programs use first'), steps(PRN, 'Right-click the printer, and then click *Set as Default Printer*.'),
      notes('The default printer has a check mark on its icon.', 'To see details of a printer, click it once. Its status and the number of waiting documents appear at the left side of the folder.'), rel('printjobs.htm'))
topic('printjobs.htm', 'Checking or canceling print jobs', 'printing, canceling;print queue;documents, waiting to print;pausing a printer',
      h('To see the documents that are waiting'), steps(PRN, 'Double-click the printer.'),
      h('To cancel everything that is waiting'), steps(PRN, 'Right-click the printer, and then click *Cancel All Documents*.'),
      h('To stop printing for a while'), steps(PRN, 'Right-click the printer, and then click *Pause Printing*. To continue, click *Pause Printing* again.'),
      notes('If nothing prints, check that the printer is turned on, has paper, and that *Pause Printing* and *Use Printer Offline* have no check mark.'), rel('printer-add.htm'))
# ---- Troubleshooting and Maintenance
topic('notresponding.htm', 'Closing a program that is not responding', 'troubleshooting;programs, not responding;Task Manager;End Task',
      steps('Press CTRL+SHIFT+ESC to open *Windows Task Manager*.', 'On the *Applications* tab, click the program.', 'Click *End Task*.'),
      notes('You lose any changes that you did not save in that program.', 'You can also right-click an empty part of the taskbar, and then click *Task Manager*.',
            'The *Performance* tab shows how busy the processor is and how much memory is in use.'), rel('diskspace.htm'))
topic('diskspace.htm', 'Freeing space on your hard disk', 'disk space;Disk Cleanup;Recycle Bin, emptying;temporary files',
      h('To use Disk Cleanup'), steps(SYS % 'Disk Cleanup', 'Select the check boxes of the files you want to remove, and then click *OK*.'),
      h('Other ways to make room'), '<ul><li>%s</li><li>%s</li><li>%s</li></ul>\n' % (
          b('Right-click *Recycle Bin* on the desktop, and then click *Empty Recycle Bin*.'), b('Remove programs you no longer use with *Add/Remove Programs* in Control Panel.'),
          b('Search for large files: in <a href="search.htm">Search</a>, click *Search Options*, select *Size*, and type a number.')),
      notes('To see how much space is left, open *My Computer* and click the drive.'), rel('backup.htm'))
topic('backup.htm', 'Backing up and restoring files', 'backup;restoring files;Backup Wizard;files, protecting',
      h('To back up your files'), steps(SYS % 'Backup', 'Click *Backup Wizard*, and then follow the instructions. Store the backup on another disk, such as a USB drive.'),
      h('To get files back'), steps(SYS % 'Backup', 'Click *Restore Wizard*, choose the backup, and then select the files you want.'),
      notes('Files that you delete in My Computer stay in *Recycle Bin* until you empty it. To get one back, open *Recycle Bin*, right-click the file, and then click *Restore*.'), rel('diskspace.htm'))
topic('safemode.htm', 'Starting in safe mode', 'safe mode;starting the computer, problems;F8;Last Known Good Configuration;troubleshooting, startup',
      p('If Windows does not start as it should, use the startup menu. After a start that failed, the menu appears by itself.'),
      h('To choose how Windows starts'), steps('Restart the computer.', 'As soon as the maker\'s logo is gone, press ESC once.', 'Press F8, use the arrow keys to select an option, and then press ENTER.'),
      table([('Safe Mode', 'Starts with a simple repair menu.'), ('Safe Mode with Networking', 'Starts with text only, with network access.'),
             ('Safe Mode with Command Prompt', 'Starts at a command prompt for advanced users.'), ('Last Known Good Configuration', 'Starts normally with the earlier settings.')]),
      notes('On the Pixelbook, F8 is the *Mute* key while the computer starts.', 'Press ESC only once. If you see a line that begins with *grub*, turn the computer off and on again.'), rel('notresponding.htm'))
# ---- Networking
topic('wireless.htm', 'Connecting to a wireless network', 'wireless networks;Wi-Fi;network key;networks, connecting to',
      steps('Double-click the network icon in the notification area of the taskbar.', 'In *Connect to Wireless Network*, click the network you want.',
            'Type the *Network key*, if the network has one, and then click *Connect*.'),
      notes('The key is stored, so next time Windows connects by itself.', 'If your network does not appear because it hides its name, right-click the list, click *Add*, and then type the name.',
            'A red X on the icon means that the computer is not connected.'), rel('connections.htm'))
topic('connections.htm', 'Viewing your network connections', 'network connections;connection status;IP address;Local Area Connection;networks, troubleshooting',
      h('To see whether a connection works'), steps('Click *Start*, point to *Settings*, and then click *Network and Dial-up Connections*.', 'Double-click the connection. *Status* shows how long it has been connected, its speed, and the data sent and received.'),
      h('To see your IP address'), steps('In the *Status* dialog box, click the *Support* tab.'),
      p('Or open *Command Prompt* and type *ipconfig*.'),
      notes('To check the way to another computer, type *ping* and its name at the command prompt, for example *ping example.com*.'), rel('wireless.htm'))
topic('netplaces.htm', 'Using files on other computers', 'My Network Places;shared folders',
      h('To open a shared folder'), steps('Double-click *My Network Places* on the desktop.', 'Open the computer, and then open the folder you want. Type your user name and password for that computer if you are asked.'),
      p('If you know the name, type it in the Address bar of any folder window, for example <b>\\\\server\\documents</b>.'),
      notes('If you do not see the computer, type its IP address instead of its name, for example <b>\\\\192.168.0.10</b>.', 'The other computer must be turned on and must share the folder.'), rel('connections.htm'))
# ---- Accessibility
topic('access.htm', 'Making the computer easier to use', 'accessibility;StickyKeys;FilterKeys;MouseKeys;SoundSentry;High Contrast',
      steps(CP, 'Double-click *Accessibility Options*, and then choose what you need:'),
      table([('StickyKeys', 'Press SHIFT, CTRL, or ALT and the next key one after the other instead of together.'), ('FilterKeys', 'Ignores brief or repeated keystrokes.'),
             ('SoundSentry', 'Shows a visual sign when the computer makes a sound.'), ('High Contrast', 'Uses colors that are easier to read.'), ('MouseKeys', 'Moves the pointer with the numeric keypad.')]),
      notes('To make the pointer larger or slower, open *Mouse* in Control Panel.'), rel('accesstools.htm'))
topic('accesstools.htm', 'Magnifier, Narrator, and On-Screen Keyboard', 'Magnifier;Narrator;On-Screen Keyboard;Utility Manager;accessibility tools',
      steps('Click *Start*, point to *Programs*, point to *Accessories*, point to *Accessibility*, and then click a tool.'),
      table([('Magnifier', 'Shows an enlarged part of the screen in a window.'), ('Narrator', 'Reads aloud what is on the screen.'), ('On-Screen Keyboard', 'Shows a keyboard that you use with the mouse, a pen, or your finger.'),
             ('Utility Manager', 'Starts and stops Magnifier and Narrator.')]),
      notes('To open *Utility Manager* from the keyboard, press Windows logo key+U (Search+U on the Pixelbook).'), rel('access.htm'))
# ---- Mobile Users
topic('battery.htm', 'Making the battery last longer', 'battery, saving power;power schemes;Power Options;screen brightness',
      '<ul><li>%s</li><li>%s</li><li>%s</li></ul>\n' % (b('Turn down the brightness of the screen with the brightness keys. The screen uses more power than any other part.'),
          b('Put the computer on <a href="standby.htm">standby</a> when you stop working.'), b('Close programs and Web pages that you do not use.')),
      h('To choose when the screen and the computer turn off'), steps(CP, 'Double-click *Power Options*.', 'On the *Power Schemes* tab, choose the times for *Plugged in* and *Running on batteries*, and then click *OK*.'),
      notes('Rest the mouse pointer on the battery icon in the notification area to see how much power is left.'), rel('standby.htm'))
topic('standby.htm', 'Putting the computer on standby', 'standby;sleep;lid, closing;turning off the computer',
      p('On standby, the computer uses very little power, and your programs stay open.'),
      h('To put the computer on standby'), steps('Click *Start*, and then click *Shut Down*.', 'Click *Stand by* in the list, and then click *OK*.'),
      p('On a portable computer, you can also close the lid.'),
      h('To wake it'), p('Open the lid, press a key, or press the power button.'),
      notes('Save your work first. If the battery runs out on standby, unsaved changes are lost.', 'To change what closing the lid does, open *Power Options* in Control Panel, and then click the *Advanced* tab.'), rel('battery.htm'))
topic('tablet.htm', 'Using the Pixelbook as a tablet', 'tablet;touch screen;pen;screen rotation;Pixelbook, folding',
      p('Fold the screen all the way back. The keyboard and the touchpad turn off, the on-screen keyboard is ready to use, and the picture turns when you turn the computer.'),
      table([('Tap', 'Click.'), ('Press and hold', 'Right-click.'), ('Pen', 'Point, click, draw, and write as with a mouse.')]),
      notes('To keep the picture from turning, click *Screen Rotation Lock* on the Start menu.', 'Unfold the computer to use the keyboard again.'), rel('accesstools.htm'))
# ---- Security
topic('lock.htm', 'Locking your computer', 'locking the computer;Lock Computer;security;Windows Security dialog box',
      p('Lock the computer when you leave it, so that nobody else can use it. Your programs keep running.'),
      steps(CAD, 'Click *Lock Computer*.'), h('To unlock it'), steps(CAD, 'Type your password, and then click *OK*.'), rel('password.htm'))
topic('password.htm', 'Changing your password', 'passwords, changing;Change Password;security, passwords',
      steps(CAD, 'Click *Change Password*.', 'Type your old password once and the new password twice, and then click *OK*.'),
      notes('Use at least eight characters, and mix words, numbers, and signs. A few unrelated words are easy to remember and hard to guess.', 'Passwords distinguish between capital and small letters. Check that CAPS LOCK is off.',
            'Windows asks for this password before it installs programs. Type it only if you started the installation yourself.'), rel('lock.htm'))
topic('users.htm', 'Adding and removing users', 'users, adding;Users and Passwords;accounts;administrators',
      p('Give each person a user name, so that everyone has a separate desktop and My Documents folder.'),
      steps(CP, 'Double-click *Users and Passwords*.', 'Click *Add*, and then follow the instructions. To take a user away, click the name, and then click *Remove*.'),
      notes('Only administrators can add users and install programs. Give other people a standard or restricted account.'), rel('password.htm'))
# ---- Control Panel
def run(t, c): return '<a href="run:%s">%s</a>' % (c, t)
topic('cpltools.htm', 'Control Panel tools', 'Control Panel, tools;settings, changing',
      p('Click a name to open the tool.'),
      '<table class="keys">\n' + '\n'.join('<tr><td>%s</td><td>%s</td></tr>' % (run(a, c), d) for a, c, d in (
          ('Accessibility Options', 'paneless-cpl2%20access', 'Makes the keyboard, sound, display, and mouse easier to use.'), ('Add/Remove Hardware', 'paneless-cpl2%20hdwwiz', 'Finds new devices and solves problems with them.'),
          ('Add/Remove Programs', 'paneless-cpl2%20appwiz', 'Installs and removes programs.'), ('Date/Time', 'paneless-cpl2%20timedate', 'Sets the clock and the time zone.'),
          ('Display', 'paneless-cpl2%20display', 'Changes the background, screen saver, colors, and screen size.'), ('Folder Options', 'paneless-folderoptions', 'Changes how folders look and which program opens a file.'),
          ('Internet Options', 'paneless-inetcpl', 'Sets the home page and clears the history.'), ('Keyboard', 'paneless-cpl%20keyboard', 'Sets the repeat rate, cursor blinking, and input locales.'),
          ('Mouse', 'paneless-cpl2%20mouse', 'Sets the buttons, pointers, and speed.'), ('Network and Dial-up Connections', 'paneless-ncpa', 'Shows and changes your connections.'),
          ('Power Options', 'paneless-cpl2%20power', 'Saves energy.'), ('Printers', 'paneless-cpl2%20printers', 'Adds and manages printers.'), ('Regional Options', 'paneless-cpl2%20intl', 'Sets number, currency, time, and date formats.'),
          ('Sounds and Multimedia', 'paneless-cpl%20sounds', 'Assigns sounds to events and chooses sound devices.'), ('System', 'paneless-cpl%20system', 'Shows what is in the computer.'),
          ('Users and Passwords', 'paneless-cpl2%20users', 'Manages the people who use the computer.'))) + '\n</table>\n', rel('controlpanel.htm'))
# ---- Glossary
G = [('active window', 'The window you are working in. Its title bar has a different color from the others.'), ('administrator', 'A user who may change the whole computer: install programs, add users, and change settings for everyone.'),
     ('clipboard', 'The place where Windows keeps what you cut or copy until you paste it.'), ('default printer', 'The printer that programs use unless you choose another one.'),
     ('desktop', 'The screen behind all windows, with icons such as My Computer and Recycle Bin.'), ('dialog box', 'A window in which you answer a question or choose settings.'),
     ('driver', 'Software that lets Windows work with a device, such as a printer.'), ('file name extension', 'The letters after the last period of a file name, such as .txt. They show the type of the file.'),
     ('icon', 'A small picture that stands for a program, file, or folder.'), ('IP address', 'The number of a computer on a network, such as 192.168.0.10.'), ('network key', 'The password of a wireless network.'),
     ('notification area', 'The right end of the taskbar, with the clock and small icons.'), ('path', 'The way to a file: drive, folders, and name, such as C:\\My Folder\\letter.txt.'),
     ('print queue', 'The list of documents that wait for a printer.'), ('Recycle Bin', 'The place for deleted files. They stay there until you empty it.'), ('scheduled task', 'A program that Windows starts by itself at a time you choose.'),
     ('shortcut', 'A link to a program or file. If you delete a shortcut, the original stays.'), ('standby', 'A state in which the computer uses very little power and your programs stay open.'),
     ('taskbar', 'The bar with the Start button and a button for each open window.'), ('wildcard character', 'A sign that stands for other characters in a search: * for any number, ? for exactly one.')]
topic('glossary.htm', 'Glossary', 'glossary;terms;words, meaning of', ''.join('<p><b>%s</b><br>%s</p>\n' % g for g in G))
# ---- Reference
topic('shortcuts.htm', 'Windows keyboard shortcuts', 'keyboard shortcuts, list;shortcut keys;CTRL+C;ALT+TAB',
      h('In most programs'), table([('CTRL+C', 'Copy'), ('CTRL+X', 'Cut'), ('CTRL+V', 'Paste'), ('CTRL+Z', 'Undo'), ('CTRL+A', 'Select everything'), ('CTRL+S', 'Save'), ('CTRL+O', 'Open'), ('CTRL+P', 'Print'), ('F1', 'Help'), ('F10 or ALT', 'Go to the menu bar'), ('SHIFT+F10', 'Open the shortcut menu')]),
      h('Windows and the taskbar'), table([('ALT+TAB', 'Switch to another window'), ('ALT+F4', 'Close the window or quit the program'), ('ALT+SPACEBAR', 'Open the system menu of the window'), ('CTRL+ESC', 'Open the Start menu'), ('CTRL+SHIFT+ESC', 'Open Task Manager'), ('PRINT SCREEN', 'Copy a picture of the screen'), ('ALT+PRINT SCREEN', 'Copy a picture of the active window')]),
      h('In folders and on the desktop'), table([('F2', 'Rename'), ('F3', 'Search'), ('F5', 'Refresh'), ('BACKSPACE', 'Go up one level'), ('DELETE', 'Move to Recycle Bin'), ('SHIFT+DELETE', 'Delete at once'), ('ALT+ENTER', 'Show properties')]),
      p('For the Windows logo key and the special keys of the Pixelbook, see <a href="keyboard.htm">Using the keyboard on your Pixelbook</a>.'), rel('keyboard.htm'))
topic('commands.htm', 'Command Prompt commands', 'Command Prompt;commands, list;cmd;dir;ipconfig;copy',
      p('To open Command Prompt, click *Start*, point to *Programs*, point to *Accessories*, and then click *Command Prompt*.'),
      table([('cd', 'Shows or changes the current folder. To change the drive too, type *cd /d*.'), ('cls', 'Clears the window.'), ('copy', 'Copies files.'), ('del', 'Deletes files. They do not go to Recycle Bin.'), ('dir', 'Lists the files in a folder.'),
             ('exit', 'Closes the window.'), ('find', 'Finds text in files.'), ('ipconfig', 'Shows your IP address.'), ('md, rd', 'Makes or removes a folder.'), ('move', 'Moves files.'), ('ping', 'Checks the connection to another computer.'), ('ren', 'Renames files.'), ('tree', 'Shows the folders of a drive.'), ('type', 'Shows the text in a file.')]),
      notes('To see all commands, type *help*. For help with one command, type its name and /?, for example *copy /?*.', 'Put names that contain spaces in quotation marks: *cd "My Documents"*.'), rel('runcommands.htm'))
topic('runcommands.htm', 'Programs you can start with Run', 'Run command;programs, starting;regedit;winver;msinfo32',
      p('Click *Start*, click *Run*, type a name, and then click *OK*.'),
      table([('calc', 'Calculator'), ('charmap', 'Character Map'), ('cleanmgr', 'Disk Cleanup'), ('cmd', 'Command Prompt'), ('control', 'Control Panel'), ('devmgmt.msc', 'Device Manager'), ('eventvwr', 'Event Viewer'), ('explorer', 'Windows Explorer'), ('magnify', 'Magnifier'),
             ('msinfo32', 'System Information'), ('mspaint', 'Paint'), ('notepad', 'Notepad'), ('ntbackup', 'Backup'), ('regedit', 'Registry Editor'), ('services.msc', 'Services'), ('taskmgr', 'Task Manager'), ('winver', 'About Windows')]),
      p('You can also type a folder, such as <b>C:\\WINNT</b>, or a Web address.'), rel('commands.htm'))
