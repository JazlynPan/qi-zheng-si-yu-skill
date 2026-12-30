"""平行年界與連續性。觀測時窗不計成事件或票數。"""
import sys
from copy import deepcopy
from pathlib import Path
import pytest
from test_r83_career import cli, chart, inspect, y
from test_r87_contacts import cw, fake, read

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from r88_controls import sample


def test_parallel_clocks_are_not_extra_observations():
    pytest.importorskip('astronomy')
    options=['--boundary-detail','--local-ephemeris','--contact-windows']
    chart=sample()
    events=cli(chart,'--plan',*options)['應期事實']
    index=events['同經彙整']
    assert (index['原列數'],index['獨立時窗數'])==(5,3)
    windows=index['時窗']
    assert [item['時窗UTC'][0][:10] for item in windows]==['2028-01-03','2028-01-20','2028-08-10']
    assert all(item['流曜']=='木星' and item['原星']=='水星' for item in windows)
    assert [[s['分段序號'] for s in item['來源']] for item in windows]==[[1,2],[1,2],[4]]
    assert [s['情境'] for s in windows[0]['來源']]==['civil','lichun']
    chart['config']['tai_sui_boundary']='civil'
    fixed=cli(chart,'--plan',*options)['應期事實']['同經彙整']
    assert fixed['原列數']==3
    assert [x['時窗UTC'] for x in fixed['時窗']]==[x['時窗UTC'] for x in windows]


def test_time_alias_and_distinct_pairs():
    t='2025-01-01T00:00:00Z'
    hit=dict(原星='火星',時窗=[t,t],依據='採樣值相等')
    run=dict(星='木星',支='子',精確同經=[hit],跨越候選窗=[dict(原星='金星',時窗=[t,t])])
    seg=dict(起=t,迄='2025-02-01T00:00:00Z',情境='civil',過宮=[run])
    duplicate=deepcopy(seg)
    duplicate['過宮'][0]['精確同經'][0]['時窗']=['2025-01-01T08:00:00+08:00']*2
    duplicate['過宮'].extend([dict(run,星='土星'),dict(run,精確同經=[dict(hit,原星='太陽')])])
    data=cw.exact_index([seg,duplicate])
    assert data['原列數']==4 and data['獨立時窗數']==3
    assert sorted(len(x['來源']) for x in data['時窗'])==[1,1,2]
    seg['迄']=t
    with pytest.raises(ValueError,match='超出'):
        cw.exact_index([seg])


def test_alias_duplicate_in_same_input_is_not_two_samples(chart):
    seg=fake([(0,'寅','順',10),(3,'寅','順',11)])
    alias='2025-03-01T08:00:00+08:00'
    seg['observations'][1]['id']=seg['transit_sample_ids'][1]=alias
    result=read(chart,seg)
    assert result['狀態']=='時間或編號不符' and not result['過宮']
    point=inspect(chart,seg)['分段引動'][0]['交會'][0]
    assert point['所列時點分星到支']['木星'] is None
    assert point['三層同支已觀測'] is None


@pytest.mark.parametrize('loc,expected',[('寅',True),('丑',None)])
def test_unobserved_middle_cannot_prove_absence(chart,loc,expected):
    seg=fake([(0,loc,'順',10),(3,None,None,None),(6,loc,'順',11)])
    first,second=seg['transits'][0]['採樣區段']
    assert first[0]==first[1] and second[0]==second[1] and first!=second
    rows=read(chart,seg)['過宮']
    assert len(rows)==2 and not rows[1]['離宮後重訪']
    layer=inspect(chart,seg)['分段引動'][0]
    observed=layer['交會'][0]['所列時點分星到支']
    assert observed['木星'] is expected and observed['紫氣'] is None
    assert layer['分星採樣']['木星']['狀態']=='部分時點可核'


def test_partial_fire_and_unknown_per_star(chart):
    seg=fake([(0,'丑','逆',10),(5,'丑','順',11),(10,'丑','留',12)],'火星')
    assert len(seg['transits'][0]['採樣區段'])==2
    both=inspect(chart,seg)['分段引動'][0]
    assert both['交會'][0]['所列時點分星到支']['火星'] is None
    assert both['分星採樣']['火星']['核對時點數']==2
    assert len(read(chart,seg)['過宮'])==2


def test_sorted_rows_and_known_negative(chart):
    seg=fake([(0,'丑','逆',10),(4,'丑','留',11)])
    seg['observations'].reverse()
    before=deepcopy(seg)
    report=inspect(chart,seg)['分段引動'][0]
    assert report['交會'][0]['所列時點分星到支']['木星'] is False
    assert read(chart,seg)['過宮'][0]['採樣首尾']==seg['transit_sample_ids']
    assert before==seg
    seg['coverage']['各星採樣數']['木星']=100
    rejected=inspect(chart,seg)['分段引動'][0]
    assert rejected['交會'][0]['所列時點分星到支']['木星'] is None
    assert rejected['分星採樣']['木星']['狀態']=='剔除'
