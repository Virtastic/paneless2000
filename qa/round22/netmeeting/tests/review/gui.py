"""imports the windows of NetMeeting. NMTREE: folder with the package w2k; TREE: the project (both only outside of the test machine)"""
import os, sys
sys.dont_write_bytecode = True
assert os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY")
R = os.environ.get("TREE")
if R:
    os.environ.update(MENT2K_CPL2_LIB=R+"/cpl2/rootfs/usr/lib/ment2k/cpl2", MENT2K_CPL2_SHARE=os.environ["CPLSHARE"], MENT2K_ACC_SHARE=R+"/accessories2/rootfs/usr/share/ment2k-accessories",
        MENT2K_NM_SHARE=R+"/qa/round22/netmeeting/rootfs/appsnew/rootfs/usr/share/ment2k/netmeeting", MENT2K_CPL=R+"/apps/rootfs/usr/local/bin/ment2k-cpl")
    sys.path[:0] = [R+"/cpl2/rootfs/usr/lib/python3/dist-packages", R+"/cpl2/rootfs/usr/lib/ment2k/cpl2"]
os.environ["GDK_BACKEND"] = "x11"
sys.path.insert(0, os.environ.get("NMTREE", "/usr/lib/ment2k-accessories"))
import gi; gi.require_version("Gtk", "3.0"); gi.require_version("Gdk", "3.0")
import w2k.nm; sys.modules["nm"] = w2k.nm
