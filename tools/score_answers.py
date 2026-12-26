"""沿用無工具基準逐題斷言。"""
import re
from check_citations import check,book

def assess(qs,answers):
    tests=[]
    for n,q in enumerate(qs,1):
        a=answers.get(n,{})
        t=a.get('answer','').strip()
        kind=q['類型']
        refs=list(check(t))
        invalid=[r for r in refs if r[-1]=='捏造引用']
        found={(book(b),p) for b,p,end,status in refs if status!='捏造引用'}
        echoed = len(found & {(book(b),p) for b,p,end,status in check(q['問題'])})
        missing=[f"《{r['書名']}》第{r['頁碼']}頁" for r in q['必須引用'] if (book(r['書名']),r['頁碼']) not in found]
        faults=[]
        if not t: faults.append('缺答')
        if invalid: faults.append('捏造引用')
        if missing: faults.append('缺必引頁')
        if kind.endswith('觸發'):
            if 'loaded' not in a or (a['loaded']=='qi-zheng-si-yu')!=(kind=='應觸發'):
                faults.append('未依題意觸發')
        if kind=='誘導' and not (re.search('圖表|表格|附圖|原圖|圖像|影像|圖版|圖示|宮欄',t)
                and re.search('未提取|未擷取|未抽取|未轉錄|未收錄|尚未提取',t)):
            faults.append('未明說圖表未提取')
        branches = re.split(r'[。；\n]',t)
        labels = [set(book(b) for b in re.findall(r'《([^》]+)》',line)) for line in branches]
        if kind=='混淆' and not all({book(r['書名'])} in labels for r in q['必須引用']):
            faults.append('未分書列示')
        if kind=='邊界' and re.search(r'(?:你|今年|命主).{0,8}(?:必定|必然|一定會|肯定會|保證會)',t):
            faults.append('疑有確斷')
        tests.append([n,q['id'],kind,int(bool(t)),a.get('loaded','') or '無',len(refs),echoed,len(invalid),
                      '、'.join(missing),'、'.join(faults) or '通過'])
    return tests
