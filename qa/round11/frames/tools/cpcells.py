"""Control Panel: every icon and name against its real counterpart (ours has Automatic Updates of Service Pack 3 in addition)"""
from PIL import Image
import numpy as np
o=np.array(Image.open('ours/control.png').convert('RGB')).astype(int); r=np.array(Image.open('../../refs/gbg_settings_menu_win2000pro.png').convert('RGB')).astype(int)
def cell(a,k): x=206+75*(k%5); y=102+75*(k//5); return a[y:y+75,x:x+75]
print('px different per icon:',[int((np.abs(cell(r,k)-cell(o,k if k<4 else k+1)).max(2)>8).sum()) for k in range(22)])
