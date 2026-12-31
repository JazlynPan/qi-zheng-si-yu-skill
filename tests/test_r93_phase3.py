"""逐星核對與寬化歸因。全為人工組合，不依賴封存資料。"""
import sys
from pathlib import Path

import pytest

from test_r91_year_comparison import original, move, reading, lookup, yc

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.r93_phase3 import changes


def fixture():
    return dict(盤別='個人本命',命宮='辰宮',身宮='寅宮',晝夜='夜',年支='辰',
                config=dict(solar_month_branch='午',natal_gender='男'),
                遲留逆伏='木星順行 金星順行 水星順行 火星順行 土星順行',
                落星={'辰宮':['太陽','太陰','土星','水星','紫氣','月孛'],
                      '未宮':['木星'],'午宮':['火星','計都'],'子宮':['羅睺'],'酉宮':['金星']})


@pytest.mark.parametrize('where,relation,direction',[
    ('酉','其他宮',yc.POS), ('未','同宮',yc.OPEN), ('丑','對宮',yc.OPEN),
    ('亥','三合',yc.OPEN), (None,None,yc.OPEN)])
def test_contact_is_not_injury(where,relation,direction):
    c=fixture()
    move(c,'金星',where)
    r=reading(c,'財帛')
    a,=r['正恩逐星']
    assert a['宮主仇星對援星']['金星']==relation
    assert r['方向']==direction
    assert a['已證受傷'] is None and a['受傷狀態']=='未知'
    assert not a['明確無力條件'] and not r['救應星']
    if where=='酉':
        assert r['仇恩共現'] and r['已核正恩']==['木星']
    else:
        assert a['未知'] and not r['已核正恩']


def test_trapped_is_distinct_from_proven_harm():
    c=original()
    for s in ('木星','水星'):
        move(c,s,'子')
    r=reading(c)
    a,=r['正恩逐星']
    assert a['明確無力條件']==['陷仇宮']
    assert a['已證受傷'] is None
    assert not r['已核正恩'] and r['方向']==yc.OPEN


def test_independent_harm_veto_and_scope():
    c=original()
    proof=dict(宮名='官祿',援星='水星',仇星='土星',核證依據='合成核證：水被土傷之甚')
    with pytest.raises(ValueError,match='未識別'):
        lookup.plan(c|{'injuries':[proof]})
    ctx=yc.ps.rc.context(c,lookup.plan(c))
    h=yc.ps.house(ctx,'官祿')
    assert yc.judge(ctx,h,[])['方向']==yc.POS
    r=yc.judge(ctx,h,[],injuries=[proof])
    a,=r['正恩逐星']
    assert a['已證受傷'][0]['仇星']=='土星'
    assert a['明確無力條件']==['為仇星所傷']
    assert a['救應分句']['狀態']=='不成立'
    assert not r['救應星'] and not r['已核正恩'] and r['方向']==yc.OPEN
    for change in (dict(宮名='夫妻'),dict(援星='火星'),dict(仇星='金星'),dict(核證依據=' ')):
        with pytest.raises(ValueError):
            yc.judge(ctx,h,[],injuries=[proof|change])


def test_rescue_scoped_to_house():
    c=original()
    positive=reading(c)['正恩逐星'][0]['救應分句']
    assert positive['狀態']=='成立'
    c['命宮']='申宮'
    c['config']['natal_gender']='男'
    r=reading(c,'夫妻')
    excluded=r['正恩逐星'][0]['救應分句']
    assert excluded['條件']==positive['條件']
    assert excluded['狀態']=='不適用' and r['方向']==yc.OPEN and not r['救應星']


@pytest.mark.parametrize('month,status',[(None,'缺節月支'),('丑','已知季月，土令起迄未定')])
def test_season_unknown(month,status):
    c=original()
    c['config']['solar_month_branch']=month
    r=reading(c)
    assert r['節月查核']['狀態']==status and r['方向']==yc.OPEN
    assert r['正恩逐星'][0]['司令'] is None
    assert r['正恩逐星'][0]['救應分句']['狀態']=='待核'


@pytest.mark.parametrize('movement',['留','遲','伏','逆','伏逆'])
def test_motion_exception_cannot_be_presumed(movement):
    c=original()
    c['遲留逆伏']=c['遲留逆伏'].replace('水星順行','水星'+movement)
    r=reading(c)
    assert '考伏逆' in str(r['正恩逐星'][0]['未知'])
    assert r['方向']==yc.OPEN and not r['救應星']


def witness(n,*parts,hit=False):
    return dict(年=n,引動=list(parts),精修='原流同星同經' if hit else None)


def test_incomparable_is_not_just_cooccurrence():
    trace=[witness(1,'大限','太歲','原流同支'),witness(2,'原流同支',hit=True)]
    r=changes(trace)
    assert r['A2']==r['限歲擇一']==r['同層精修']==[1]
    assert r['A3']==[1,2] and r['新增'][0]['舊首層大限兼太歲']==[1]
    assert r['新增'][0]['全年無限歲'] and r['新增'][0]['移除該年孤立同經即退回']
    extra=changes(trace+[witness(2,'小限','原流同支',hit=True)])['新增'][0]
    assert extra['有孤立同經'] and not extra['移除該年孤立同經即退回']
    assert not extra['全年無限歲']


def test_no_join_across_segments():
    trace=[witness(1,'大限','原流同支'),witness(1,'太歲'),witness(2,'原流同支',hit=True)]
    row=changes(trace)['新增'][0]
    assert row['舊首層見大限或太歲']==[1] and not row['舊首層大限兼太歲']
