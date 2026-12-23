"""《星學綱目正傳》原生圖複核。執行方式見同批報告。"""
import argparse, hashlib, json
from pathlib import Path
import fitz
from PIL import Image, ImageOps

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def extract(pdf, out):
    assert sha(pdf) == '647dd4a5f503ef69db26a7bc14902a766a94dbec67e1ff09a44a86988139cca6'
    doc = fitz.open(pdf)
    assert len(doc) == 435
    boxes = {'GM41-09':(41,0,568,0,851,405)}
    for i,(x,x2) in enumerate([(0,284),(284,558),(558,841)]):
        boxes[f'GM41-{10+i}']=(41,1,x,0,x2,405)
    boxes.update({'戊申-年頭':(89,0,0,0,149,122),'戊申-年支':(89,0,0,0,101,402),
                  '戊申-次頁續欄':(90,0,418,0,519,398),
                  '己丑-原圖空白':(76,0,410,40,473,402),'戊寅-原圖空白':(78,0,410,40,473,405),
                  'LG-整欄':(100,0,157,0,217,623)})
    for i in range(12):
        boxes[f'LG-{i+1:02}']=(100,0,157,146+i*39,217,193+i*39)
    crops, records = {}, {}
    for name,(p,i,*box) in boxes.items():
        ref = doc[p-1].get_images()[i][0]
        pix = fitz.Pixmap(doc,ref)
        im = Image.frombytes('RGB',(pix.width,pix.height),pix.samples).crop(box)
        crops[name]=im.resize((im.width*4,im.height*4),Image.Resampling.NEAREST)
        file=out/(name+'.png')
        ImageOps.expand(crops[name],4,'red').save(file,optimize=True)
        records[name]=dict(頁=p,影像=ref,原生座標=box,SHA256=sha(file))
    return crops, records

def recognize(images, records, model_path, out):
    import torch
    from transformers import AutoModelForImageTextToText, AutoProcessor
    torch.set_num_threads(2)
    model=AutoModelForImageTextToText.from_pretrained(model_path,dtype=torch.float32).eval()
    processor=AutoProcessor.from_pretrained(model_path)
    for name in sorted(images,key=lambda n: (not n.startswith('LG-'),n)):
        image=images[name]
        if name.startswith('GM41'):
            image=image.resize((image.width//2,image.height//2))
        msg=[dict(role='user',content=[dict(type='image',image=image),dict(type='text',text='OCR:')])]
        inputs=processor.apply_chat_template(msg,add_generation_prompt=True,tokenize=True,return_dict=True,return_tensors='pt')
        with torch.inference_mode():
            ids=model.generate(**inputs,max_new_tokens=160 if name.startswith('GM41') else 80,do_sample=False)
        answer=processor.tokenizer.decode(ids[0,inputs['input_ids'].shape[-1]:],skip_special_tokens=True)
        print(name,answer,flush=True)
        records[name]['模型原始輸出']=answer
        (out/'結果.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf8')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('pdf',type=Path)
    parser.add_argument('out',type=Path)
    parser.add_argument('--model')
    a=parser.parse_args()
    a.out.mkdir(exist_ok=True,parents=True)
    images,records=extract(a.pdf,a.out)
    (a.out/'圖檔.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf8')
    if a.model:
        recognize(images,records,a.model,a.out)
