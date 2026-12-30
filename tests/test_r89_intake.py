"""只用人工盤與印本欄位檢驗明示設定的轉接。"""
from pathlib import Path
import sys
import pytest
from test_r83_career import chart, inspect, lookup

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import r89_intake as audit
from r88_controls import ci, topics, sample


def structures(raw):
    return topics.build(raw,lookup.plan(raw),[],'all')


def test_round_trip_all_topics():
    raw=sample()
    expected=structures(raw)
    assert expected['事業結構']['本命']['四時']=='春'
    assert expected['夫妻結構']['分書條件']['原標分支']=='女'
    assert structures(ci.normalize(raw))==expected


def test_zheng_availability():
    summary=audit.inventory()
    assert summary['全盤']==dict(印本數=40,可列骨架=38,性別原標=5,自動選古籍分支=0,精修欄齊=0)
    part=summary['分項']
    for k in ('身宮','四時','晝夜'):
        assert part[k]==dict(待核=40)
    assert part['官祿主行度']==dict(待核=34,不適用=6)
    assert part['十一曜']==dict(可列=36,待核=4)
    assert part['官祿主落支']==part['官祿主宿']==dict(可列=40)


def test_preserve_raw_without_auto_role(chart):
    chart.update(性別原標='女',natalGender='女',boundary_warning=['原始交界待核'])
    raw=ci.normalize(chart)
    assert raw['性別原標']=='女' and 'natal_gender' not in raw['config']
    assert structures(raw)['夫妻結構']['分書條件']['原標分支'] is None
    assert inspect(raw)['結構判讀']['骨架缺口']
    raw=ci.normalize(raw,config={'natal_gender':'女'})
    assert raw['boundary_warning']==chart['boundary_warning']
    assert structures(raw)['夫妻結構']['分書條件']['原標分支']=='女'
    with pytest.raises(ValueError,match='分支'):
        ci.normalize(raw,config={'natal_gender':'男'})


def test_mcp_wrapped_and_explicit_camel_case(chart):
    wrapper=dict(structuredContent=chart,config=dict(natalGender='男',seasonRule='zhang_quarter_earth',
                 natalShaStars=[],natalBenefics=['木星'],natalEct={'木星':0}))
    result=ci.normalize(wrapper,'qizheng-mcp')
    for key in ci.READING_KEYS:
        if key not in ('natal_physics','solar_month_candidates'):
            assert key in result['config']
    assert result['config']['natal_sha_stars']==[]
    wrapper['config']['solarMonthBranch']='未'
    with pytest.raises(ValueError,match='衝突'):
        ci.normalize(wrapper,'qizheng-mcp',config={'solar_month_branch':'辰'})


def test_candidates_and_privacy(chart):
    chart['config']=dict(solar_month_candidates=['寅','丑'],natal_physics={'birth_lat':13.5678})
    result=ci.normalize(chart,config={'natalPhysics':{'birth_lat':13.5}})
    assert '13.5' not in str(result['轉接備註'])
    checked=inspect(result)
    assert checked['本命']['四時'] is None
    assert len(checked['節月並查']['分案'])==2
    with pytest.raises(ValueError,match='候選'):
        ci.normalize(chart,config={'solar_month_branch':'申'})


@pytest.mark.parametrize('motion,expected',[('順行','順'),('逆行','逆'),('伏逆','伏逆'),('留逆','留逆'),('未標逆行',None)])
def test_motion(motion,expected):
    raw=dict(命宮='亥宮',stars=[dict(star='木星',palace='寅',motion=motion)])
    details=inspect(ci.normalize(raw))['結構判讀']['精修分項']['官祿主行度']
    assert details.get('值')==expected
    assert details['狀態']==('可列' if expected else '待核')


def test_conflicting_motion(chart):
    with pytest.raises(ValueError,match='矛盾'):
        ci.normalize(dict(stars=[dict(star='木星',palace='寅',motion='逆行',retrograde=False)]))
    chart['遲留逆伏']+=' 木星逆'
    result=inspect(ci.normalize(chart))['結構判讀']
    assert result['精修分項']['官祿主行度']['狀態']=='衝突'
    assert '官祿主行度待核' in result['缺口']


def test_supplement_provenance(chart):
    pytest.importorskip('astronomy')
    chart.pop('晝夜')
    chart.pop('遲留逆伏')
    chart['timeline']=dict(birth_instant='2024-06-01T12:30:00+08:00')
    chart['config'].update(birth_timezone='Asia/Taipei',day_night_method='sunrise_inclusive_sunset_exclusive',
                           natal_physics=dict(precision='instant',birth_lat=25,birth_lon=121,
                                              coordinate='ECT',station_epsilon={'木星':0.001}))
    details=inspect(ci.normalize(chart))['結構判讀']['精修分項']
    assert details['晝夜']==dict(狀態='可列',值='晝',依據='本命日出沒補算')
    assert details['官祿主行度']['依據']=='本命日速補算'
    chart['晝夜']='夜'
    assert inspect(ci.normalize(chart))['結構判讀']['精修分項']['晝夜']['狀態']=='衝突'
