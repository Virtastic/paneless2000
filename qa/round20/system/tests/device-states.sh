l() { echo "== $1"; asowner "python3 /tmp/devs.py"; }
curl -s http://10.0.2.2:8157/r20/system/devs.py > /tmp/devs.py; chmod 644 /tmp/devs.py; lspci -nnk | grep -v Subsys
l "as it starts"
N=$(dirname $(dirname $(dirname $(realpath /sys/class/net/en*)))); [ -e $N/vendor ] || N=$(dirname $N); echo "network adapter: $N $(basename $(realpath $N/driver))"
A=$(realpath /sys/bus/pci/drivers/snd_hda_intel/0000*|head -n 1); echo "sound: $A"
echo $(basename $A) > /sys/bus/pci/drivers/snd_hda_intel/unbind; l "sound: driver loaded, not on the device (10)"
for m in snd_hda_intel; do modprobe -r $m 2>&1 | tail -n 1; done; [ -d /sys/module/snd_hda_intel ] && echo "still loaded" ; l "sound: driver not loaded (31)"
modprobe snd_hda_intel; sleep 2; l "sound: back"
/usr/local/libexec/paneless-admintools-helper device-disable $A; l "sound disabled here (22)"; /usr/local/libexec/paneless-admintools-helper device-enable $A; sleep 2; l "enabled again"
U=$(for d in /sys/bus/usb/devices/[0-9]*; do [ -e $d/idProduct ] && echo $d; done | head -n 1); echo "usb: $U $(cat $U/product)"; echo 0 > $U/authorized; l "USB device refused by its port (22)"; echo 1 > $U/authorized; sleep 2; l "allowed again"
D=$(for b in /sys/block/sd*; do echo $b; done | head -n 1); echo offline > $D/device/state; l "disk that no longer answers (24)"; echo running > $D/device/state
V=$(basename $N/virtio*); echo $V > /sys/bus/virtio/drivers/virtio_net/unbind; l "network adapter without an interface (10)"; echo $V > /sys/bus/virtio/drivers/virtio_net/bind; sleep 2; l "all back"
