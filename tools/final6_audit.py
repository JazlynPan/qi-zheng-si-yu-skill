"""以鎖定版本的卡片做書頁交叉檢查與用量估算。僅讀作答紀錄，不執行查詢。"""
from final6 import D, versions, read, table, check, book
import json
import re
import subprocess


def blob(version,path):
    return subprocess.check_output(['git','show',f'{version}:qi-zheng-si-yu/{path}']).decode()


def count(texts):
    js = """
    const enc = require('js-tiktoken').getEncoding('o200k_base')
    console.log(JSON.stringify(JSON.parse(require('fs').readFileSync(0,'utf8')).map(t=>enc.encode(t).length)))
    """
    return json.loads(subprocess.check_output(['node','-e',js],input=json.dumps(texts).encode()))


def audit(label,version):
    cards={c['id']:c for c in map(json.loads,blob(version,'index/cards.jsonl').splitlines())}
    entry=blob(version,'SKILL.md')
    texts=[entry.split('---')[1].strip(),entry]
    rows=[]
    for a in read(D/(label+'.jsonl')):
        refs={(book(b),p):b for b,p,_,_ in check(a['answer'])}
        ids=set(re.findall(r'(?<![a-f0-9])[a-f0-9]{16}(?![a-f0-9])',a['answer']))
        passages=set()
        for cid in ids & cards.keys():
            for s in cards[cid]['引文']:
                if '只供定位' not in s.get('引用限制',''):
                    passages.update((book(b),p) for b,p,_,_ in check(f"《{s['書名']}》第{s['定位']}"))
        flags=[]
        used=list(dict.fromkeys(a['cards']))
        if a['loaded']=='qi-zheng-si-yu':
            if not ids:flags.append('無卡號')
            if not refs:flags.append('無標準書頁')
            if len(used)>5:flags.append('逾五卡')
            if ids-set(used):flags.append('卡號未列入用卡')
        if (set(used)|ids)-cards.keys():flags.append('查無卡號')
        if refs.keys()-passages:flags.append('書頁未對回卡號')
        missing='、'.join(f'《{refs[b,p]}》第{p}頁' for b,p in sorted(refs.keys()-passages))
        texts.append('\n'.join(blob(version,cards[k]['檔案路徑']) for k in used if k in cards))
        rows.append([label,a['id'],len(a['queries']),len(used),'、'.join(flags) or '無',missing or '無',a['loaded']])
    meta,body,*sizes=count(texts)
    for row,size in zip(rows,sizes):
        yield [*row,meta,body+size if row[-1]=='qi-zheng-si-yu' else 0]


if __name__=='__main__':
    table('引文與讀取量.tsv','版本 題號 記錄查詢數 記錄卡數 提醒 未配對 載入 常駐token 入口與所列整卡token',
          [row for k in ['初版','候選'] for row in audit(k,versions[k])])
