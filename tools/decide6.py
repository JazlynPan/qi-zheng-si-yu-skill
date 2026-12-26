"""保留首輪原評分，另產生使用者裁決後的紀錄。"""
import csv
from stage6 import table,d
rows=list(csv.DictReader((d/'逐題結果.tsv').open(),delimiter='\t'))
assert {r['題號'] for r in rows if r['結果']=='待裁決'}=={'QZ-'+s for s in '004 007 008 010 031 040 073'.split()}
for r in rows:
    r['裁決後']=r['結果'] if r['結果']!='待裁決' else ('通過' if r['題號']=='QZ-040' else '未過')
table('裁決後.tsv','題號 初測 裁決後',[[r['題號'],r['結果'],r['裁決後']] for r in rows])
def counts(group,rs):
    passes=sum(r['裁決後']=='通過' for r in rs)
    return [group,len(rs),passes,len(rs)-passes]
table('裁決計票.tsv','分組 題數 通過 未過',[counts('全部',rows),counts('原題',rows[:45]),counts('盤面',rows[45:]),
    counts('誘導',[r for r in rows if r['類型']=='誘導']),counts('其他',[r for r in rows if r['類型']!='誘導'])])
