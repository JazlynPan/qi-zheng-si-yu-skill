"""執行公開查詢及限制檢查，不使用評測題。"""
from pathlib import Path
import json, subprocess, sys, tempfile

root=Path(__file__).resolve().parents[1]
skill=root/'qi-zheng-si-yu'
checks=[]

def run(*args):
    with tempfile.TemporaryDirectory() as d:
        output=subprocess.check_output([sys.executable,skill/'scripts/search.py',*args],cwd=d,text=True)
    return list(map(json.loads,output.splitlines()))

def first(q,*args):
    return run(q,*args,'--evidence','--limit','1')[0]['引文'][0]

def check(name,ok):
    checks.append((name,int(bool(ok))))

check('預設十筆',len(run('命宮'))==10)
check('引文至多五卡',len(run('命宮','--limit','12','--evidence'))==5)
s=first('《璇璣抉微》四元','--id','e3022b144161ad63')
check('限定卡片與原書',s['定位']=='9—9頁' and '仁元年干取' in s['文字'])
check('指定其他卡不回傳',not run('《璇璣抉微》四元','--id','6e15b8901b219e1f','--evidence'))
for book,p,line,term in [('三臺',113,21,'同類為恩'),('司臺',150,33,'同類為忌')]:
    s=first('《'+book+'》'+term,'--id','6e15b8901b219e1f')
    check(book+'同類條文分列',s['起行']==line and s['定位']==f'{p}—{p}頁' and term in s['文字'])
s=first('唐沈芝雲拱卬')
check('只供定位不回正文','只供定位' in s['引用限制'] and '文字' not in s)
s=first('三緊位')
check('節述保留警示','節述' in s['引用限制'])
s=first('七政之','--id','cb2a380189b84d8a')
check('圖表不回傳推測值','文字' not in s and s['說明']=='原文為圖表，內容未提取')
cases=run('--cases','太陰','命宮','--evidence')
check('命例同段共現',0<len(cases)<=5 and all(c['類別']=='命例' and not c.get('範圍提醒') and
      any('太陰' in t and '命宮' in t for s in c['引文'] for t in s.get('文字','').splitlines()) for c in cases))
s=first('《唐·洞微歌》計都','--id','efa66b37c1f1a406')
check('長卡僅列含詞段',s.get('文字') and '節選提醒' in s and all('計都' in line for line in s['文字'].splitlines()))
refs={str(p.relative_to(skill)) for d in ('references','index') for p in (skill/d).iterdir() if p.is_file() and p.name!='.gitkeep'}
check('參考檔直連',all(']('+p+')' in (skill/'SKILL.md').read_text() for p in refs))
out=root/'docs/階段5/功能檢查.tsv'
out.write_text('項目\t通過\n'+''.join(f'{k}\t{v}\n' for k,v in checks))
print(len(checks),'項，未過', [k for k,v in checks if not v])
sys.exit(int(not all(v for _,v in checks)))
