"""核對《書名》第N頁。頁碼存在不代表該頁支持回答。"""
from pathlib import Path
from collections import defaultdict
import json
import re
import sys
from opencc import OpenCC

root = Path(__file__).resolve().parents[1]
convert = OpenCC('t2s').convert
# 帳本題名與卡片題名的同版對照，僅用於頁界核對。
aliases = {'增訂天官五星集腋':'增訂天官五星','袁天罡五星三命指南':'五星三命指南大全',
           '司臺':'司臺曆數袖裡璇璣','三臺':'三臺星平命書正宗'}
def key(title):
    return convert(re.sub(r'[\s·：:—]', '', title))

names = {key(a):key(b) for a,b in aliases.items()}
def book(title):
    b = key(title)
    return names.get(b,b)

pages = {}
for line in (root/'docs/來源清單.md').open():
    fields=line.split('|')
    if len(fields)>5 and fields[4].isdigit():
        pages[book(fields[1])] = int(fields[4])
assert len(pages)==29
cards = defaultdict(set)
for line in (root/'qi-zheng-si-yu/index/cards.jsonl').open():
    for entry in json.loads(line)['引文']:
        if '頁' not in entry['定位']:
            continue
        for a,b in re.findall(r'(\d+)(?:[—–至-](\d+))?',entry['定位']):
            cards[book(entry['書名'])].update(range(int(a),int(b or a)+1))

pattern = re.compile(r'《([^《》\n]+)》[\s，,：:]*第?\s*([0-9０-９]+(?:\s*[、,—–至-]\s*第?\s*[0-9０-９]+)*)\s*[頁页]')
def check(answer):
    for match in pattern.finditer(answer):
        name, sequence = match.groups()
        b = book(name)
        for item in re.split('[、,]',sequence):
            nums = [int(x) for x in re.findall(r'\d+',item)]
            start,end = nums[0],nums[-1]
            if end<start or start<1 or end>pages.get(b,max(cards.get(b,[]),default=0)):
                yield name,start,end,'捏造引用'
                continue
            for n in range(start,end+1):
                state = '卡片有定位' if n in cards.get(b,()) else ('帳本頁內' if b in pages else '捏造引用')
                yield name,n,n,state

if __name__=='__main__':
    for line in sys.stdin:
        print(json.dumps(list(check(line)),ensure_ascii=False))
