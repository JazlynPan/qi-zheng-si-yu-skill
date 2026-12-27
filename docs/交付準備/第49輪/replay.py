"""僅重現公開查詢。限定輸入雜湊、腳本及參數，不透過 shell 執行試算表。"""
import csv
import hashlib
import json
from pathlib import Path
import shlex
import subprocess
import sys

here = Path(__file__).resolve().parent
skill = here.parents[2] / 'qi-zheng-si-yu'
src = here / '搜尋實驗.tsv'
if hashlib.sha256(src.read_bytes()).hexdigest() != 'aa774009c794e12f72344f49bf1186b0dd4210bafe3ad3263732be0ff1596b3f':
    raise ValueError('查詢表版本不同')
jobs = []
for row in list(csv.reader(src.read_text().splitlines(), delimiter='\t'))[1:]:
    for method, cmd in zip(['一般','條件','別名','限定書'], row[5:9]):
        if cmd.startswith('python scripts/search.py '):
            jobs.append([row[0], row[1], method, cmd])
for i, (q, args) in enumerate([
    ('Q44-01','--conditions 恩 用 仇 難'),
    ('Q44-24','倒限 --id caba695f0ccb70b9'),
    ('Q44-24','救 --id caba695f0ccb70b9'),
    ('Q45-02','--conditions 軫水 孛羅'),
    ('Q45-02','--conditions 軫水 土計 --id 8bc277d8f8181f65'),
    ('Q45-03','夜生 --id 4f8021a656dbe5a9'),
], 1):
    jobs.append([f'補{i}', q, '對照', 'python scripts/search.py '+args+' --evidence'])


def run(job):
    key, q, method, cmd = job
    args = shlex.split(cmd)[2:]
    proc = subprocess.run([sys.executable, '-B', 'scripts/search.py', *args], cwd=skill,
                          text=True, capture_output=True)
    hits = list(map(json.loads, proc.stdout.splitlines()))
    marks = []
    for n, hit in enumerate(hits, 1):
        for s in hit.get('引文', []):
            for token in ('災星在強宮','有殺而無刃','孛羅並臨','若是方主','此星若是三方主'):
                if token in s.get('文字',''):
                    marks.append(f"{n}.{token}@{s['書名']}#{s['起行']}")
    return [key,q,method,cmd,proc.returncode,len(hits),
            '、'.join(x['id'] for x in hits), '、'.join(marks),proc.stderr.strip().split('\n')[-1] or '無']


if __name__ == '__main__':
    with (here/'重現.tsv').open('w',encoding='utf-8',newline='') as f:
        writer = csv.writer(f,delimiter='\t',lineterminator='\n')
        writer.writerow(['編號','題號','模式','命令','退出碼','回傳張數','依序卡號','五個短語命中位置（限引文）','錯誤'])
        writer.writerows(map(run,jobs))
