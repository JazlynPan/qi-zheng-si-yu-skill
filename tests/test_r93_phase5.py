"""首層內精修、真實呼叫路徑及方向可達性。僅使用合成資料。"""
import json
import subprocess
import sys

import pytest

from test_r91_year_comparison import (WITNESSES, SCRIPTS, analyze, cli, construct,
                                      move, original, window, yc)
from test_r93 import packet, diag
from tools import r93_phase5 as phase5

yr = diag.yr
YEARS = list(range(2040,2045))


def synthetic():
    data = packet()
    q = data['候選年比較']['宮位層']['官祿']
    for w in q['同段證據']:
        w.update(有效採樣星=list(yc.ps.TRANSIT_STARS),缺項=[])
    hit = dict(年=2041,情境='civil',原星='木星',原星支='卯',大限='卯',小限='卯',太歲='卯',
               四動='填',交界=False,UTC='2041-03-05T12:00:00Z')
    data['應期事實'] = dict(可核本命黃經=dict.fromkeys(yc.ps.STARS,0),
                          四餘連續求根=dict(啟用=True),大限頂度=[hit],同經彙整=dict(時窗=[]))
    return data,q,hit


def study(data):
    return yr.build(data['候選年比較'],data['應期事實'])['各宮']['官祿']['civil']


@pytest.mark.parametrize('movement,tai',[('填','卯'),('沖','酉'),('吊','亥'),('迎','寅'),(None,'子')])
@pytest.mark.parametrize('kind',['頂度','同經'])
def test_same_point_only(movement,tai,kind):
    data,q,hit = synthetic()
    hit.update(太歲=tai,四動=movement)
    for w in q['同段證據']:
        w['太歲']=tai
        p=w['逐點'][0]
        p['四動']=movement
        if not movement:
            p['引動'].remove('太歲')
    if kind=='同經':
        f=data['應期事實']
        f['大限頂度']=[]
        f['同經彙整']['時窗']=[dict(原星='木星',流曜='木星',支='卯',來源=[hit],時窗UTC=[hit['UTC']]*2)]
    r=study(data)
    assert r['A2']==YEARS
    assert r['細分']['精確交會']==[[2041],[2040,2042,2043,2044]]
    assert r['細分']['兼太歲四動'][0]==([2041] if movement else YEARS)
    assert r['細分']['兼太歲填實'][0]==([2041] if movement=='填' else YEARS)
    assert len(r['交會見證'])==1


@pytest.mark.parametrize('change',[dict(交界=True),dict(太歲='寅'),dict(四動='沖'),dict(小限='巳'),
                                   dict(情境='lichun'),dict(UTC='2041-03-26T00:00:00Z'),
                                   dict(原星支='寅'),dict(原星='土星')])
def test_mismatched_top_degree_never_refines(change):
    data,q,hit = synthetic()
    hit.update(change)
    r=study(data)
    assert not r['交會見證']
    assert all(layers==[YEARS] for layers in r['細分'].values())


@pytest.mark.parametrize('gap',['黃經','未列入段','無頂度表','無四餘','缺採樣','未定小限'])
def test_gaps_keep_original_order(gap):
    data,q,_ = synthetic()
    f=data['應期事實']
    w=q['同段證據'][-1]
    if gap=='黃經':
        f['可核本命黃經'].pop('土星')
    elif gap=='未列入段':
        q['未列入段']=[dict(年份=2042)]
    elif gap=='無頂度表':
        f.pop('大限頂度')
    elif gap=='無四餘':
        f['四餘連續求根']['啟用']=False
    elif gap=='缺採樣':
        w['有效採樣星'].remove('木星')
    else:
        w['小限']=None
    r=study(data)
    assert r['待核'] and r['細分'] is None and r['A2']==YEARS


def controlled(direction):
    if direction==yc.POS:
        return construct(*WITNESSES[0]), '卯'
    # 土為官祿主，春夜失勢，子宮見木難。移開恩用，保留羅計對宮。
    c=construct('酉','寅',1,0,'夜')
    for star in ('火星','金星','紫氣'):
        move(c,star,'寅')
    move(c,'土星','卯')
    move(c,'木星','子')
    return c,'子'


@pytest.mark.parametrize('direction',[yc.POS,yc.NEG])
@pytest.mark.parametrize('variant',['原例','未定月','無同星','異支','缺太歲'])
def test_direction_is_reachable_but_does_not_cross_context(direction,variant):
    c,branch=controlled(direction)
    if variant=='未定月':
        c['config'].pop('solar_month_branch')
    years=[]
    for n in YEARS:
        focus=(n==2043)
        flow='木星' if focus and variant!='無同星' else '土星'
        point='巳' if focus and variant=='異支' else branch
        tai=None if focus and variant=='缺太歲' else branch
        years.append(dict(年份=n,segments=[window(n,star=flow,point=point,tai=tai,
                                                major=branch,small=branch)]))
    data=dict(候選年比較=analyze(c,years))
    q=data['候選年比較']['宮位層']['官祿']
    def track(wanted):
        return diag.report(data,{'官祿':wanted})['各宮']['官祿']['年界']['civil']
    r=track(direction)
    path,eligible=phase5.path(q,direction,'civil')
    if variant=='原例':
        assert path==phase5.STEPS and eligible==[2043]
        assert r['層序']['A3']==[YEARS] and r['層序']['A4'][0]==[2043]
        assert r['平行研究']['首層精修後方向']==[2043]
    else:
        assert path!=phase5.STEPS
        assert r['層序']['A4']==r['層序']['A3']
    assert not track(yc.NEG if direction==yc.POS else yc.POS)['方向相符見證']


def test_sample_excluded_even_when_natal_direction_clear():
    q=analyze(original(),[dict(年份=2041,segments=[window(2041)])])['宮位層']['官祿']
    assert q['結構']['方向']==yc.POS
    assert q['結構']['已核正恩']==['水星']
    assert phase5.path(q,yc.POS,'civil')==(('本命候選',),[])


def test_real_cli_opt_in_and_same_baseline():
    pytest.importorskip('astronomy')
    import natal_chart
    raw=natal_chart.build(next(phase5.m.inputs())[1])
    flags=('--scan-years','1953:1953','--structure','career','--boundary-detail',
           '--compare-years','--local-ephemeris')
    base=cli(raw,*flags)
    refined=cli(raw,*flags,'--refine-years')
    r=refined['候選年比較'].pop('首層精修研究')
    assert base==refined
    assert r['各宮']['官祿']['lichun']['細分']['精確交會']==[[1953]]
    raw['timeline'].pop('natal_ect')
    q=cli(raw,*flags,'--refine-years')['候選年比較']
    assert q['首層精修研究']['各宮']['官祿']['lichun']['細分'] is None


@pytest.mark.parametrize('args',[[],['--brief','--compare-years']])
def test_refine_requires_comparison_json(args):
    run=subprocess.run([sys.executable,str(SCRIPTS/'chart_lookup.py'),'--refine-years',*args],
                       input=json.dumps({}),text=True,capture_output=True)
    assert run.returncode==2 and '--refine-years' in run.stderr


def test_separate_branches_and_clocks_never_supply_a_missing_move():
    data,q,hit=synthetic()
    # 同支同年的另一段雖見太歲，精確交會只在未見四動的時段。
    w=q['同段證據'][1]
    from copy import deepcopy
    other=deepcopy(w)
    other.update(分段=2,起='2041-03-10T00:00:00Z')
    q['同段證據'].append(other)
    w.update(迄=other['起'],太歲='子')
    hit.update(太歲='子',四動=None)
    w['逐點'][0]['四動']=None
    w['逐點'][0]['引動'].remove('太歲')
    result=study(data)
    assert len(result['交會見證'])==1
    assert result['細分']['兼太歲四動']==[YEARS]
    assert result['細分']['兼太歲填實']==[YEARS]
    hit['情境']='lichun'
    assert study(data)['交會見證']==[]


def test_front_membership_and_repeated_observation():
    data,q,hit=synthetic()
    layers=[dict(年份=[2040,2042]),dict(年份=[2041,2043,2044])]
    q['各年界查證順序']['civil']=layers
    result=study(data)
    assert not result['交會見證']
    assert all(groups==[[2040,2042]] for groups in result['細分'].values())
    hit.update(年=2042,UTC='2042-03-05T12:00:00Z')
    once=study(data)['細分']
    assert once['兼太歲填實']==[[2042],[2040]]
    data['應期事實']['大限頂度'].append(hit)
    assert study(data)['細分']==once


def test_unsampled_fast_star_cannot_be_used_as_annual_evidence():
    c=construct(*WITNESSES[2])
    q=analyze(c,[dict(年份=2041,segments=[window(2041,star='木星',point='巳')])])['宮位層']['官祿']
    assert q['結構']['已核正恩']==['金星']
    assert phase5.path(q,yc.POS,'civil')==(('本命候選','目標原守'),[])


def test_role_channels_are_necessary_conditions_only():
    table=phase5.channels([dict(宮主='木星')])
    assert set(table)==set(yc.ps.roles())
    assert {k for k,v in table.items() if not v['正向候選']}=={'太陽','太陰','木星','水星'}
    assert {k for k,v in table.items() if not v['負向候選']}=={'太陽','太陰','木星','火星','水星'}
    assert table['木星']['組數']==1
    for direction in (yc.POS,yc.NEG):
        c,branch=controlled(direction)
        q=analyze(c,[dict(年份=2041,segments=[window(2041,tai=branch,point=branch,
                                                    major=branch,small=branch)])])['宮位層']['官祿']
        assert phase5.path(q,direction,'civil')[0]==phase5.STEPS
        key='正向候選' if direction==yc.POS else '負向候選'
        assert '木星' in table[q['結構']['宮主']][key]
