# MENT2K common dialogs (Windows 2000 comdlg32 look-alikes): Open, Save As, Browse for Folder,
# Print, Page Setup. Shared by the GTK3 module helper (ment2k-filedlg) and the
# xdg-desktop-portal backend (ment2k-portal).
#
# The shell namespace (My Documents, My Computer, Local Disk (C:), drive letters, display names),
# the Win2K list view and the folder tree come from the explorer workstream
# (/usr/lib/ment2k-explorer), so names and icons are identical to Windows Explorer.
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(os.path.dirname(HERE), 'res')
EXPLORER_LIB = os.environ.get('MENT2K_EXPLORER_LIB', '/usr/lib/ment2k-explorer')
if EXPLORER_LIB not in sys.path:
    sys.path.insert(0, EXPLORER_LIB)
