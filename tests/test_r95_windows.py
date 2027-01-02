"""合成時窗與完整補核路徑，禁止跨段拼接。"""
from copy import deepcopy
import pytest
from tools import r95_windows as w


def stamp(n):
    return f'2020-02-{n:02d}T00:00:00Z'


EVENT = dict(支='子', 原星='太陽', 流曜='木星', 時窗UTC=[stamp(3), stamp(5)])
VISIT = dict(星='金星', 年份=2020, 分段=1, 支='子', 原星='太陽',
             星性窗=[stamp(3), stamp(5)], 條件={'嚴交集':True})


def cover(*visits):
    return w.coverage(EVENT,2020,1,'金星',visits)


@pytest.mark.parametrize('key,value', [
    ('星','水星'), ('年份',2019), ('分段',2), ('支','午'), ('原星','太陰')])
def test_no_cross_link(key,value):
    assert not cover({**VISIT,key:value})


def test_cannot_combine_strict_visit_and_other_interval():
    weak = dict(VISIT,條件={'嚴交集':False})
    half = dict(VISIT,星性窗=[stamp(3),stamp(4)])
    assert cover(weak,half) == {'同段同錨','完整覆蓋'}
    assert cover(half,dict(VISIT,星性窗=[stamp(4),stamp(5)])) == {'同段同錨'}
    assert cover(dict(VISIT,星性窗=[None,stamp(6)])) == {'同段同錨'}
    assert cover(VISIT) == {'同段同錨','完整覆蓋','嚴交集覆蓋'}


@pytest.mark.parametrize('venus,strict,expected', [('丑',True,1),('午',True,0),('丑',False,0)])
def test_only_scoped_evidence(monkeypatch,venus,strict,expected):
    # 水主見用木與難土。金在午為恩照，不能推定無恩相戰。
    seg = dict(sampled_stars=['木星','土星','計都'], observations=[])
    years = [dict(年份=n,segments=[seg]) for n in range(2020,2025)]
    contacts = dict(四餘連續求根={'啟用':True},可核本命黃經=dict.fromkeys(w.r.ps.STARS))
    chart = dict(timeline={},config={})
    packet = chart,{},years,{'宮位層':{'官祿':{'同段證據':[]}}},contacts
    monkeypatch.setattr(w.r.ps.rc,'context',lambda *_: {'life':'子'})
    monkeypatch.setattr(w.sw,'observed',lambda *_:[dict(VISIT,條件={'嚴交集':strict})])
    positions = dict(木星='子',土星='午',計都='丑',金星=venus)
    monkeypatch.setattr(w.r.ab.sky,'sample_at',lambda *_:dict(
        stars=[dict(name=k,palace=v) for k,v in positions.items()]))
    hit = dict(交會=EVENT,精修項=['同經'],角色={'題宮主':'用'},局部方向='待核',
               原守分句='待核',流年分句='待核',保留=['非直接恩難或度主未核'])
    rows = [dict(年份=n,逐點=[dict(分段=1,引動=['小限'],大限頂度=[],
                                  同經=[hit] if n==2020 else [])]) for n in range(2020,2025)]
    layers = [[2020,2021],[2022,2023,2024]]
    counts = []
    saved = deepcopy((packet,rows))
    w.audit(packet,counts.append)('x','官祿',{'A2':layers,w.r.j.BASE:layers},
                                  rows,{'宮主':{'星':'水星'}})
    assert counts[0]['守照未全']==1
    assert counts[0]['補全']==int(strict)
    assert counts[0]['首層改變']==expected
    assert (packet,rows)==saved
