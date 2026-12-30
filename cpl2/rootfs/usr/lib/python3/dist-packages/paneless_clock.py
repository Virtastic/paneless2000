"""Setting the clock by hand: Date/Time in Control Panel, TIME and DATE in the Command Prompt.

This computer sets its clock from a time server on the Internet, which Windows 2000 Professional did not do by itself. A time set by hand would be
replaced within minutes, so the user is asked which of the two shall count; nothing is turned off without a word. A small correction, and a
change of the time zone, need no question: Internet time goes on and does the rest. While it is off, every change by hand asks whether Windows
shall set the clock again: the way back. (Services > Windows Time and "w32tm -s" are the others.)"""
import subprocess
import time

HELPER = '/usr/local/libexec/paneless-clock-helper'
LITTLE = 120                    # seconds

ON = ('Windows sets the clock of this computer from the Internet, so the time you have typed\nwill be replaced soon.\n\n'
      'Do you want to keep your time and stop setting the clock from the Internet?\n\n'
      'To set it from the Internet again later, change the time here once more.')
OFF = ('Windows does not set the clock of this computer from the Internet at present.\n\n'
       'Do you want Windows to set the clock from the Internet from now on?')


def internet_time():
    """True or False; None: this computer has no time service"""
    try:
        t = subprocess.run(['timedatectl', 'show', '-p', 'CanNTP', '-p', 'NTP'], capture_output=True, text=True, timeout=10, stdin=subprocess.DEVNULL).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    lines = t.split()
    return None if 'CanNTP=no' in lines else 'NTP=yes' in lines


def question(epoch):
    """For the time EPOCH: (text or None, the mode after Yes, after No); without a text the first mode counts"""
    on = internet_time()
    if on is None:
        return None, 'same', 'same'
    if not on:
        return OFF, 'auto', 'hand'
    if abs(epoch - time.time()) <= LITTLE:
        return None, 'auto', 'auto'
    return ON, 'hand', 'auto'


def command(when=None, mode='same', zone=None):
    """WHEN: the date and time that the clock shall show, a datetime without a zone, in ZONE if that is given too"""
    return [HELPER] + (['zone', zone] if zone else []) + \
        (['time', when.strftime('%Y-%m-%d %H:%M:%S'), '%.1f' % time.clock_gettime(time.CLOCK_MONOTONIC), mode] if when else [])
