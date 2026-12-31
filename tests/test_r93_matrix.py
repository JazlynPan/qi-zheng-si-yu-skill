"""合成診斷的分母、偏序與制化反例。"""
import sys
from pathlib import Path

import pytest

from test_r91_year_comparison import original, reading, move, yc

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools import r93_matrix as matrix


def test_design():
    births = [b for _,b,_ in matrix.inputs()]
    assert len({b['local'][:4] for b in births})==64
    assert {b['local'][5:7] for b in births}=={f'{i:02d}' for i in range(1,13)}
    assert {b['gender'] for b in births}=={'男','女'}


def test_gap_never_counted_as_absence():
    data = dict(起年=2030,應期事實={})
    q = dict(未列入段=[dict(年份=2030)],各年界查證順序={},同段證據=[])
    gaps = matrix.coverage(data,q)
    assert {'缺精修表','非完整立春五年窗','未列入段或禁排'} <= set(gaps)
    report = matrix.summary([dict(首層={},方向=yc.OPEN,分類='缺資料',保留=[])])
    assert report['完整']==0 and report['分類']['缺資料']==1


@pytest.mark.parametrize('a,b,refined,expected',[
    (['太歲'],['太歲'],[],('無合格交會',False)),
    (['太歲'],['太歲'],[1],('縮小',False)),
    (['太歲'],['大限'],[1],('仍不可比',True)),
    (['太歲'],['太歲'],[1,2],('首層等價',False)),
    (['太歲'],['太歲','大限'],[1],('擴大',True)),
    (['太歲'],['太歲','大限'],[2],('原已唯一',False))])
def test_fronts(a,b,refined,expected):
    rows=[dict(年=n,引動=v,精修='大限頂度' if n in refined else None)
          for n,v in enumerate((a,b),1)]
    def layers(enabled):
        return yc.strata({x['年']:{frozenset(x['引動']+([x['精修']] if enabled and x['精修'] else []))}
                          for x in rows})
    assert matrix.classify(dict(見證=rows,層序=dict(A2=layers(False),A3=layers(True))))==expected


@pytest.mark.parametrize('variant,reason',[
    ('夜','援難並見'),('仇','仇恩並見'),('季','時令未定'),('逆','宮主遲留伏逆')])
def test_one_condition_at_a_time(variant,reason):
    c=original()
    assert reading(c)['救應星']==['水星']
    if variant=='夜':
        c['晝夜']='夜'
    elif variant=='仇':
        move(c,'土星','申')
    elif variant=='季':
        c['config']['solar_month_branch']='丑'
    else:
        c['遲留逆伏']=c['遲留逆伏'].replace('木星順行','木星逆行')
    r=reading(c)
    assert r['方向']==yc.OPEN and any(reason in s for s in r['保留'])


@pytest.mark.parametrize('state',['遲','逆','留','伏'])
def test_danger_movement_not_automatic_rescue(state):
    c=original(False)
    assert reading(c)['方向']==yc.NEG
    c['遲留逆伏']=c['遲留逆伏'].replace('金星順行','金星'+state)
    assert reading(c)['方向']==yc.OPEN


@pytest.mark.parametrize('direction',[yc.POS, yc.NEG])
def test_a4_only_matching_direction_narrows_tie(direction):
    from test_r91_year_comparison import WITNESSES, analyze, construct, window
    if direction==yc.POS:
        c=construct(*WITNESSES[0])
        point='卯'
    else:
        c=construct(*WITNESSES[9],day='夜')
        c['config']['solar_month_branch']='卯'
        for star in yc.ps.STARS:
            move(c,star,{'土星':'辰','木星':'子','羅睺':'酉'}.get(star,'卯'))
        point='子'
    years=[dict(年份=n,segments=[window(n,small=point,major=point,tai=point,point=point,
                                         star='木星' if n==2042 else '土星')])
           for n in range(2040,2045)]
    data=dict(候選年比較=analyze(c,years))
    for d in (yc.POS,yc.NEG):
        r=matrix.diag.report(data,{'官祿':d})['各宮']['官祿']['年界']['civil']
        assert r['首層數']['A3']==5
        assert r['層序']['A4'][0]==([2042] if d==direction else list(range(2040,2045)))


def test_summary_keeps_independent_counts_and_missing_rows():
    import io
    import csv
    fronts={k:[1] for k in ('A0中年','A1','A2','A3','A4+','A4-')}
    fronts['A0']=list(range(1,6))
    fronts['A3']=[2]
    row=dict(編號='T',方向=yc.OPEN,分類='等大換員',保留=['甲','甲'],首層=fronts,
             正恩逐星=[dict(限制=['甲']),dict(限制=['甲'])])
    rows=[row,dict(編號='M',方向=yc.OPEN,分類='缺資料',保留=[],首層={})]
    result=matrix.summary(rows)
    assert result['總數']==2 and result['完整']==1
    assert result['決策前保留']==[('甲',1)] and result['援星限制']['甲']==2
    assert result['各層']['A3']['成員變動']==1 and not result['各層']['A3']['縮小']
    out=io.StringIO()
    matrix.write_tsv(rows,out)
    complete, missing=csv.DictReader(out.getvalue().splitlines(),delimiter='\t')
    assert complete['A3']=='2' and missing['A3']=='' and missing['分類']=='缺資料'
