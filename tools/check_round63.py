"""比對外部 Horosa 兩份公開測試資料，輸出分開的 --plan 輸入。"""
import gzip
import json
import sys
from pathlib import Path

names = dict(zip('太陽 太陰 水星 金星 火星 木星 土星 計都 羅睺 紫炁 月孛'.split(),
                 '日 月 水 金 火 木 土 计都 罗睺 紫气 暗月'.split()))


def verify(d, snapshot, calendar):
    birth = d['出生資訊']
    center = d['命身宮度']
    records = d['星曜宿度與動態']
    if set(records) != set(names):
        raise ValueError('十一星不齊')
    for field, pillar in zip('年月日時', ['year','month','day','time']):
        for key, part in [('干','stem'), ('支','branch')]:
            if birth[field+key] != calendar['bazi'][pillar][part]['cell']:
                raise ValueError(field+key)
    for field in '命身':
        if field+'度宿主：'+center[field+'度'] not in snapshot:
            raise ValueError(field+'度')
    for star, x in records.items():
        pos = x['宮位']
        item = f"{names[star]} {x['宿內度']}˚{x['宿']}{x['宿內分']}分"
        if star not in d['落星'][pos] or not any(
                row.startswith('| '+pos[0]+'—') and item in row for row in snapshot.splitlines()):
            raise ValueError(item)
        label = {'紫炁':'炁','月孛':'孛'}.get(star,names[star][0])
        if not any(row.startswith(f'| {label} | {pos[0]} |') and
                   row.endswith(' | '+x['速度態']+' |') for row in snapshot.splitlines()):
            raise ValueError(star+'速度態')
    return dict(盤別='個人本命',落星=d['落星'],月份=birth['月干']+birth['月支']+'月',
                **{k:birth[k] for k in ['年干','年支','晝夜','時辰','節氣']},
                **{k:v for k,v in center.items() if not k.endswith('度宿')},
                星曜宿度={k:dict(宿=v['宿'],度=v['宿內十進位度']) for k,v in records.items()},
                遲留逆伏='、'.join(k+v['速度態'] for k,v in records.items()))


if __name__ == '__main__':
    _, src, first, second, dest = sys.argv
    a = json.loads(Path(first).read_bytes())
    with gzip.open(second) as f:
        b = json.load(f)
    eq = b['cases']['guolao_eq']
    lunar, = [b['responses'][k] for k in eq['calls'] if 'nongli' in k and '1990' in k]
    cases = {d['案例編號']:d for d in json.loads(Path(src).read_bytes())['實盤清單']}
    for year, sample, calendar in [(2028,a,a['nongli_natal']), (1990,eq,lunar)]:
        chart = verify(cases[f'R63-HOROSA-{year}'], sample['live_snapshot_text'], calendar)
        Path(dest, f'{year}.json').write_text(json.dumps(chart,ensure_ascii=False,indent=2))
        print(year,'四柱、命身宿度、十一星落宮及宿度分、速度態吻合')
