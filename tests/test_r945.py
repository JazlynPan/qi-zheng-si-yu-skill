"""R94.5 只用合成資料。檢查層序、預測與稽核分離、批次及鎖稿位元組。"""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

import pytest

from tools import r93_matrix, r945_lock as lock

WINDOW = [2010, 2011, 2012, 2013, 2014]
A2 = [[2010, 2012, 2014], [2011, 2013]]


def trial():
    return dict(A2=A2[0], 待核=[], 分層=dict(
        原路早篩=[[2014, 2012], [2010]], 新路早篩=[[2010], [2012, 2014]],
        新路全窗=[[2013], [2010, 2011, 2012, 2014]]))


def batch(n=20):
    cases = [dict(id=code, domain=r93_matrix.DOMAINS[i%4], event_definition='合成指定事件',
                  years=list(range(start, start+5)), birth=birth)
             for i, (code, birth, start) in enumerate(r93_matrix.inputs()) if i<n]
    return dict(schema=lock.INPUT, cases=cases)


def test_refine_first_restore_a2_tail_and_rank_ranges():
    t = trial()
    before = deepcopy(t)
    out = lock.assemble(WINDOW, A2, t, [])
    assert out['原路早篩']==[
        dict(層序=1, 名次起=1, 名次迄=2, 年份=[2012, 2014]),
        dict(層序=2, 名次起=3, 名次迄=3, 年份=[2010]),
        dict(層序=3, 名次起=4, 名次迄=5, 年份=[2011, 2013])]
    assert out['新路早篩'][-1] == out['原路早篩'][-1]
    assert out['新路早篩'][0]['年份']==[2010]
    assert out['人工破平手'] is None and t==before
    assert '新路全窗' not in out and out['稽核']['新路全窗'][0]['年份']==[2013]
    t['分層']['新路全窗'] = [WINDOW]
    changed = lock.assemble(WINDOW, A2, t, [])
    assert changed.pop('稽核') != out.pop('稽核')
    assert changed==out


def test_distinct_first_partition_lengths_and_later_layers():
    t = trial()
    t['分層']['原路早篩'] = [A2[0]]
    t['分層']['新路早篩'] = [[2012], [2010], [2014]]
    out = lock.assemble(WINDOW, [A2[0], [2013], [2011]], t, [])
    assert [x['年份'] for x in out['原路早篩']]==[A2[0],[2013],[2011]]
    assert [x['名次起'] for x in out['原路早篩']]==[1,4,5]
    assert [x['年份'] for x in out['新路早篩']]==[[2012],[2010],[2014],[2013],[2011]]


@pytest.mark.parametrize('bad', [[], [[]], [[2010], [2012]], [[2010, 2012, 2014, 2014]],
                                 [[2010, 2011, 2012]], [[0, 2012, 2014]], [[2010., 2012, 2014]]])
def test_no_zero_no_duplicates_no_outsiders(bad):
    t = trial()
    t['分層']['新路早篩'] = bad
    with pytest.raises(ValueError):
        lock.assemble(WINDOW, A2, t, [])


def test_early_scope_and_audit_checked_independently():
    with pytest.raises(ValueError):
        lock.assemble(WINDOW, [[2010],[2011,2012,2013,2014]], trial(), [])
    t = trial()
    t['分層']['新路全窗'] = [[2013]]
    with pytest.raises(ValueError):
        lock.assemble(WINDOW, A2, t, [])


def test_frozen_fallback_and_abstention_remain_explicit():
    unrefined = dict(A2=A2[0], 待核=['缺項'], 分層=None)
    out = lock.assemble(WINDOW, A2, unrefined, [])
    assert out['原路早篩']==out['新路早篩']==lock.ranks(A2,WINDOW)
    assert out['缺項']==['缺項'] and out['稽核']['新路全窗'] is None
    blocked = lock.assemble(WINDOW, [], None, ['禁排'])
    assert blocked['狀態']=='程式未排' and blocked['缺項']==['禁排']
    assert blocked['原路早篩'] is blocked['新路早篩'] is None
    with pytest.raises(ValueError):
        lock.assemble(WINDOW, [], None, [])


@pytest.mark.parametrize('count', [19,20,30,31])
def test_precommitted_batch_size(count):
    raw = lock.encode(batch(count))
    if count in (20,30):
        assert len(lock.parse(raw)[0]) == count
    else:
        with pytest.raises(ValueError):
            lock.parse(raw)


@pytest.mark.parametrize('problem', ['truth','unknown','name','injected','duplicate','repeated_birth',
                                     'window','boundary','digest','windows_digest','event'])
def test_reject_invalid_input_before_any_prediction(problem):
    obj = batch()
    a, b = obj['cases'][:2]
    if problem=='truth':
        obj['answer'] = 'synthetic'
    if problem=='unknown':
        a['domain'] = '未分題'
    if problem=='name':
        a['birth']['name'] = 'synthetic'
    if problem=='injected':
        a['birth']['motion_rules'] = {}
    if problem=='duplicate':
        b['id'] = a['id']
    if problem=='repeated_birth':
        b['birth'] = dict(a['birth'], gender='男')
    if problem=='window':
        a['years'][-1] += 1
    if problem=='boundary':
        a['birth'].pop('event_timezone')
    if problem=='digest':
        obj['truth_sha256'] = 'invalid'
    if problem=='windows_digest':
        obj['windows_sha256'] = '0'*64
    if problem=='event':
        a['event_definition'] = ''
    with pytest.raises(ValueError):
        lock.parse(lock.encode(obj))


def test_duplicate_json_keys_and_wrong_file_hash():
    with pytest.raises(ValueError, match='重複'):
        lock.parse(b'{"cases":[],"cases":[]}')
    with pytest.raises(ValueError, match='SHA-256'):
        lock.parse(b'invalid', '0'*64)


def test_private_deterministic_batch_and_hashes(monkeypatch, tmp_path):
    monkeypatch.setattr(lock, 'frozen', lambda: dict(判斷版本=lock.BASE))
    def sample(r):
        n = r['years']
        t = dict(A2=n, 待核=[], 分層={k:[n] for k in ('原路早篩','新路早篩','新路全窗')})
        return lock.assemble(n, [n], t, [])
    monkeypatch.setattr(lock, 'predict', sample)
    obj = batch()
    obj['windows_sha256'] = sha256(lock.encode([[r['id'], r['years']] for r in obj['cases']])).hexdigest()
    obj['truth_sha256'] = 'f'*64
    raw = lock.encode(obj)
    payload = lock.lock(raw, sha256(raw).hexdigest())
    assert payload == lock.lock(raw) and payload.endswith(b'\n')
    result = json.loads(payload)
    assert result['版本']['判斷版本']==lock.BASE and result['truth_sha256']=='f'*64
    assert [r['匿名編號'] for r in result['案例']]==[r['id'] for r in obj['cases']]
    assert not any(s in payload for s in (b'local',b'lat"',b'lon"',b'birth"',b'timezone"'))
    for item in result['案例']:
        digest = item.pop('SHA256')
        assert sha256(lock.encode(item)).hexdigest()==digest
    dest = tmp_path/'synthetic.json'
    digest = lock.publish(dest, payload)
    assert digest==sha256(dest.read_bytes()).hexdigest()
    assert Path(str(dest)+'.sha256').read_text()==f'{digest}  synthetic.json\n'
    with pytest.raises(FileExistsError):
        lock.publish(dest, b'replacement')
    assert dest.read_bytes()==payload


def test_existing_receipt_preserved(tmp_path):
    receipt = tmp_path/'lock.json.sha256'
    receipt.write_bytes(b'existing')
    with pytest.raises(FileExistsError):
        lock.publish(tmp_path/'lock.json', b'new')
    assert not (tmp_path/'lock.json').exists() and receipt.read_bytes()==b'existing'


def test_detect_midrun_version_change(monkeypatch):
    versions = iter(['initial','drift'])
    monkeypatch.setattr(lock, 'frozen', lambda:next(versions))
    monkeypatch.setattr(lock, 'predict', lambda r:{})
    with pytest.raises(ValueError, match='版本'):
        lock.lock(lock.encode(batch()))


def test_real_synthetic_s01_distinct_audit():
    pytest.importorskip('astronomy')
    row = batch()['cases'][0]
    out = lock.predict(row)
    assert out['狀態']=='已分層' and out['年界政策']['太歲']=='lichun'
    assert out['原路早篩']==out['新路早篩']
    assert [x['年份'] for x in out['新路早篩']]==[[1953],[1954,1956,1957],[1955]]
    assert out['稽核']['新路全窗'][0]['年份']==[1956]
