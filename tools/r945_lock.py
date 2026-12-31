"""R94.5 預測端。只包裝凍結版的程式分層，不讀答案、不評分、不破平手。"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
BASE = '08cd450bad9b4a81e5bcc21ec5e40086d90b43fe'
INPUT = 'R94.5-A-v1'
ENGINE = ('qi-zheng-si-yu/scripts', 'qi-zheng-si-yu/data', 'qi-zheng-si-yu/index/cards.jsonl',
          'tools/r93_compare.py', 'tools/r93_matrix.py', 'tools/r94_matrix.py')
DOMAINS = {'事業':'官祿', '官祿':'官祿', '婚姻':'夫妻', '夫妻':'夫妻', '財帛':'財帛', '田宅':'田宅'}
BIRTH = {'local', 'timezone', 'event_timezone', 'lat', 'lon', 'time_basis', 'day_start',
         'shen_method', 'tongxian_base', 'xiaoxian_handover'}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'),
                      allow_nan=False).encode('utf-8')


def frozen():
    """只核對引擎的工作樹與基準，允許分支新增本輪工具、測試及文件。"""
    def git(*args):
        return subprocess.check_output(['git', *args], cwd=ROOT)
    git('merge-base', '--is-ancestor', BASE, 'HEAD')
    git('diff', '--quiet', '--no-ext-diff', BASE, '--', *ENGINE)
    if git('ls-files', '--others', '--exclude-standard', '--', *ENGINE):
        raise ValueError('引擎有額外未追蹤檔案')
    return dict(判斷版本=BASE, 鎖稿腳本SHA256=sha(Path(__file__).read_bytes()))


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError('JSON 欄位重複')
    return result


def parse(raw, expected=None):
    if expected is not None and sha(raw) != expected:
        raise ValueError('輸入檔 SHA-256 不符')
    obj = json.loads(raw.decode('utf-8'), object_pairs_hook=unique)
    if (not isinstance(obj, dict) or obj.get('schema') != INPUT
            or set(obj) - {'schema', 'cases', 'windows_sha256', 'truth_sha256'}):
        raise ValueError('只接受 R94.5-A-v1 匿名預測欄位')
    cases = obj.get('cases')
    if not isinstance(cases, list) or not 20 <= len(cases) <= 30:
        raise ValueError('前導須統一交付 20–30 案')
    ids, births, windows = set(), set(), []
    for i, row in enumerate(cases, 1):
        if not isinstance(row, dict) or set(row) != {'id','domain','event_definition','years','birth'}:
            raise ValueError(f'第 {i} 案欄位不符')
        code, years, data = row['id'], row['years'], row['birth']
        if not isinstance(code, str) or not re.fullmatch('[A-Za-z0-9_-]{1,48}', code) or code in ids:
            raise ValueError(f'第 {i} 案匿名編號無效或重複')
        ids.add(code)
        event = row['event_definition']
        if row['domain'] not in DOMAINS or not isinstance(event, str) or not event.strip():
            raise ValueError(f'第 {i} 案須明列單一題域與事件')
        if (not isinstance(years, list) or len(years) != 5
                or any(type(n) is not int or not 2 <= n <= 9997 for n in years)
                or years != list(range(years[0], years[0]+5))):
            raise ValueError(f'第 {i} 案須依序提供五個連續候選年')
        if (not isinstance(data, dict) or not BIRTH <= set(data) <= BIRTH | {'gender'}
                or not data['event_timezone'] or data['event_timezone'] == 'unspecified'):
            raise ValueError(f'第 {i} 案須使用 R92.2 出生輸入及明示事件時區')
        key = (data['local'], data['timezone'], data['lat'], data['lon'])
        if key in births:
            raise ValueError(f'第 {i} 案出生輸入重複，請出題端核查獨立性')
        births.add(key)
        windows.append([code, years])
    hashes = dict(輸入檔SHA256=sha(raw), windows_sha256=sha(encode(windows)))
    if 'windows_sha256' in obj and obj['windows_sha256'] != hashes['windows_sha256']:
        raise ValueError('候選窗 SHA-256 不符')
    if 'truth_sha256' in obj:
        digest = obj['truth_sha256']
        if not isinstance(digest, str) or not re.fullmatch('[0-9a-f]{64}', digest):
            raise ValueError('出題端承諾值格式不符')
        hashes['truth_sha256'] = digest  # 只轉錄出題端的摘要，不能在此核真值。
    return cases, hashes


def partition(layers, years):
    """每年須出現恰一次。排序只穩定同層序列化，不拆同層。"""
    if not isinstance(layers, list) or not layers or any(
            not isinstance(group, list) or not group or any(type(n) is not int for n in group)
            for group in layers):
        raise ValueError('缺層或空層')
    if sorted(n for group in layers for n in group) != sorted(years):
        raise ValueError('層序缺年、重年或越窗')
    return [sorted(group) for group in layers]


def ranks(layers, years):
    out, start = [], 1
    for level, group in enumerate(partition(layers, years), 1):
        out.append(dict(層序=level, 名次起=start, 名次迄=start+len(group)-1, 年份=group))
        start += len(group)
    return out


def assemble(years, a2, trial, reasons):
    """精修只替換 A2 第一層。其餘層逐層原封接回。"""
    out = dict(原路早篩=None, 新路早篩=None, 稽核=dict(A2=a2, 新路全窗=None),
               人工破平手=None, 缺項=list(reasons))
    if not a2:
        if not reasons:
            raise ValueError('無 A2 且缺少不排序原因')
        return dict(out, 狀態='程式未排')
    base = partition(a2, years)
    if sorted(trial['A2']) != base[0]:
        raise ValueError('兩套流程未共用 A2 首層')
    layers = trial['分層']
    out['缺項'].extend(trial['待核'])
    if layers is None:
        if not trial['待核']:
            raise ValueError('無精修且缺少待核原因')
        # 沿用 R93 缺項只報原序，明示未精修。沒有全窗結果可供稽核。
        for key in ('原路早篩', '新路早篩'):
            out[key] = ranks(base, years)
        return dict(out, 狀態='未精修，僅列A2')
    if trial['待核']:
        raise ValueError('精修與停排狀態矛盾')
    for key in ('原路早篩', '新路早篩'):
        first = partition(layers[key], base[0])
        out[key] = ranks(first + base[1:], years)
    out['稽核']['新路全窗'] = ranks(layers['新路全窗'], years)
    return dict(out, 狀態='已分層')


def predict(row):
    if __package__:
        from . import r94_matrix as matrix
    else:
        import r94_matrix as matrix
    import palace_routes
    domain = DOMAINS[row['domain']]
    years = row['years']
    packet = matrix.generate((row['id'], row['birth'], years[0]))
    chart, _, _, comparison, _ = packet
    cfg = chart['config']
    if cfg['tai_sui_boundary'] != 'lichun':
        raise ValueError('年界偏離基準')
    annual = matrix.ab.build(*packet)
    routed = palace_routes.build(*packet, annual)['各宮'][domain]
    q = comparison['宮位層'][domain]
    trial = routed['各年界'].get('lichun')
    a2 = [x['年份'] for x in q['各年界查證順序'].get('lichun', [])]
    reasons = list(routed['不排序原因'])
    if q.get('未列入段'):
        reasons.append('有未列入段')
        if set(years) - {year for layer in a2 for year in layer}:
            # 缺整年時不可拿四年結果填五年次序，保留未排狀態與完整候選窗。
            reasons.append('A2 未涵蓋五年')
            a2 = []
    if annual['限度缺口']:
        reasons.append('移動限度有缺口')
    if not chart.get('晝夜'):
        reasons.append('晝夜未定')
    if any(d['待核'] for d in chart['timeline']['排盤紀錄']['行度細節'].values()):
        reasons.append('遲留伏分星門檻未齊')
    if domain == '夫妻' and 'gender' not in row['birth']:
        reasons.append('未指定性別分支')
    if trial and trial['分層'] is not None:
        old = comparison['首層精修研究']['各宮'][domain]['lichun']['細分']
        if trial['分層']['原路早篩'] != old['精確交會']:
            raise ValueError('R93 對照與凍結輸出不符')
    return dict(**assemble(years, a2, trial, reasons),
                年界政策=dict(候選年='案定事件時區公曆年', 太歲=cfg['tai_sui_boundary'],
                          大限=cfg['limit_year_boundary'], 小限=cfg['xiaoxian_handover']),
                排盤版本=chart['timeline']['排盤紀錄']['版本'])


def lock(raw, expected=None):
    version = frozen()
    cases, hashes = parse(raw, expected)
    output = []
    for i, row in enumerate(cases, 1):
        try:
            result = predict(row)
        except (KeyError, ValueError, TypeError, OverflowError):
            raise ValueError(f'第 {i} 案輸入或引擎分層異常，整批未鎖稿') from None
        item = dict(匿名編號=row['id'], 題域=DOMAINS[row['domain']], 事件定義=row['event_definition'],
                    候選窗=row['years'], **result)
        output.append(dict(**item, SHA256=sha(encode(item))))
    if frozen() != version:
        raise ValueError('執行中版本有變動')
    return encode(dict(schema='R94.5-lock-v1', 版本=version, **hashes, 案例=output)) + b'\n'


def publish(path, payload):
    """完整驗證後才寫入。硬連結拒絕覆寫，摘要含檔尾換行。"""
    digest = sha(payload)
    receipt = path.with_name(path.name+'.sha256')
    if '\n' in path.name or '\\' in path.name or '\r' in path.name:
        raise ValueError('檔名不能寫入校驗清單')
    with tempfile.TemporaryDirectory(dir=path.parent) as directory:
        tmp = Path(directory)
        (tmp/'lock').write_bytes(payload)
        (tmp/'receipt').write_bytes(f'{digest}  {path.name}\n'.encode('utf-8'))
        for file in (tmp/'lock', tmp/'receipt'):
            file.chmod(0o400)
        os.link(tmp/'lock', path)
        try:
            os.link(tmp/'receipt', receipt)
        except OSError:
            path.unlink()
            raise
    return digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--expect-sha256', help='出題端提供的 A 包原檔 SHA-256')
    args = parser.parse_args()
    if args.output.exists() or args.output.with_name(args.output.name+'.sha256').exists():
        parser.error('鎖稿或校驗檔已存在，拒絕覆寫')
    try:
        print(publish(args.output, lock(args.input.read_bytes(), args.expect_sha256)))
    except (ValueError, TypeError, OSError, subprocess.CalledProcessError) as exc:
        sys.exit('未鎖稿，請核對版本或輸入。' + str(exc))


if __name__ == '__main__':
    main()
