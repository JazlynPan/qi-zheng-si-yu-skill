"""把兩份跨書近文配對依雙方出處去重，供逐筆判讀。"""
from pathlib import Path
import csv
import re
from difflib import SequenceMatcher

root = Path(__file__).resolve().parents[1]
folder = root / 'docs/階段2全庫'

def rows(name):
    with (folder / (name+'.tsv')).open() as f:
        data = csv.reader(f, delimiter='\t')
        next(data)
        yield from data

ends = {(n,i,b,p):int(j) for n,field,i,j,b,t,p,status in rows('逐段定位') if status=='可搜尋'}
clips = {(n,i,b,p):s for n,i,b,p,s in rows('圖文搜尋範圍')}

def content(key):
    n,i,b,p = key
    end = ends[key]
    if key in clips:
        return clips[key]
    lines = (root/'qi-zheng-si-yu/knowledge'/n).read_text().splitlines()
    return ''.join(line.strip() for line in lines[int(i):end] if '原文以圖表呈現' != line.strip('。 '))

pairs = set()
for n,i,b,p,j,c,q,score in rows('同卡跨書近文'):
    pairs.add(tuple(sorted(((n,i,b,p),(n,j,c,q)))))
for n,i,b,p,m,j,c,q,*rest in rows('跨書近文'):
    pairs.add(tuple(sorted(((n,i,b,p),(m,j,c,q)))))

def excerpts(left,right):
    changes = [op for op in SequenceMatcher(None,left,right,autojunk=False).get_opcodes() if op[0]!='equal']
    focus = re.compile('[不非無忌宜吉凶喜怕畏強弱生剋克旺陷順逆東西南北年月日時宮度男女]')
    def score(op):
        _,a,b,c,d = op
        return bool(focus.search(left[a:b]+right[c:d]))
    if not changes:
        return 0,False,left[:32],right[:32]
    _,a,b,c,d = max(changes,key=score)
    return len(changes),any(map(score,changes)),left[max(0,a-15):min(a+42,b+15)],right[max(0,c-15):min(c+42,d+15)]

output = []
for x,y in sorted(pairs):
    count,priority,a,b = excerpts(content(x),content(y))
    output.append((not priority,count,x,y,a,b))
with (folder/'跨書差字複核.tsv').open('w') as f:
    writer = csv.writer(f,delimiter='\t',lineterminator='\n')
    writer.writerow('題號 差異處數 優先看 甲卡 甲起行 甲書 甲頁 乙卡 乙起行 乙書 乙頁 甲節錄 乙節錄'.split())
    for k,(later,count,x,y,a,b) in enumerate(sorted(output),1):
        writer.writerow([f'P{k:04}',count,'一般' if later else '是',*x,*y,a,b])
print(len(output),sum(not row[0] for row in output))
