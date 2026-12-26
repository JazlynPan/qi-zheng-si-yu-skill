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
log = json.loads((root / 'docs/勘校修訂/第43輪/三十段.json').read_text())
fixes = {(r['組號'],r['定位']): r for r in log['修訂']}
targets = {}
with (root / 'qi-zheng-si-yu/index/cards.jsonl').open() as f:
    for c in map(json.loads, f):
        for s in c['引文']:
            if s.get('核對結果') in ('字義有別', '節述') or (s.get('原頁核對'), f"{c['id']}@{s['起行']}") in fixes:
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
    assert set(r['疑難字原圖檔名'].split('; ')) - {'—'} <= images
    kind = r['複核分類']
    fix = fixes.pop((group,ref),None)
    if fix:
        assert r['原40判定']=='節述' and kind in ('實質缺漏','確定誤轉')
        assert s['核對結果']=='原頁已修復' and s['狀態']=='可搜尋' and '引用限制' not in s
        assert s['文字']==fix['新段'] and s['定位']==fix['頁碼']
        assert fix['卡片']==r['卡片檔名']
        before = fix['舊段']
        action = '只修核心概念，使用規則保留' if group=='R40-025' else '依原頁修復'
        if group=='R40-096':
            assert '木制箕水' in s['文字'] and '木製箕水' not in s['文字']
    else:
        assert s['核對結果']==r['原40判定']
        before = s['文字']
        action = '維持限制'
        assert s['引用限制']==('節述，不得冒充原句' if kind=='合理節述' else '字義待校，只供定位，不可據以回答')
    assert ''.join(before.split())==''.join(r['現卡原文'].split())
    checks.append([group, ref, r['卡片檔名'], kind, s.get('引用限制','—'),action,s['定位']])
assert not targets and not fixes
assert Counter(row[4] for row in checks)=={'—':30,'節述，不得冒充原句':19,'字義待校，只供定位，不可據以回答':90}
for path, history in log['全文'].items():
    for side in '新舊':
        assert hashlib.sha256(history[side+'全文'].encode()).hexdigest()==history[side+'SHA256']
    text = history['舊全文'].splitlines(True)
    for r in log['修訂']:
        if r['卡片']!=path:
            continue
        pos = int(r['定位'].split('@')[1])-1
        stop = pos+len(r['舊段'].splitlines())
        assert ''.join(text[pos:stop])==r['舊段']+'\n'
        text[pos:stop]=(r['新段']+'\n').splitlines(True)
    assert ''.join(text).encode()==(root/path).read_bytes()==history['新全文'].encode()
with (out/'核收與分流.tsv').open('w') as f:
    w = csv.writer(f, delimiter='\t', lineterminator='\n')
    w.writerow(['組號','卡片ID@起行','卡片','外部判定','目前引用限制','處置','現頁碼'])
    w.writerows(checks)
print(Counter(row[3] for row in checks), Counter(row[4] for row in checks))
