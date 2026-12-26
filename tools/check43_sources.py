"""從倉庫根目錄執行，依序傳入唐·洞微歌、太黅、七政四餘命學的同版 PDF。"""
import csv
import hashlib
import json
import re
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

from opencc import OpenCC

books = ['唐：洞微歌', '太黅', '七政四餘命學']
files = dict(zip(books, map(Path, sys.argv[1:]), strict=True))
ledger = Path('docs/來源清單.md').read_text().splitlines()
for book, path in files.items():
    row, = (line for line in ledger if line.startswith('|'+book+'|'))
    assert hashlib.sha256(path.read_bytes()).hexdigest() in row, book

@lru_cache(None)
def page(book, n):
    p = str(n)
    raw = subprocess.check_output(['pdftotext','-layout','-f',p,'-l',p,str(files[book]),'-'])
    return re.sub(r'\s+', '', raw.decode())

log = json.loads(Path('docs/勘校修訂/第43輪/三十段.json').read_text())
cc = OpenCC('t2s')
records = []
for change in log['修訂']:
    text = change['新段']
    header, body = text.split('\n\n',1)
    book = header.split('》')[0][1:].replace('唐·','唐：')
    assert '第'+change['頁碼'] in header
    chunks = change['證據']
    expected = ''
    for chunk in chunks:
        n, raw, trad = chunk['頁'], chunk['原句'], chunk['繁體']
        src = page(book, n)
        assert raw in src and cc.convert(raw)==cc.convert(trad)
        expected += (f'【第{n}頁】' if len(chunks)>1 else '')+trad
        records.append([change['組號'],change['定位'],book,n,src.index(raw)+1,raw,trad])
    assert expected == body.replace('\n','')
with Path('docs/階段3協作/第43輪/原頁核對.tsv').open('w') as f:
    w = csv.writer(f,delimiter='\t',lineterminator='\n')
    w.writerow(['組號','卡片ID@起行','帳本書名','實頁','去空白後起字','原頁連續文字','入卡繁體'])
    w.writerows(records)
print(len(records),'段連續引文',page.cache_info().misses,'實頁')
