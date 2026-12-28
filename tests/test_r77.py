"""R77 只使用合成盤與本地流曜快照。"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'qi-zheng-si-yu/scripts'))
import chart_import as ci
import chart_lookup as c
import timeline_calc as t


def natal():
    return dict(命宮='亥宮', 落星={'子宮':[], '午宮':['月孛'], '寅宮':['土星','羅睺']},
                timeline=dict(birth_year=2000,life_deg_in_palace=12,target_year=2014,tai_sui_branch='午'))


def current(chart):
    return c.plan(chart)['timeline']['算表'][0]['現行']


@pytest.mark.parametrize('tags',[None,[],['文星']])
def test_eleven(tags):
    stars = [dict(name=n,palace='午' if n=='計都' else '子') for n in c.FULL.values()]
    stars[0].update(name='太阳',huayao=tags)
    d = natal()
    del d['落星']
    d['timeline']['natal_stars'] = [dict(星='太陽',支='子',核定角色=['恩星'])]
    chart = ci.normalize(dict(d,stars=stars))
    records = chart['timeline']['natal_stars']
    assert len(records)==11 and {r['星'] for r in records}==set(c.FULL.values())
    assert records[0]['化曜原標']==(tags or []) and records[0]['核定角色']==['恩星']
    assert len(current(chart)['太歲']['引動'])==11


def test_partial_no_invention():
    d = natal()
    d['timeline']['natal_stars']=[dict(星='土星',支='寅')]*2
    with pytest.raises(ValueError):
        ci.normalize(d)
    assert len(ci.normalize(natal())['timeline']['natal_stars'])==3


@pytest.mark.parametrize('age,expected',[(14,True),(15,True),(16,False)])
def test_empty_limit(age,expected):
    raw = natal()
    raw['timeline']['elapsed_years']=age
    now=current(ci.normalize(raw))
    assert ('優先警示' in now)==expected
    if expected:
        alert=now['優先警示']
        assert alert['限主']=='土星' and alert['限主同宮']==['羅睺']
        assert alert['填實']==['月孛'] and alert['source_card_id']
        assert '優先複核' in str(now['太歲']['證據簡報']['未解衝突'])


@pytest.mark.parametrize('change',['unknown','occupied','lord','extra','year'])
def test_missing_conjunction(change):
    raw=natal()
    p=raw['落星']
    if change=='unknown':
        del p['子宮']
    elif change=='occupied':
        p['子宮']=['木星']
    elif change=='lord':
        p['寅宮']=['羅睺']
    elif change=='extra':
        p['午宮']=['金星']
    else:
        raw['timeline']['tai_sui_branch']='子'
    assert '優先警示' not in current(ci.normalize(raw))


def sample(date='2014-02-04',mars='午',motion='順'):
    return dict(date=date,q=dict(stars=[
        dict(name=n,palace='子' if n=='计都' else '午',palaceDegree=3)
        for n in ['太阳','太阴','水星','金星','木星','土星','罗睺','计都','月孛','紫炁']
    ]+[dict(name='火星',palace=mars,motion=motion)]))


@pytest.mark.parametrize('motion,keep',[('留',True),('逆',True),('伏逆',True),('順',False),('未標逆行',False)])
def test_annual(motion,keep):
    chart=ci.normalize(natal(),transits=[sample(motion=motion)])
    rows=chart['timeline']['transit_planets']
    assert {r['星'] for r in rows}==set('木星 土星 羅睺 計都 月孛 紫氣'.split())|({'火星'} if keep else set())
    assert len(current(chart)['太歲']['證據簡報']['流曜複核'])==len(rows)


@pytest.mark.parametrize('b,n',[('午',14),('戌',12)])
def test_cli(tmp_path,b,n):
    files=[]
    for s in [sample(),sample('2014-07-01',b)]:
        f=tmp_path/(s['date']+'.json')
        f.write_text(json.dumps(s))
        files.append(str(f))
    proc=subprocess.run([sys.executable,ci.__file__,'--source','generic','--transit-json',','.join(files)],
                        input=json.dumps(natal()),capture_output=True,text=True,check=True)
    chart=json.loads(proc.stdout)
    assert len(chart['timeline']['transit_planets'])==n
    assert len(current(chart)['太歲']['證據簡報']['流曜複核'])==n//2


@pytest.mark.parametrize('problem',['mixed','repeat','nodes','system','duplicate','invalid'])
def test_bad_samples(problem):
    x,y=sample(),sample('2014-08-01')
    if problem=='mixed':
        y['date']='2015-01-01'
    elif problem=='repeat':
        y=x
    elif problem=='nodes':
        y['q']['stars'][7]['palace']='辰'
    elif problem=='system':
        x['q']['preset'],y['q']['preset']='回歸今宿','鄭案恆星'
    elif problem=='duplicate':
        y['q']['stars'].append(y['q']['stars'][-1])
    else:
        y['q']['stars'][5]['palaceDegree']=30
    with pytest.raises(ValueError):
        ci.normalize(natal(),transits=[x,y])


@pytest.mark.parametrize('clock,d,count',[('00:45',1.5,2),('23:15',28.5,2),('23:15:01',28.49,0),('00:00',1.51,0)])
def test_boundary(clock,d,count):
    raw=dict(落星={'子宮':['木星']},命宮='子宮',trueSolarTime=clock,life=dict(palace='子',palaceDegree=d))
    chart=ci.normalize(raw,config=dict(degree_model='uniform_30'))
    assert len(c.plan(chart).get('boundary_warning',[]))==count


def test_ancient_boundary():
    raw=dict(落星={'午宮':['太陰']},life=dict(palace='午',palaceDegree=28.9375))
    assert len(ci.normalize(raw)['boundary_warning'])==2
    warning,=ci.normalize(raw,config=dict(degree_model='ancient_30_4375'))['boundary_warning']
    assert warning['試算宮幅']==30.4375 and warning['距宮界度']==1.5


def test_unknown_dates_do_not_promote_mars():
    sample1=sample()
    del sample1['date']
    with pytest.raises(ValueError):
        ci.normalize(natal(),transits=[sample1,sample1])
    chart=ci.normalize(natal(),transits=[sample1])
    assert all(x['星']!='火星' for x in chart['timeline']['transit_planets'])


def test_flying_crossing_without_degree():
    raw=natal()
    raw['命宮']='丑宮'
    raw['timeline']['elapsed_years']=1
    now=current(ci.normalize(raw,config=dict(tongxian_method='feigong')))
    assert now['限度']==t.U and now['跨宮'] and '優先警示' in now


def test_no_transit_or_fabricated_empty_palace():
    raw=natal()
    del raw['落星']['子宮']
    chart=ci.normalize(raw)
    assert 'transit_planets' not in chart['timeline']
    assert '流曜複核' not in current(chart)['太歲']['證據簡報']
    assert '優先警示' not in current(chart)


def test_settings_and_dates():
    for overrides in (dict(input=dict(date='2014-06-06')),
                      dict(settings=dict(qizhengPreset='回归今宿'))):
        with pytest.raises(ValueError):
            ci.normalize(natal(),config=dict(xiu_system='鄭案恆星'),
                         transits=[dict(sample(),**overrides)])


@pytest.mark.parametrize('birth,expected',[('戌',True),('亥',False)])
def test_career_move(birth,expected):
    raw=natal()
    raw['年支']=birth
    raw['timeline']['birth_month']=4
    brief=current(ci.normalize(raw))['太歲']['證據簡報']
    assert ('轉譯提醒' in brief)==expected
    if expected:
        assert '勿預設' in brief['轉譯提醒']['提示']


def test_exact_five_degree_cutoff():
    raw=natal()
    for pos,expected in [(5,True),(5.01,False)]:
        raw['timeline']['elapsed_years']=14+pos/3
        assert ('優先警示' in current(ci.normalize(raw)))==expected
