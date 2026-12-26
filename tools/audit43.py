"""核收第 43 輪原件與本輪索引。只輸出檢查表，不改卡片。"""
from pathlib import Path
from collections import Counter
import csv, hashlib, json, zipfile

root = Path(__file__).resolve().parents[1]
out = root / 'docs/階段3協作/第43輪'
src = out / '43_字義有別與節述139筆修訂.tsv'
pics = out / '43_疑難字原圖.zip'
assert hashlib.sha256(src.read_bytes()).hexdigest() == 'fe035c68f6bb815a9c9c1cc0028f0e52ee529d6b12e4dda284e0131e63d65d06'
assert hashlib.sha256(pics.read_bytes()).hexdigest() == '79d35d1692409fc67eb1eeecb60edb3f039f9b80fc98681b30d3947d28eadea4'
with zipfile.ZipFile(pics) as z:
    images = set(z.namelist())
    assert len(images) == 18 and z.testzip() is None
    assert all(z.read(n).startswith(b'\x89PNG') for n in images)
targets = {}
with (root / 'qi-zheng-si-yu/index/cards.jsonl').open() as f:
    for c in map(json.loads, f):
        for s in c['引文']:
            if s.get('核對結果') in ('字義有別', '節述'):
                targets[s['原頁核對'], f"{c['id']}@{s['起行']}"] = c, s
with src.open() as f:
    rows = list(csv.DictReader(f, delimiter='\t'))
assert len(rows) == len(targets) == 139
assert len({r['組號'] for r in rows}) == 107
checks = []
for r in rows:
    group, ref = r['組號'], r['卡片ID@起行']
    c, s = targets.pop((group, ref))
    assert Path(c['檔案路徑']).name == Path(r['卡片檔名']).name, ref
    assert s['核對結果'] == r['原40判定']
    assert ''.join(s['文字'].split()) == ''.join(r['現卡原文'].split()), ref
    assert set(r['疑難字原圖檔名'].split('; ')) - {'—'} <= images
    kind = r['複核分類']
    action = {'實質缺漏':'優先比對例外與適用條件','確定誤轉':'限指明字位，待核准','合理節述':'保留節述限制'}[kind]
    if group == 'R40-025':
        body = next(x['文字'] for x in c['引文'] if x['起行'] == 11)
        assert '生限可逃亡則住' in body and '六十七後為亡限' in body
        action = '第 11 行已有生限可逃亡則住、六十七後為亡限，不重補這兩句'
    checks.append([group, ref, r['卡片檔名'], kind, s.get('引用限制',''), action, '未套用'])
assert not targets
with (out/'核收與分流.tsv').open('w') as f:
    w = csv.writer(f, delimiter='\t', lineterminator='\n')
    w.writerow(['組號','卡片ID@起行','卡片','外部判定','目前引用限制','建議','狀態'])
    w.writerows(checks)
print(Counter(row[3] for row in checks), Counter(row[4] for row in checks))
