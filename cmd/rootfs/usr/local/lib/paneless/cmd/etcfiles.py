"""C:\\WINNT\\system32\\drivers\\etc: hosts, networks, protocol, services and lmhosts are files of the system, and an administrator's password
saves them (paneless-cmdtools-helper).  For the programs that save text: Notepad, EDIT, EDLIN."""
import json
import os
import subprocess

FILES = {'/etc/hosts': 'hosts', '/etc/networks': 'networks', '/etc/protocols': 'protocol', '/etc/services': 'services', '/etc/samba/lmhosts': 'lmhosts',
         '/usr/bin/drivers/etc/lmhosts': 'lmhosts'}
HELPER = '/usr/local/libexec/paneless-cmdtools-helper'


def name(path):
    """the helper's word for a file of this folder, or None"""
    return FILES.get(os.path.realpath(path)) if os.path.exists(HELPER) else None


def save(path, data):
    """data: bytes. True: saved; False: the question was closed or it did not work (nothing has changed). Waits for the password"""
    n = name(path)
    try:
        text = data.decode('utf-8', 'surrogateescape').removeprefix('\ufeff')
        return bool(n) and subprocess.run(['pkexec', '--disable-internal-agent', HELPER, 'etc'], input=json.dumps({'file': n, 'text': text}).encode(),
                                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
    except OSError:
        return False
