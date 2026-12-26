"""在獨立的第 1227 批題檔上衡量搜尋結果，無生成或評審。"""
import csv, json, sys
from pathlib import Path

sys.path.insert(0, 'qi-zheng-si-yu/scripts')
from search import search, root, norm

def run(source, out):
    rows = list(map(json.loads, source.read_text(encoding="utf-8-sig").splitlines()))
    assert len(rows) == len({r['id'] for r in rows}) == 25
    with (root/'index/cards.jsonl').open() as f:
        cards = {c['id']:c for c in map(json.loads,f)}
    with out.open('w') as f:
        w=csv.writer(f, delimiter='\t',lineterminator='\n')
        w.writerow(['編號','類型','詞數','五筆命中詞數','同段全詞','禁詞命中數','非本門或隔離段數','反轉線索','前五卡'])
        for row in rows:
            found=search(row['question'],limit=5)
            terms={norm(t) for t in row['target_terms'] if norm(t)}
            excluded={norm(t) for t in row.get('must_not_trigger',[]) if norm(t)}
            evidence=[]
            bad=0
            for hit in found:
                c=cards[hit['id']]
                lines=set(hit['引文起行'])
                for s in c['引文']:
                    if s['起行'] not in lines: continue
                    if c['適用範圍']!='七政四餘' or s['狀態'] not in ('可搜尋','圖表待核對'):
                        bad+=1
                    if s['文字']:
                        evidence.append(norm(s['文字']))
            matched=sum(any(t in seg for seg in evidence) for t in terms)
            forbidden=sum(any(t in seg for seg in evidence) for t in excluded)
            full=int(any(all(t in seg for t in terms) for seg in evidence)) if terms else '-'
            clue=int(any(any(t in seg for t in terms) and any(m in seg for m in
                       ('反','若','却','救','但','解','除','惟','则')) for seg in evidence)) if terms else '-'
            w.writerow([row['id'],row['category'],len(terms),matched,full,forbidden,bad,clue,','.join(r['id'] for r in found) or '—'])

if __name__=='__main__':
    run(Path(sys.argv[1]), Path(sys.argv[2]))
