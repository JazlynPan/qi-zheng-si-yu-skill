"""僅使用人工幾何與 R93 固定合成盤。"""
from copy import deepcopy
import subprocess
import sys

import pytest
from test_r91_year_comparison import cli, SCRIPTS, original, lookup
import annual_balance as ab
from tools import r94_matrix as matrix


def fixture():
    base = dict(宮主=dict(星='土星'),受制證據=[],缺星={})
    p = dict(支='子',原守=[],四動='填',流孛旁證=None,引動=['大限','太歲'],原流同星=[])
    return base,p


@pytest.mark.parametrize('original_star,star,label,sign',[
    ('火星','羅睺','原吉流吉','吉'), ('木星','紫氣','原兇流兇','兇'),
    ('火星','木星','原吉流兇相持','相持'), ('木星','火星','原兇流吉相持','相持')])
def test_pair(original_star,star,label,sign):
    b,p = fixture()
    p['原守']=[original_star]
    before = deepcopy((b,p))
    result=ab.assess(b,'土星',p,'入主星度',dict(流曜=star,原星=original_star))
    assert (result['原流組合'],result['局部方向'])==(label,sign)
    assert before==(b,p)


@pytest.mark.parametrize('move,expected',[('填','兇'),('吊','兇'),('沖','待核'),('迎','待核'),(None,'待核')])
def test_empty_with_actual_degree(move,expected):
    b,p=fixture()
    p.update(四動=move)
    hit=dict(流曜='木星',度主='土星',支='子')
    assert ab.assess(b,'土星',p,'流曜入限度',hit)['局部方向']==expected
    b['星位缺項']=['紫氣']
    assert not ab.assess(b,'土星',p,'流曜入限度',hit)['空支獨立引動候選']


def test_pure_external_or_unrelated_meeting():
    _,p=fixture()
    w=dict(大限='子')
    e=dict(支='子',原星='木星',流曜='土星')
    assert not list(ab.triggers(w,p,[e],[],{'木星'}))
    p.update(原守=['木星'])
    assert not list(ab.triggers(w,p,[e],[],{'金星'}))
    assert list(ab.triggers(w,p,[e],[],{'木星'}))[0][0]=='入主星度'
    assert not list(ab.triggers(w,p,[dict(e,支='午')],[],{'木星'}))


def test_counter_signals_and_no_cross_layer_rescue():
    base,p=fixture()
    p.update(原守=['木星'])
    base['宮主']['星']='木星'
    before=deepcopy(base)
    row=ab.assess(base,'火星',p,'入主星度',dict(流曜='水星',原星='木星'))
    assert base==before and row['局部方向']=='待核'
    assert row['角色']['命主']=='難' and row['角色']['題宮主']=='恩'
    base.update(受制證據=[('木星',['陷仇宮'])])
    assert ab.assess(base,'木星',p,'入主星度',dict(流曜='水星',原星='木星'))['局部方向']=='待核'
    p['流孛旁證']={'七宮支':'子'}
    assert '夫妻單孛旁證' in ab.assess(base,'木星',p,'入主星度',dict(流曜='月孛'))['保留']


def test_no_vote_or_force_from_missing():
    plus = dict(局部方向='吉')
    assert ab.annual([plus]*20+[dict(局部方向='兇')],[])=='相持'
    assert ab.annual([plus],['部分已核'])=='待核'
    assert ab.annual([],[])=='待核'
    assert ab.strength(['水星'],'土星','子')['得地比較']=='僅流曜歸垣'
    assert ab.strength(['羅睺'],'土星','子')['得地比較']=='待核'


def test_birth_roles_and_retained_limits():
    chart=original()
    ctx=ab.ps.rc.context(chart,lookup.plan(chart))
    a=ab.foundation(ctx,'命宮')
    b=ab.foundation(ctx,'官祿')
    for side in (a,b):
        assert set(side['宮主']['相對星表'])==set(ab.ps.ROLES)
        assert '反證' in side and '原盤受制' in side
    assert b['通關候選']==['水星']
    assert not ab.foundation(ctx,'夫妻')['通關候選']


def test_cli_opt_in_keeps_r93_unchanged():
    pytest.importorskip('astronomy')
    ch=ab.natal.build(next(matrix.m.inputs())[1])
    args=['--scan-years','1953:1953','--structure','all','--boundary-detail',
          '--compare-years','--local-ephemeris','--refine-years']
    out=cli(ch,*args,'--annual-balance')
    study=out.pop('年度制化研究')
    assert out==cli(ch,*args)
    assert set(study['各宮'])==set(matrix.m.DOMAINS)
    assert not study['限度缺口']
    del ch['timeline']['natal_ect']
    assert cli(ch,*args,'--annual-balance')['年度制化研究']['各宮']


def test_missing_config_rejected():
    r=subprocess.run([sys.executable,str(SCRIPTS/'chart_lookup.py'),'--annual-balance'],
                     input='{}',capture_output=True,text=True)
    assert r.returncode==2 and '--refine-years' in r.stderr


def test_real_moving_root_recompute_and_gap():
    pytest.importorskip('astronomy')
    ch,f,years,q,h=matrix.generate(list(matrix.m.inputs())[1])
    segs={(y['年份'],i):s for y in years for i,s in enumerate(y['segments'],1)}
    roots,gaps=ab.moving_hits(ch,segs,h)
    assert not gaps
    cfg=ch['config']
    spans=ab.ps.boundaries.major_rows(ch['timeline'],cfg,ch['命宮'])
    count=0
    for key,events in roots.items():
        seg=segs[key]
        for event in events:
            count+=1
            residual=[]
            for stamp in event['時窗UTC']:
                t=ab.cw.instant(stamp)
                assert ab.cw.instant(seg['start_utc'])<=t<ab.cw.instant(seg['end_utc'])
                a,b,r=next(row for row in spans if row[0]<=t<row[1])
                sample=next(x for x in ab.sky.sample_at(stamp,cfg)['stars'] if x['name']==event['流曜'])
                assert sample['palace']==r['branch']
                residual.append(sample['palaceDegree']-r['span_deg']*((b-t)/(b-a)))
            assert residual[0]*residual[1]<=0
    assert count>0
    ch['timeline']['data_cutoff']='1963-01-01T00:00:00Z'
    assert not ab.moving_hits(ch,segs,h)[0]


def test_no_cross_year_activation_or_natal_mutation():
    from test_r91_year_comparison import window
    chart=original()
    chart['timeline']={}
    facts=lookup.plan(chart)
    years=[dict(年份=n,segments=[window(n)]) for n in (2024,2025)]
    q=ab.yc.build(chart,facts,years,'career')
    args=(chart,facts,years,q)
    first=ab.build(*args,{})
    event=dict(原星='木星',支='寅',流曜='木星',
               時窗UTC=['2024-03-03T12:00:00Z']*2,
               來源=[dict(分段序號=1,情境='civil',年=2024)])
    h=dict(同經彙整=dict(時窗=[event]))
    second=ab.build(*args,h)
    a,b=(x['各宮']['官祿'] for x in (first,second))
    assert a['本命']==b['本命'] and first['命宮']==second['命宮']
    old,new=(x['年度']['civil'] for x in (a,b))
    assert old[0]!=new[0] and old[1]==new[1]
    assert new[0]['太歲與頂度'][0]['四動']=='沖'
    event['來源'][0]['情境']='lichun'
    assert ab.build(*args,h)==first
    event['來源'][0]['情境']='civil'
    event['時窗UTC'][-1]=years[0]['segments'][0]['end_utc']
    assert ab.build(*args,h)==first
