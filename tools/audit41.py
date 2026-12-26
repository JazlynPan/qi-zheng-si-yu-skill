"""從第41輪原始交付重建逐題核對表，不覆寫舊案。"""
import csv
from hashlib import sha256
from pathlib import Path

D = Path('docs/階段3協作/第41輪')
source = D/'41_原頁盲測與局部核對.tsv'
def rows(path):
    with path.open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f, delimiter='\t'))

def digest(p):
    return sha256(p.read_bytes()).hexdigest()

assert digest(source)=='4fc2329e49ef8ab3600337d9824f3de2519b7f41abdb4a5b1be44892b8932ac5'
checks = {
    'r41_p41_':'ee21f639a406d434b0b425f5545af7dacfebc1cb141c9c3ad40dcbfdcc80f740',
    'r41_p92_':'52dd26815e30359f27284239ba0c3a44222940e368b2fcb780d928ec18f4ea51',
    'r41_p73_':'8c9895d5e0f23b3178c7240c25406f9b38067241156aafb650460ba4c13b4fcf',
    'r41_p89_':'fe734582f42922aef619f721f4fe7e863c8d5a18b4c028379de2e1e142ab50d6',
    'r41_11':'4c273c051849d264abf831a444c6864475b7e0349c9560b9909b78e3893383d9',
}
images={}
for prefix, expected in checks.items():
    path,=D.glob(prefix+'*.png')
    assert digest(path)==expected
    images[prefix]=path.name
previous={r['題號']:r for r in rows(Path('docs/勘校修訂/1227/逐題處置.tsv'))
          if r['處置'].startswith(('字形未定','局部讀字','年頭破損'))}
data=rows(source)
assert len(data)==len(previous)==34 and {r['題號'] for r in data}==previous.keys()
assert len({r['原圖裁切'] for r in data})==34
assert {r['原圖裁切'] for r in data}=={p.name for p in (D/'crops').glob('*.png')}
# 第90頁單格題名與下字未同時入框時，改由合圖核讀。
offsets={'B16':'科甲欄底登籍下方，子被截去上方題名',
         'B17':'右欄第二格祿元，單格上方缺祿',
         'B18':'右欄第三格仁元，單格主體為壽元',
         'B19':'右欄第四格壽元，單格主體為科名',
         'B21':'右欄第五格科名，單格主體為下方吊字'}
result=[]
for r in data:
    key=r['題號']
    name=r['原圖裁切']
    old=previous[key]
    code=name[:3]
    note=offsets.get(code,'—')
    if code=='A01':
        status='判讀地解，疑刻誤不改字'
    elif code=='A02':
        status='判讀水，保留原備註木'
    elif code.startswith('B'):
        status='只記格值，不歸年'
    else:
        status='只確認所問字位，保留原刻'
    path=images['r41_p89_'] if code in offsets else 'crops/'+name
    result.append([key,r['原頁'],old['交接答案'],old['補充備註'] or '—',
                   r['盲測與核對讀字'],status,path,note,digest(D/'crops'/name)])
with (D/'逐筆核驗.tsv').open('w',newline='') as f:
    w=csv.writer(f,delimiter='\t',lineterminator='\n')
    w.writerow('題號 原頁 交接答案 舊備註 本輪讀字 處置 查閱圖片 單格限制 單格SHA256'.split())
    w.writerows(result)
print('34 題與舊案逐一相符，34 單格、5 合圖，5 筆改看合圖。')
