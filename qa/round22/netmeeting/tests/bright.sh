#!/bin/bash
# bright.sh: brightness of the camera as the kernel has it, and who has the camera open
python3 -c "
import sys; sys.path.insert(0,'/usr/lib/paneless-accessories')
from w2k.camera import Controls
c=Controls('/dev/video0'); print('brightness', c.get(0x980900))" 2>&1 | tail -1
fuser /dev/video0 2>&1 | grep -q . && echo "camera open" || echo "camera closed"
