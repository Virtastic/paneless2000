"""imports the windows of NetMeeting. NMTREE: folder with the package w2k; TREE: the project (both only outside of the test machine)"""
import os, sys
sys.dont_write_bytecode = True
assert os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY")
R = os.environ.get("TREE")
if R:
    os.environ.update(PANELESS_CPL2_LIB=R+"/cpl2/rootfs/usr/lib/paneless/cpl2", PANELESS_CPL2_SHARE=os.environ["CPLSHARE"], PANELESS_ACC_SHARE=R+"/accessories2/rootfs/usr/share/paneless-accessories",
        PANELESS_NM_SHARE=R+"/qa/round22/netmeeting/rootfs/appsnew/rootfs/usr/share/paneless/netmeeting", PANELESS_CPL=R+"/apps/rootfs/usr/local/bin/paneless-cpl")
    sys.path[:0] = [R+"/cpl2/rootfs/usr/lib/python3/dist-packages", R+"/cpl2/rootfs/usr/lib/paneless/cpl2"]
os.environ["GDK_BACKEND"] = "x11"
sys.path.insert(0, os.environ.get("NMTREE", "/usr/lib/paneless-accessories"))
import gi; gi.require_version("Gtk", "3.0"); gi.require_version("Gdk", "3.0")
import w2k.nm; sys.modules["nm"] = w2k.nm
