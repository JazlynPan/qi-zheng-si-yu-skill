"""從已套用候選的倉庫根目錄執行。只讀公開對照資料。"""
from pathlib import Path
import sys,re,csv
sys.path.insert(0,str(Path('qi-zheng-si-yu/scripts').resolve()))
from search import search,condition_search,norm,query_aliases,route
d=Path(__file__).resolve().parent
def rows(path):
    return list(csv.reader(path.open(),delimiter='\t'))[1:]
def hit(ref,book,page):
    return ref.startswith(book+' ') and any(int(a)<=int(page)<=int(b or a) for a,b in re.findall(r'(\d+)(?:[—–-](\d+))?',ref))
for r in rows(Path('evals/6/外部A/R47_別名評估.tsv')):
    if r[0] in 'CD':
        for a in r[1].split('／'):
            for b in r[2].split('／'):
                assert norm(a)!=norm(b) and norm(b) != route(a)[1]
                assert all({norm(a),norm(b)}!={norm(x),norm(y)} for x,y,*_ in query_aliases())
for book in ('星學綱目正傳','星命說證正續合編','星平大成'):
    found=search(f'《{book}》宮主 度主')
    assert found and all(s.startswith(book+' ') for x in found for s in x['出處'])
assert not condition_search(['似黃經','赤黃'],card_id='6c04db8af54ca45e')
assert not condition_search(['德會','元亡'],card_id='2305768f98798def')
assert condition_search(['太陰','身宮'])==condition_search(['太阴','身宫'])
with (d/'探針結果.tsv').open('w') as f:
    w=csv.writer(f,delimiter='\t',lineterminator='\n')
    w.writerow(['題號','原前五命中名次','同段前五命中名次','同段前五卡號'])
    for i,q,b,p in rows(d/'條件探針.tsv'):
        terms=q.split()
        old=search(q,limit=5)
        new=condition_search(terms,5,details=True)
        for result in new:
            s=result['引文'][0]
            assert not s.get('引用限制') and s['狀態']=='可搜尋'
            assert any(all(norm(t) in norm(line) for t in terms) for line in s['文字'].splitlines())
        def rank(group):
            return next((j for j,x in enumerate(group,1) if any(hit(y,b,p) for y in x['出處'])),'未中')
        w.writerow([i,rank(old),rank(new),'、'.join(x['id'] for x in new) or '無'])

# R46 以指定卡限制檢查來源隔離，不能當成自然問句排名。
from search import evidence
def segments(cid,q):
    rows=evidence(search(q,card_id=cid),q)
    return [(s['書名'],norm(s.get('文字',''))) for r in rows for s in r['引文']]
for book,word in [('三臺星平命書正宗','命在午'),('司臺曆數袖裡璇璣','命在亥')]:
    values=segments('c0e1aec99bc73ad3',f'《{book}》坐乾就溼')
    assert values and all(k==book for k,t in values) and any(norm(word) in t for k,t in values)
for cid,terms in [('4f8021a656dbe5a9','三方主 夜生'),
                  ('392e0c3e0a95c402','春 夏'),('6a2c544fe198f46b','身宮 逆數')]:
    result=condition_search(terms.split(),card_id=cid,details=True)
    print(cid,bool(result))
    assert result
for cid in ('6c04db8af54ca45e','5d516e703da91142','795afac74334743a'):
    assert not segments(cid,'《太黅》第13頁')
assert any('身不贵' in t and '有威权' in t for _,t in segments('54edef33606bc453','土星躔翼'))
print('跨行保留原詞檢索')
