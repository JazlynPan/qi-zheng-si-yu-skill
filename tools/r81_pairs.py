"""R81 私測。僅比較同盤不同輸入的事實與已鎖定的選年，不自動推斷事件。"""
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'qi-zheng-si-yu/scripts'))
import timeline_calc as timeline


def fixed(row):
    base = {k:v for k,v in row.items() if k not in ('已接入流曜','流曜已接入','情境')}
    base['情境'] = []
    for case in row['情境']:
        item = {k:v for k,v in case.items() if k not in ('流曜','交界事實','限主四動')}
        item['限主四動'] = [e for e in case.get('限主四動',[]) if e['層']=='原']
        base['情境'].append(item)
    return base


def facts(chart, start, local=False):
    line = chart['timeline']
    if {'transit_planets','transit_stars','target_year','elapsed_years','tai_sui_branch'} & line.keys():
        raise ValueError('須使用未指定特定年份的本命輸入')
    if type(start)!=int or type(line.get('birth_year'))!=int or start<line['birth_year']:
        raise ValueError('年份窗或出生年無效')
    rows = timeline.scan_years(chart,start,start+4,local_ephemeris=local)
    for row in rows:
        if not row['情境'] or not all('大限' in s for s in row['情境']):
            raise ValueError('年份窗內有缺限年')
        if row['流曜已接入'] != local:
            raise ValueError('流曜狀態不符')
    return rows


def paired(chart,start):
    baseline = facts(chart,start)
    added = facts(chart,start,True)
    if list(map(fixed,baseline))!=list(map(fixed,added)):
        raise ValueError('兩組本命、行限或原守事實不一致')
    return baseline,added


def score(windows,baseline,added,actual):
    if not windows or any(set(x)!=set(windows) for x in (baseline,added,actual)):
        raise ValueError('配對不完整')
    result = {}
    for key,start in windows.items():
        years = [x[key] for x in (baseline,added,actual)]
        if type(start)!=int or any(type(y)!=int or not start<=y<=start+4 for y in years):
            raise ValueError('每案須選窗內唯一整年')
        errors = [abs(y-years[2]) for y in years[:2]]
        result[key]=dict(絕對年差=errors,精確命中=[int(x==0) for x in errors],
                         一年內=[int(x<=1) for x in errors],誤差縮減=errors[0]-errors[1])
    return result


def load(path,expected):
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError('檔案與事前鎖定雜湊不符')
    def unique(pairs):
        if len(pairs)!=len(dict(pairs)):
            raise ValueError('重複欄位')
        return dict(pairs)
    return json.loads(raw,object_pairs_hook=unique)


if __name__=='__main__':
    args = sys.argv[1:]
    if len(args)!=8:
        sys.exit('依序給定年份窗、基準選年、星曆選年、真值四個 JSON 各自的檔名及鎖定 SHA-256')
    print(json.dumps(score(*(load(*args[i:i+2]) for i in range(0,8,2))),ensure_ascii=False))
