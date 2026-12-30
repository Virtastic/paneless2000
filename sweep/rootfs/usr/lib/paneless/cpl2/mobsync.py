"""Items to Synchronize (mobsync.exe): the window belongs to offline/syncmgr.py, in the program that keeps the offline files."""
import subprocess


def Synchronize(*_):
    subprocess.Popen(['/usr/local/bin/paneless-mobsync'], stdin=subprocess.DEVNULL, start_new_session=True)
