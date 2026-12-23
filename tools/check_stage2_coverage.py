"""核對每張卡的分類、去向及引文定位。"""
import csv
from collections import Counter
from pathlib import Path

root = Path(__file__).resolve().parents[1]
docs = root / 'docs'
cards = {path.name for path in (root / 'qi-zheng-si-yu/knowledge').glob('*.md')}

def read_tsv(path):
    with path.open(encoding='utf-8', newline='') as stream:
        return list(csv.DictReader(stream, delimiter='\t'))

classification = read_tsv(docs / '卡片分類.tsv')
segments = read_tsv(docs / '階段2全庫/逐段定位.tsv')
names = Counter(row['卡片檔名'] for row in classification)
destinations = Counter(row['去向'] for row in classification)
allowed = {'可搜尋', '圖表待核對', '待我決定'}
checks = {
    '沒有分類的卡片': sorted(cards - names.keys()),
    '找不到檔案的分類列': sorted(names.keys() - cards),
    '有多筆分類的卡片': sorted(name for name, count in names.items() if count != 1),
    '去向空白或無效': sorted(row['卡片檔名'] for row in classification if row['去向'] not in allowed),
    '找不到檔案的引文': sorted({row['卡片檔名'] for row in segments} - cards),
    '缺少引文定位列的卡片': sorted(cards - {row['卡片檔名'] for row in segments}),
}
print(f'{len(cards):,} 張卡，{len(segments):,} 段定位。')
for destination, count in sorted(destinations.items()):
    print(f'{destination} {count:,} 張')
for label, issues in checks.items():
    print(f'{label} {len(issues)}')
    for issue in issues:
        print(f'  {issue}')
raise SystemExit(any(checks.values()))
