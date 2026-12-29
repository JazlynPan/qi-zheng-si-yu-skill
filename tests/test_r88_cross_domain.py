"""跨宮自查。命中率、真人與裁決答案均不屬於這些檢查。"""
from copy import deepcopy
import sys
from pathlib import Path
import pytest
from test_r83_career import cli, lookup

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import r88_controls as controls


@pytest.mark.parametrize('mode,expected',[(False,(38,0,0,2)),(True,(35,3,3,5))])
def test_historical_engineering_baseline(mode,expected):
    results=controls.zheng(mode)
    assert results['總例數']==40==results['未明選古籍分支']
    assert all(results[key+'宮主落支已知']==40 for key in ('官祿','夫妻','財帛','田宅'))
    assert results['官祿精修欄齊']==0
    assert tuple(results[k] for k in ('官祿骨架可列','夫妻守照待核','財帛守照待核','田宅守照待核'))==expected


def test_field_removal_and_branch_isolation():
    assert controls.contrast()=={'缺星逐一隔離':11,'分支隔離':3}


def test_aggregate_stays_local_and_crosses_twice_in_january():
    pytest.importorskip('astronomy')
    c=controls.sample()
    original=deepcopy(c)
    opts=['--boundary-detail','--local-ephemeris','--structure','all','--contact-windows','--rule-check']
    one=cli(c,'--plan',*opts)
    many=cli(c,'--scan-years','2028:2028',*opts)
    assert original==c
    for k in ('應期事實','夫妻結構','事業結構','財田結構'):
        assert one[k]==many[k]
    assert one['夫妻結構']['分書條件']['孛分句']['依據']=='孛入夫'
    assert one['財田結構']['宮位事實']['財帛']['本宮']['空宮']
    assert not one['財田結構']['分書條件']['兩主互到']
    assert one['事業結構']['結構判讀']['方向']=='見制，仍須核制化'
    segments=one['應期事實']['分段']
    def dates(seg):
        return [e['時窗'][0][:10] for visit in seg['過宮'] if visit['星']=='木星'
                for e in visit['精確同經'] if e['原星']=='水星']
    assert [dates(s) for s in segments]==[['2028-01-03','2028-01-20']]*2+[[],['2028-08-10']]


def test_permuting_star_lists_does_not_change_structural_facts():
    c=controls.sample()
    before=controls.topics.build(c,lookup.plan(c),[],'all')
    c['落星']={branch:list(reversed(occupants)) for branch,occupants in reversed(c['落星'].items())}
    assert controls.topics.build(c,lookup.plan(c),[],'all')==before


def test_immutable_sources_and_isolation():
    c=controls.sample()
    old=controls.topics.build(c,lookup.plan(c),[],'all')
    now=deepcopy(old)
    old['夫妻結構']['出處']['恩難'].clear()
    old['夫妻結構']['條文對照']['待核'].clear()
    assert old['財田結構']==now['財田結構']
    assert controls.topics.build(c,lookup.plan(c),[],'all')==now
