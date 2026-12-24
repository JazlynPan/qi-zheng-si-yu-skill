"""檢查可發布檔案與協作報告，不載入題庫。"""
import csv,json,re,collections
from pathlib import Path
from urllib.parse import unquote
root=Path('qi-zheng-si-yu')
D=Path('docs/階段3協作')
cards={}; issues=[]; count=collections.Counter()
def check(k,ok,n):
    count[k]+=1
    if not ok:issues.append((k,str(n)))
for l in (root/'index/cards.jsonl').open():
    c=json.loads(l);n=c['檔案路徑']
    check('索引欄位',all(k in c for k in 'id 標題 類別 來源書名 涉及宮位 涉及星曜 流派 檔案路徑 狀態 適用範圍 引文 鄰句'.split()),n)
    check('識別碼',c['id'] not in cards,n)
    cards[c['id']]=c
    p=root/n
    t=p.read_text()
    check('卡片首行及標題',t.startswith('#七政四餘\n') and c['標題']==p.stem,n)
    check('四欄',re.findall('^## (.+)$',t,re.M)==['核心概念','使用規則','操作步驟','原文例子'],n)
    for s in c['引文']:
        if s['文字']:check('開放引文',s['狀態']=='可搜尋' and s['定位'] and s['書名'],n)
check('檔案覆蓋',{root/c['檔案路徑'] for c in cards.values()}==set((root/'knowledge').glob('*.md')),'knowledge')
for i,c in cards.items():
    for a in c['鄰句']:
        other=cards[a['id']]
        check('鄰句雙向',any(b['id']==i and a['書名']==b['書名'] and a['篇名']==b['篇名'] and a['方向']!=b['方向'] for b in other['鄰句']),i)
for p in Path('.').rglob('*.md'):
    if '.git' in p.parts or 'evals' in p.parts:continue
    t=p.read_text()
    for m in re.finditer(r'\]\(([^)\n]+)\)',t):
        v=unquote(m[1].split('#')[0].strip('<>'))
        if v and not re.match('^[a-z]+:',v):
            check('相對連結檔案',(p.parent/v).exists(),str(p)+' → '+v)
t=(root/'SKILL.md').read_text()
desc=re.search('^description: (.+)$',t,re.M)[1]
check('入口長度',len(t.splitlines())<=150 and len(desc)<=300 and '七政四餘' in desc[:250],'SKILL.md')
check('第三人稱',bool(re.search('本助手|本技能|本工具|此技能|此助手|本 Skill',desc)),desc)
check('通用路徑',not re.search('/Users/|/home/|/workspace/|Claude Code|Codex',t),'SKILL.md')
with (D/'全量檢查.tsv').open('w') as f:
 w=csv.writer(f,delimiter='\t',lineterminator='\n')
 w.writerow(['項目','檢查數','未過數'])
 for k,v in count.items():w.writerow([k,v,sum(x==k for x,_ in issues)])
with (D/'全量異常.tsv').open('w') as f:
 w=csv.writer(f,delimiter='\t',lineterminator='\n');w.writerow(['項目','位置']);w.writerows(issues)
print(count,len(issues),issues[:3])
