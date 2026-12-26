"""bakes the tablet's letters into font.bin: per font 'height, ascent', per character 'width, advance, bitmap'"""
import os, struct
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); D = '/usr/share/fonts/noto/NotoSans-'
CH = [chr(c) for c in range(32, 127)]+['°', '·', '–']
out = b''
for f, px in (('Regular', 17), ('Medium', 21), ('Bold', 21), ('Bold', 27), ('Bold', 40)):
    F = ImageFont.truetype(D+f+'.ttf', px); a, d = F.getmetrics(); b = b''
    for c in CH:
        w = max(1, F.getbbox(c)[2]+1); im = Image.new('L', (w, a+d)); ImageDraw.Draw(im).text((0, 0), c, 255, font=F); b += struct.pack('<BB', w, round(F.getlength(c)))+im.tobytes()
    out += struct.pack('<BBI', a+d, a, len(b))+b
open(HERE+'/font.bin', 'wb').write(out); print(len(out), 'bytes')
