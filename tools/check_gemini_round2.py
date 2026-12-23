"""讀取第二輪分享頁純文字、綱目與指南 PDF，僅輸出查核欄位。"""
import sys,re,csv,subprocess,fitz
from pathlib import Path
from collections import defaultdict,Counter
from check_gemini import parse,check,digest,root
D=root/'docs'
O=D/'檢查/2026-12-23綱目複核'
base='914a28862ef82acdeb9fe68fe0d1f5e5aa0207ba'
def records(data,key):
    rows=data[key]
    result={r['item_id']:r for r in rows}
    check(len(rows)==len(result)==37,'題數或重號')
    return result
def run(src,gm,guide):
    pieces=[s.encode() for s in re.findall(r'^\{\n.*?^\}',Path(src).read_text(),re.S|re.M)]
    a,b,c,m=map(parse,pieces)
    for obj in [a,b,c,m]:
        check(obj['base_commit']==base and obj['round']==2 and obj['repository']=='https://github.com/JazlynPan/qi-zheng-si-yu-skill','基準不同')
    for f,s,n in zip(m['deliverables'][:3],pieces[:3],['independent-reading','comparison','source-verification'],strict=True):
        check(f['filename']==n+'.json' and f['bytes']==len(s) and f['sha256']==digest(s),n)
    reports=[x for p in D.glob('檢查/形近字*2026-11-20.json') for x in parse(p.read_bytes())['明細'] if x.get('原圖實際頁碼')]
    old={r['編號']:r for r in reports}
    raw={r['編號']:r for r in parse((D/'檢查/形近字批量修訂清單.json').read_bytes())['明細']}
    aa=records(a,'task2_confusable_chars_blind_readings')
    bb=records(b,'task2_confusable_chars_comparisons')
    check(aa.keys()==bb.keys()==old.keys() and len(reports)==37,'題目不同')
    rows=[]; seen=defaultdict(list)
    for k,v in sorted(aa.items()):
        r=old[k];w=bb[k];u=raw[k]
        path=r['原圖'];book=r.get('實際來源書名',r.get('書名'));page=r['原圖實際頁碼']
        img=(root/path).read_bytes()
        check(v['repo_image_path']==path and v['image_bytes']==len(img) and v['image_sha256']==digest(img),k+' 圖片')
        check(subprocess.check_output(['git','show',base+':'+path],cwd=root)==img,k+' 基準')
        check(book==v['book']==w['book'] and page==v['pdf_page']==w['pdf_page'],k+' 出處')
        card=(root/'qi-zheng-si-yu/knowledge'/r['卡名']).read_text()
        idx=u['字元位置']
        check(r['卡名']==u['卡名'] and card[idx]==r['現字']==w['existing_card_glyph'] and card.count('\n',0,idx)+1==u['行號'],k+' 卡片')
        check(v['printed_glyph']==w['gemini_blind_printed_glyph'] and v['suspected_original_typo']==w['suspected_original_typo'],k+' 讀值')
        box=tuple(round(x,2) for x in r.get('原圖框位',r.get('框位')))
        group=seen[book,page,box];group.append(k)
        label={True:'疑原書用字',False:'未見疑義',None:'文脈待核'}[v['suspected_original_typo']]
        rows.append([k,book,page,r['卡名'],u['行號'],card[idx],v['printed_glyph'],label,group[0],path])
    print(len(rows),sum(x[5]==x[6] for x in rows),Counter(x[7] for x in rows),[v for v in seen.values() if len(v)>1])
    ledger=(D/'來源清單.md').read_text()
    for pdf,title in [(gm,'星學綱目正傳'),(guide,'五星三命指南大全')]:
        check(digest(Path(pdf).read_bytes())==next(l.split('|')[5] for l in ledger.splitlines() if l.startswith('|'+title+'|')),title)
    with fitz.open(guide) as doc:
        for n,s in [(1,'以韩国本为基'),(12,'至酉上见卯即金牛'),(43,'续道藏以及韩国版均无上述内容')]:
            check(s in ''.join(doc[n-1].get_text().split()),str(n))
    with fitz.open(gm) as doc:
        page=doc[224]
        chars=[(chr(i[0]),i[1]) for s in page.get_texttrace() for i in s['chars']]
        offset=''.join(x[0] for x in chars).index('巳戌通关，与戌宫')
        check(chars[offset+1]==chars[offset+6]==('戌',62) and ('成',66) in chars,'次字')
    with (O/'第二輪形近字.tsv').open('w') as f:
        out=csv.writer(f,delimiter='\t',lineterminator='\n')
        out.writerow('題號 書名 原圖頁 卡片 行號 現字 Gemini讀字 Gemini意見 同框首題 原圖路徑'.split())
        out.writerows(rows)
if __name__=='__main__':run(*sys.argv[1:])
