"""依卡片 ID 和起行對應既有派件，避免重查。先跑 review1227.py。"""
from pathlib import Path
import csv, json, sys, hashlib, io, zipfile
from collections import Counter

d=Path('docs/檢查/1227')
def read(f):
    return list(csv.DictReader(f,delimiter='\t'))
def write(name,fields,rows):
    with (d/name).open('w') as f:
        w=csv.writer(f,delimiter='\t',lineterminator='\n')
        w.writerow(fields.split())
        w.writerows(rows)

z=zipfile.ZipFile(sys.argv[1])
manifest={r['檔名']:r['SHA256'] for r in read((d/'manifest_1227_總表_v4.tsv').open())}
def package(prefix):
    name,=[n for n in manifest if n.startswith(prefix) and '舊版' not in n and
           ('命學' not in n or '完整版' in n)]
    data=z.read(name)
    assert hashlib.sha256(data).hexdigest()==manifest[name]
    return read(io.StringIO(data.decode()))
cs={c['id']:c for c in map(json.loads,open('qi-zheng-si-yu/index/cards.jsonl'))}
byfile={Path(c['檔案路徑']).name:c for c in cs.values()}
tasks=read(Path('docs/階段3協作/40原頁查核清單.tsv').open())
keys={ref:t['組號'] for t in tasks for ref in t['卡片ID@起行'].split('、')}
cloud=[]
for r in package('B2_源'):
    name,number=r['位置'].rsplit(':',1)
    c=byfile[Path(name).name]
    line=int(number)
    s=max((x for x in c['引文'] if x['起行']<=line),key=lambda x:x['起行'])
    text=(Path('qi-zheng-si-yu')/name).read_text().splitlines()[line-1]
    mark=r['命中詞']+'雲'
    check=('非源髓歌底本' if s['書名']!='源髓歌' else
           '已暫停' if not s['文字'] else '待原字核對')
    ref=c['id']+'@'+str(s['起行'])
    cloud.append([keys.get(ref,'—'),ref,line,s['書名'],s['定位'],mark if r['命中詞'] else '—',
                  mark in text,check])
write('云雲來源.tsv','第40輪 卡片ID@起行 字行 書名 實頁 交接目標 原行含該詞 處置',cloud)
print(Counter(x[-1] for x in cloud))
priority={}
ming=[]
for r in package('B2_命'):
    c=cs[r['卡片ID']]
    hits=[s for s in c['引文'] if s['書名']=='七政四餘命學' and s['定位']==r['原頁'] and s['文字']]
    excerpt=r['原頁重疊率與建議處置'].split('摘：')[-1][:12]
    exact=[s for s in hits if excerpt in s['文字']]
    if len(exact)==1:
        hits=exact
    refs=[c['id']+'@'+str(s['起行']) for s in hits]
    groups=[keys[x] for x in refs if x in keys]
    ming.append(['、'.join(groups),'、'.join(refs),c['標題'],r['原頁'],r['本輪判定'],'摘句可對行' if len(exact)==1 else '摘句對不上標頁，列全部候選'])
    if not exact:
        for g in groups:
            priority[g]='摘句對不上標頁，查實際原段'
    if '接近' not in r['本輪判定']:
        assert len(groups)==1
        priority[groups[0]]='核對節述與省略條件'
write('命學定位.tsv','第40輪 卡片ID@起行 卡名 頁碼 交接初判非定論 定位檢查',ming)
print(len(ming),len({x[0] for x in ming}),sum(not x[0] for x in ming))
mapped={}
for x in read((d/'洞微歌重掃.tsv').open()):
    if x['實際書名']!='唐·洞微歌': continue
    ref=byfile[x['卡名']]['id']+'@'+x['引文起行']
    if ref in keys:
        mapped[keys[ref]]=x['重掃']
for t in tasks:
    k=t['組號']
    if t['書名']=='唐·洞微歌' and mapped.get(k)!='全段連續':
        priority[k]='核對轉折與救應，'+mapped.get(k,'前表未收')
    if t['書名']=='太黅' and k not in ('R40-125','R40-130'):
        priority[k]='核對正文與例外'
    if t['書名']=='源髓歌':
        priority[k]='核引述動詞原字，保留異字，不連帶更動其他書'
out=[[t['組號'],t['書名'],t['實頁範圍'],t['卡片ID@起行'],priority[t['組號']]]
     for t in tasks if t['組號'] in priority]
print(Counter(x[1] for x in out),len(out))
write('後續原頁複核.tsv','組號 書名 實頁 卡片ID@起行 任務',out)
