"""在乾淨目錄以獨立 Python 行程測試已解壓的 Skill，開發端需 js-tiktoken。"""
import csv
import hashlib
import json
from pathlib import Path
import sqlite3
from statistics import median
import subprocess
import sys
import tempfile
from time import perf_counter

QUERIES = [
    '命宮',
    '命宮 --evidence --limit 1',
    '命宮 --evidence --limit 5',
    '命宮無星 --evidence --limit 1',
    '--conditions 身宮 逆數 --evidence --limit 2',
    '《天星選擇秘旨》第47頁附圖 --evidence --limit 1',
    '--cases 太陰 命宮 --evidence --limit 1',
    '同類 --id 6e15b8901b219e1f --evidence',
]


def tokens(texts):
    js = """
    const enc = require('js-tiktoken').getEncoding('o200k_base')
    const data = JSON.parse(require('fs').readFileSync(0, 'utf8'))
    console.log(JSON.stringify(data.map(s => enc.encode(s).length)))
    """
    return json.loads(subprocess.check_output(
        ['node', '-e', js], input=json.dumps(texts).encode()))


def main(skill, out):
    db = (skill / 'index/search.sqlite').as_uri() + '?mode=ro&immutable=1'
    with sqlite3.connect(db, uri=True) as conn:
        if conn.execute('pragma quick_check').fetchall() != [('ok',)]:
            raise ValueError('索引損壞')
    entry = (skill / 'SKILL.md').read_text(encoding='utf-8')
    texts = [entry.split('---', 2)[1].strip(), entry]
    timings = {q: [] for q in QUERIES}
    outputs = {}
    with tempfile.TemporaryDirectory() as work:
        for i in range(5):
            for q in QUERIES[i:] + QUERIES[:i]:
                cmd = [sys.executable, '-IB', str(skill / 'scripts/search.py'), *q.split()]
                start = perf_counter()
                raw = subprocess.check_output(cmd, cwd=work)
                timings[q].append(round(1000 * (perf_counter() - start), 2))
                if raw != outputs.setdefault(q, raw):
                    raise ValueError(f'同查詢輸出不同 {q}')
    rows = []
    for q, raw in outputs.items():
        hits = [json.loads(line) for line in raw.splitlines()]
        if not hits:
            raise ValueError(f'未命中 {q}')
        paths = list(dict.fromkeys(hit['檔案路徑'] for hit in hits))
        texts.extend([raw.decode(), '\n'.join((skill / p).read_text(encoding='utf-8')
                                            for p in paths[:5])])
        rows.append([q, len(paths), *timings[q], median(timings[q]), hashlib.sha256(raw).hexdigest()])
    meta, body, *counts = tokens(texts)
    out.mkdir(parents=True, exist_ok=True)
    with (out / '試裝量測.tsv').open('w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f, delimiter='\t', lineterminator='\n')
        writer.writerow(['參數', '主卡數', *[f'第{i}次ms' for i in range(1, 6)],
                         '中位ms', '輸出SHA256', '常駐token', '入口全文token',
                         '輸出token', '入口加輸出token', '入口加前五主卡全文token'])
        for i, row in enumerate(rows):
            size, cards = counts[i*2:i*2+2]
            writer.writerow([*row, meta, body, size, body + size, body + cards])


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve(), Path(sys.argv[2]))
