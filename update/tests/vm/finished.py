#!/tmp/paneless-scratch/venv/bin/python
import sys
from PIL import Image
im = Image.open(sys.argv[1]).convert('RGB')
sys.exit(0 if im.size == (1280, 800) and im.getpixel((420, 450))[2] > 90 and im.getpixel((420, 450))[0] < 20 and im.getpixel((800, 470)) == (255, 255, 255) else 1)
