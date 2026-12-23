"""在原生圖工具輸出的 22 張無覆字紅框圖上，去框後執行繁體及直排交叉辨識。"""
import argparse, hashlib, io, json, subprocess
from pathlib import Path
from PIL import Image

parser=argparse.ArgumentParser()
parser.add_argument('directory',type=Path)
parser.add_argument('tessdata',type=Path)
a=parser.parse_args()
manifest=json.loads((a.directory/'圖檔.json').read_text(encoding='utf8'))
assert len(manifest)==22
results={}
for key,info in manifest.items():
    path=a.directory/(key+'.png')
    assert hashlib.sha256(path.read_bytes()).hexdigest()==info['SHA256']
    im=Image.open(path)
    w,h=im.size
    im=im.crop((4,4,w-4,h-4))
    target=io.BytesIO()
    im.save(target,format='PNG')
    results[key]={}
    for lang,psm in [('chi_tra_vert',5),('chi_tra',6)]:
        cmd=['tesseract','stdin','stdout','--tessdata-dir',str(a.tessdata),'-l',lang,'--psm',str(psm)]
        run=subprocess.run(cmd,input=target.getvalue(),capture_output=True,check=True)
        results[key][lang]=run.stdout.decode('utf8').strip()
    (a.directory/'交叉辨識.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf8')
