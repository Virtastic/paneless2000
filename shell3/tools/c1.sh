W=/usr/share/paneless/drive-c/WINNT/ro; rm -rf $W; mkdir -p $W; mount -t tmpfs -o ro ro $W     # a folder nobody can write to
mkdir -p /mnt/usb /tmp/dstate; echo usbdev > /tmp/dstate/D
mount -t tmpfs usbdev /mnt/usb && mkdir -p /mnt/usb/docs && echo "a file on D" > /mnt/usb/docs/a.txt
export PANELESS_DRIVE_STATE=/tmp/dstate; cd ~; rm -rf sub x1.txt b2.txt; python3 /tmp/fd/tools/cmdtest.py /tmp/t/c1.txt
