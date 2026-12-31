"""獨立幾何與平行首層回歸，全為合成資料。"""
import pytest
from test_r93_phase3 import fixture, move, reading, yc, lookup
from test_r91_year_comparison import analyze, window
from tools import r93_compare as diag


def conflict(branch='未'):
    c=fixture()
    c['config']['solar_month_branch']='酉'
    move(c,'金星',branch)
    return c


def wood(c):
    return next(h for h in reading(c,'財帛')['正恩逐星'] if h['星']=='木星')


@pytest.mark.parametrize('branch,aspect',[('未','同宮'),('丑','對宮'),('亥','三合')])
def test_automatic_pressure_not_severe_harm(branch,aspect):
    c=conflict(branch)
    h=wood(c)
    g=h['自動判傷']
    assert g['同時為援星之難']=={'金星':aspect}
    assert g['宮位層受剋'] is True and not g['保留']
    assert h['已證受傷'] is None and h['四條無力']['為仇星所傷'] is None
    assert h['限制'] and not reading(c,'財帛')['已核正恩']
    move(c,'金星','酉')
    assert wood(c)['自動判傷']['宮位層受剋'] is False


@pytest.mark.parametrize('key',['金星缺','援星得令','金星逆','月令缺','四餘缺','有用','有恩','助星逆'])
def test_counterconditions_keep_unknown(key):
    c=conflict()
    if key=='金星缺':
        move(c,'金星',None)
    elif key=='援星得令':
        c['config']['solar_month_branch']='寅'
    elif key=='月令缺':
        c['config'].pop('solar_month_branch')
    elif key=='四餘缺':
        move(c,'月孛',None)
    elif key=='有用':
        move(c,'火星','未')
    elif key=='有恩':
        move(c,'水星','未')
    else:
        star='木星' if key=='助星逆' else '金星'
        c['遲留逆伏']=c['遲留逆伏'].replace(star+'順行',star+'逆行')
    h=wood(c)
    assert h['自動判傷']['宮位層受剋'] is None
    assert h['自動判傷']['保留'] and h['限制']
    assert reading(c,'財帛')['方向']!=yc.POS


@pytest.mark.parametrize('star,branch,note',[('木星','亥','落七強以外'),('土星','未','援星自身見仇')])
def test_note_never_overrides_direct_pressure_or_proof(star,branch,note):
    c=fixture()
    move(c,star,branch)
    assert note in str(wood(c)['減勢與附註'])
    assert reading(c,'財帛')['已核正恩']==['木星']
    ctx=yc.ps.rc.context(c,lookup.plan(c))
    h=yc.ps.house(ctx,'財帛')
    proof=dict(宮名='財帛',援星='木星',仇星='金星',核證依據='合成獨立反證')
    r=yc.judge(ctx,h,[],injuries=[proof])
    assert r['方向']==yc.OPEN and not r['已核正恩']
    move(c,'金星','未')
    assert not reading(c,'財帛')['已核正恩']


def test_extra_does_not_inherit_planet_rules():
    c=fixture()
    move(c,'紫氣','未')
    r=reading(c,'財帛')
    h=next(x for x in r['正恩逐星'] if x['星']=='紫氣')
    assert h['限制'] and h['自動判傷']['宮位層受剋'] is None
    assert h['四條無力']['黨於餘星'] is None
    assert r['已核正恩']==['木星']


def test_front_only_cannot_promote_a_lower_year():
    from test_r91_year_comparison import WITNESSES, construct
    c=construct(*WITNESSES[0])
    years=[dict(年份=n,segments=[window(n,point='卯',star='木星',major='卯' if n<2042 else '寅',
                                    small='卯',tai='卯')]) for n in range(2040,2045)]
    packet=dict(候選年比較=analyze(c,years))
    def event(n):
        stamp=f'{n}-03-04T12:00:00Z'
        return dict(支='卯',原星='木星',流曜='木星',時窗UTC=[stamp,stamp],
                    來源=[dict(年=n,情境='civil',小限='卯',太歲='卯',大限='卯' if n<2042 else '寅')])
    def front():
        return diag.report(packet,{'官祿':yc.POS})['各宮']['官祿']['年界']['civil']['平行研究']
    packet['應期事實']=dict(同經彙整=dict(時窗=[event(2043)]))
    r=front()
    assert r['A2']==[2040,2041] and r['首層精修']==r['A2']
    assert 2043 in r['A4全窗'] and 2043 not in r['首層精修後方向']
    packet['應期事實']['同經彙整']['時窗'].append(event(2041))
    assert front()['首層精修']==[2041]
