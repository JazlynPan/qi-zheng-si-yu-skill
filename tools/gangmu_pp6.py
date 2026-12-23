"""以 RapidOCR 3.10.0 隨附的 PP-OCRv6 small 複核，原圖排版與拆欄分開保存。"""
from rapidocr import RapidOCR
from pathlib import Path
from PIL import Image
import json,sys,hashlib,numpy as np
root=Path(sys.argv[1])
engine=RapidOCR(params={'EngineConfig.onnxruntime.intra_op_num_threads':1,'EngineConfig.onnxruntime.inter_op_num_threads':1,'Global.text_score':0.0})
result={}
for n,rec in json.loads((root/'圖檔.json').read_text()).items():
    f=root/(n+'.png')
    assert hashlib.sha256(f.read_bytes()).hexdigest()==rec['SHA256']
    im=Image.open(f)
    im=im.crop((4,4,im.width-4,im.height-4))
    def read(image,det):
        r=engine(np.asarray(image)[:,:,::-1].copy(),use_det=det,use_cls=False,use_rec=True)
        return list(zip(r.txts or [],[round(float(s),4) for s in r.scores] if r.scores is not None else []))
    d={'全圖':read(im,True)}
    if n.startswith('LG-') and n!='LG-整欄':
        for key,x,w in [('左',16,122),('右',136,240)]:
            c=im.crop((x,0,w,im.height))
            d[key]=read(c,False)
    result[n]=d
    (root/'PP6.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
