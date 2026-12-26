"""從根目錄執行。使用 js-tiktoken 的 o200k_base，量測試用版載入量，不執行作答。"""
import csv, json, statistics, subprocess, sys
from pathlib import Path

skill = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(skill/'scripts'))
from search import search

cards = {c['id']:c for c in map(json.loads, (skill/'index/cards.jsonl').open())}
source = (skill/'SKILL.md').read_text()
meta = source.split('---',2)[1].strip()
payload = [meta,source]
items = []
for line in Path('evals/questions.jsonl').open():
    if '"split": "train"' not in line:
        continue
    q = json.loads(line)
    hits = search(q['問題'])[:5]
    full, excerpts = [], []
    for hit in hits:
        c = cards[hit['id']]
        full.append((skill/c['檔案路徑']).read_text())
        excerpts.extend(s['文字'] for s in c['引文'] if s['起行'] in hit['引文起行'] and s['文字'])
    items.append([q['id'],q['類型'],len(hits),'、'.join(h['id'] for h in hits)])
    payload.extend(['\n'.join(full),'\n'.join(excerpts)])
js = """const enc=require('js-tiktoken').getEncoding('o200k_base');
const data=JSON.parse(require('fs').readFileSync(0,'utf8'));
console.log(JSON.stringify(data.map(t=>enc.encode(t).length)))"""
sizes = json.loads(subprocess.check_output(['node','-e',js], input=json.dumps(payload,ensure_ascii=False).encode()))
assert len(items)==45 and len(sizes)==92
with Path('evals/4b/載入量.tsv').open('w') as f:
    w=csv.writer(f, delimiter='\t',lineterminator='\n')
    w.writerow('題號 類型 卡數 命中ID 常駐 SKILL全文 全文加前五卡 全文加命中引文'.split())
    for i,row in enumerate(items):
        w.writerow(row+sizes[:2]+[sizes[1]+x for x in sizes[2+i*2:4+i*2]])
print(sizes[:2],[(statistics.median(sizes[i::2])+sizes[1],max(sizes[i::2])+sizes[1]) for i in (2,3)])
