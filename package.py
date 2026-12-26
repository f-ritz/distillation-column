from PIL import Image,ImageDraw
from pathlib import Path
import sys,subprocess
from version import VERSION
im=Image.new('RGBA',(256,256),'#17374e')
d=ImageDraw.Draw(im)
d.rounded_rectangle((80,30,176,226),30,outline='white',width=10)
for y in range(70,196,30):d.line((89,y,167,y),fill='#5bd4c3',width=9)
d.line([(36,128),(80,128)],fill='white',width=9)
d.line([(128,30),(128,12),(220,12),(220,70)],fill='white',width=9)
win=sys.platform=='win32'
icon='column.ico' if win else 'column.icns'
im.save(icon)
p=Path('setup.iss')
p.write_text(p.read_text().replace('2.0.1',VERSION))
subprocess.run([sys.executable,'-m','PyInstaller','--windowed','--onedir','--name','ColumnDesigner','--icon',icon,'--add-data','compounds.sqlite:.','--add-data',icon+':.','run.py'],check=True)
