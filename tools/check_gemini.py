"""離線核對 Gemini 交付。參數依序為 manifest、第一輪、比對 JSON。僅輸出摘要。"""
import hashlib,json,sys,subprocess
from pathlib import Path
from collections import Counter
root=Path(__file__).resolve().parents[1]
def check(ok,reason):
    if not ok: raise ValueError(reason)
def digest(b):return hashlib.sha256(b).hexdigest()
def parse(b):
    def strict(items):
        check(len(dict(items))==len(items),'重複鍵')
        return dict(items)
    return json.loads(b,object_pairs_hook=strict)
def verify(m,first,second):
    files={r['filename']:r for r in m['files']}
    check(len(files)==len(m['files']),'重複檔名')
    check(m['repository']=='JazlynPan/qi-zheng-si-yu-skill','倉庫不符')
    base=m['base_commit']
    check(len(base)==40 and all(c in '0123456789abcdef' for c in base),'基準格式')
    subprocess.run(['git','merge-base','--is-ancestor',base,'HEAD'],cwd=root,check=True)
    def dataset(data,filename):
        f=files[filename]
        check(digest(data)==f['sha256'] and len(data)==f['bytes'],'交付雜湊或長度不符')
        d=parse(data)
        suffix='-round1-blind' if filename=='independent-reading.json' else '-round2-comparison'
        check(d['batch_id'] in (m['batch_id'],m['batch_id']+suffix),'輪次不符')
        check(all(d[k]==m[k] for k in ('base_commit','repository')),'批次不符')
        rows={x['id']:x for x in d['items']}
        check(len(rows)==len(d['items'])==m['summary_counts']['total_images'],'題數或重號')
        return rows
    a=dataset(first,'independent-reading.json')
    b=dataset(second,'comparison.json')
    check(a.keys()==b.keys(),'缺題')
    paths=set()
    for k,r in a.items():
        check(all(r[x]==b[k][x] for x in ('image_path','image_sha256','book','pdf_page','position','independent_reading')),'題目或原讀值變動 '+k)
        p=r['image_path']
        check(p.startswith('docs/待裁決/原圖/') and '..' not in Path(p).parts and p.endswith('.png'),'圖片路徑不符')
        paths.add(p)
        for rev in (base,'HEAD'):
            img=subprocess.check_output(['git','show',rev+':'+p],cwd=root)
            check(digest(img)==r['image_sha256'],'版本圖片差異 '+k)
    counts=Counter(x['agreement'] for x in b.values())
    for k,field in zip(('一致','部分一致','不一致'),('consistent','partial','inconsistent')):
        check(counts[k]==m['summary_counts']['agreement_'+field],'一致性計數不符')
    return {'題數':len(a),'圖檔數':len(paths),'分布':counts,'限制':'未證明盲讀時序或文字正確性，未驗證其他附件。'}
if __name__=='__main__':
    m,a,b=[Path(p).read_bytes() for p in sys.argv[1:]]
    print(json.dumps(verify(parse(m),a,b),ensure_ascii=False))
