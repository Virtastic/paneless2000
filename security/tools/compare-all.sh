#!/bin/bash
# regenerate screenshots/compare-*.png from the latest screenshots
cd "$(dirname "$0")/../screenshots" || exit 1
V=${V:-/tmp/paneless-scratch/venv/bin/python}
C() { "$V" -I ../tools/compare.py "$@"; }
C tm-0.png ../refs/win2k-taskmgr-applications.png compare-taskmgr-applications.png
C tm-1.png ../refs/win2k-taskmgr-processes.png compare-taskmgr-processes.png
C tm-2.png ../refs/win2k-taskmgr-performance.png compare-taskmgr-performance.png
C security-dialog.png ../refs/win2k-windows-security.png compare-windows-security.png
C lock-locked.png ../refs/win2k-computer-locked.png compare-computer-locked.png
C lock-unlock.png ../refs/win2k-unlock-computer.png compare-unlock-computer.png
C lock-error.png ../refs/win2k-logon-message-box.png compare-unlock-failed-message.png
C changepw.png ../refs/winxp-windows-security-layout-confirmation.jpg compare-change-password.png --label "no Win2K Change Password capture found; XP Windows Security shown (see SOURCES.md)"
C changepw-done.png ../refs/win2k-logon-message-box.png compare-changepw-message.png --label "real Win2K msgina message box (Logon Message)"
C security-logoff.png ../refs/win2k-log-off-windows.png compare-log-off-windows.png
