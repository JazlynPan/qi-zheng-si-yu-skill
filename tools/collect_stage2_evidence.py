"""合併階段二雙書差異的原頁定位和補頁紀錄。"""
import csv
from pathlib import Path

folder = Path(__file__).resolve().parents[1] / 'docs/階段2全庫'

def rows(pattern):
    path, = folder.glob(pattern)
    with path.open(encoding='utf-8', newline='') as stream:
        return list(csv.DictReader(stream, delimiter='\t'))

pairs = {r['題號']: r for r in rows('跨書差字複核.tsv')}
expected = {r['題號'] for n in (15, 16) for r in rows(f'第{n}輪-*.tsv')
            if r['分類'] == '條件或結論不同'}
supplements = {}
for number in (18, 19, 20):
    for r in rows(f'第{number}輪-*items*.tsv'):
        if r['狀態'] == '已核':
            key = r['題號'], r['側別']
            assert key not in supplements and r['書名'] == pairs[key[0]][key[1]+'書'], key
            supplements[key] = (r['PDF實頁'], r['最短原句'], f'第{number}輪補頁')

result = []
for row in rows('第十五輪75筆原頁查核.tsv') + rows('第十六輪122筆原頁查核.tsv'):
    number = row['題號']
    pair = pairs[number]
    status = '節錄省略，撤出衝突候選' if number == 'P0074' else '分書保留，待判差異性質'
    record = [number, status]
    for side in '甲乙':
        assert pair[side+'書'] == row[side+'書']
        page, quote, method = (row[side+k] for k in ('命中PDF頁', '候選引文', '文字層比對'))
        if method == '缺帳本同版PDF':
            page, quote, method = supplements.pop((number,side))
        assert page and quote and '待核' not in page, number
        record.extend([pair[side+'卡'],pair[side+'起行'],row[side+'書'],page,quote,method])
    result.append(record)

assert not supplements and len(result) == len(expected) == 197
assert {r[0] for r in result} == expected
with (folder/'197題雙書證據總表.tsv').open('w', encoding='utf-8', newline='') as stream:
    writer = csv.writer(stream, delimiter='\t', lineterminator='\n')
    writer.writerow(['題號','處置']+[s+k for s in '甲乙' for k in ('卡','起行','書','定位頁','候選節錄','證據來源')])
    writer.writerows(result)
print(len(result), '題，兩側定位均齊全')
