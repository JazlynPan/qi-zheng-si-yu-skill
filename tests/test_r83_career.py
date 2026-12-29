"""R83 僅用手列的合成條件測試，無真實出生資料。"""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]/'qi-zheng-si-yu/scripts'
sys.path.insert(0,str(SCRIPTS))
import career_structure as cs
import chart_lookup as lookup
import year_boundaries as y


@pytest.fixture
def chart():
    return dict(盤別='個人本命',命宮='亥宮',身宮='寅宮',命度='角木六度',晝夜='晝',
                config=dict(solar_month_branch='巳'),遲留逆伏='木星順行 水星順行',
                星曜宿度={'木星':{'宿':'角'}},
                落星={'寅宮':['木星','水星'],'丑宮':['金星'],'子宮':['土星','計都'],
                      '午宮':['羅睺'],'申宮':['太陽','太陰'],'巳宮':['紫氣','月孛'],'卯宮':['火星']})


def move(chart,star,to):
    for group in chart['落星'].values():
        if star in group:
            group.remove(star)
    if to:
        chart['落星'].setdefault(to+'宮',[]).append(star)


def inspect(chart, *segments):
    return cs.build(chart,lookup.plan(chart),[dict(segments=segments)])


def test_grounded_tables():
    # 查《御定五星精義》第 9、10 頁，特別核對日月和次恩。
    assert len(cs.sources())==24
    assert cs.sources()['流年']['line']==9
    assert cs.sources()['宮主']['book']=='御定五星精義'
    assert ''.join(lookup.STARS[cs.palace_lord(b)] for b in '子丑寅卯辰巳午未申酉戌亥')=='土土木火金水日月水金火木'
    expected={'太陽':'水孛 金 土計 木氣 火羅','太陰':'金 水孛 木氣 火羅 土計',
              '木星':'水孛 - 火羅 土計 金','火星':'木氣 - 土計 金 水孛',
              '土星':'火羅 - 金 水孛 木氣','金星':'土計 - 水孛 木氣 火羅','水星':'金 - 木氣 火羅 土計'}
    for name,short in expected.items():
        assert [''.join(lookup.STARS[n] for n in cs.roles()[name][role]) or '-'
                for role in ('恩','次恩','用','仇','難')]==short.split()


@pytest.mark.parametrize('index,life',list(enumerate('子丑寅卯辰巳午未申酉戌亥')))
def test_palaces(chart,index,life):
    chart['命宮']=life+'宮'
    result=inspect(chart)
    assert result['官祿']['官祿宮']['支']=='卯辰巳午未申酉戌亥子丑寅'[index]
    assert result['官祿']['官祿主']['星']=='火星 金星 水星 太陽 太陰 水星 金星 火星 木星 土星 土星 木星'.split()[index]


@pytest.mark.parametrize('label',lookup.LODGE_NAMES)
def test_twenty_eight_lodges(label):
    assert cs.degree_lord({'命度':label[0]+'宿三度'},[])==lookup.FULL[label[1]]


def test_independent_rulers(chart):
    chart.update(命度主='亢金龍',命度='亢金三度',身宮='午宮')
    result=inspect(chart)
    a=result['本命']['諸主']
    assert [a[k]['星'] for k in ('命宮主','命度主','身宮主')]==['木星','金星','太陽']
    assert '金星' in a['命宮主']['相對星表']['難']
    assert '木星' in a['命度主']['相對星表']['仇']
    assert result['官祿']['官主對身命']['命度主']['官祿主所屬']=='仇'
    assert a['命度主']['七強宮'] is True
    assert a['命度主']['宮職']=='福德'
    chart.update(命度='角木二度')
    with pytest.raises(ValueError,match='命度與度主宿名不一致'):
        inspect(chart)
    chart.update(命度主='金星')
    result=inspect(chart)
    assert result['本命']['諸主']['命度主'] is None
    assert result['結構判讀']['方向']=='待核'


@pytest.mark.parametrize('key',['命度','身宮','遲留逆伏','晝夜','星曜宿度','命宮','config'])
def test_missing_not_good_news(chart,key):
    del chart[key]
    status=inspect(chart)['結構判讀']
    if key=='命宮':
        assert status['方向']=='待核' and status['骨架缺口']
    else:
        assert status['方向']=='體用見恩' and status['未核精修項']
        assert not status['骨架缺口']


def test_conflicting_original_and_constant_scope(chart):
    for field in ('命主','命宮主','身宮主'):
        result=inspect(dict(chart,**{field:'土星'}))
        assert result['結構判讀']['方向']=='待核'
        assert result['本命']['口徑待核']
    assert inspect(dict(chart,boundary_warning=['宮界待查']))['結構判讀']['方向']=='待核'


def test_empty_house_needs_all_stars(chart):
    move(chart,'木星','亥')
    move(chart,'水星','丑')
    result=inspect(chart)['官祿']
    assert result['官祿宮']['空宮'] is True
    assert result['官祿主']['落支']=='亥'
    move(chart,'金星',None)
    partial=inspect(chart)
    assert partial['官祿']['官祿宮']['空宮'] is None
    assert partial['官祿']['分查']['本宮']['見難'] is None
    assert partial['結構判讀']['方向']=='待核'


def test_stress_relief_and_season(chart):
    initial=inspect(chart)
    assert initial['結構判讀']['方向']=='扶助線索較明確'
    # 在寅見金，寅午戌三合及申對宮也要查。
    for branch in '寅午戌申':
        move(chart,'金星',branch)
        result=inspect(chart)
        assert result['官祿']['分查']['本宮']['見難'] is True
        assert result['官祿']['分查']['本宮']['見恩用'] is True
        assert result['結構判讀']['方向']=='見制，仍須核制化'
    assert '春木逢金' not in str(result['結構判讀'])
    chart['config']['solar_month_branch']='卯'
    assert '春木逢金' in str(inspect(chart)['結構判讀'])
    assert not cs.seasonal_exception('金星',{'守照':[{'星':'羅睺'}]},'秋')
    assert cs.seasonal_exception('金星',{'守照':[{'星':'火星','位置':'同宮'}]},'秋')


@pytest.fixture
def pressure_chart():
    return dict(盤別='個人本命',命宮='子宮',身宮='子宮',命度主='女土',晝夜='夜',
               config=dict(solar_month_branch='午'),遲留逆伏='火星順行',
               星曜宿度={'火星':{'宿':'角'}},
               落星={'子宮':['土星','計都'],'午宮':['羅睺'],'亥宮':['月孛'],'卯宮':['水星'],
                     '丑宮':['木星','紫氣'],'寅宮':['火星'],'巳宮':['太陽','太陰','金星']})


def test_pressure_is_limited_to_checked_range(pressure_chart):
    chart=pressure_chart
    result=inspect(chart)
    assert result['結構判讀']['方向']=='受制線索較明確'
    assert result['官祿']['分查']['本宮']['見恩用'] is False
    assert '無救' not in str(result['結構判讀'])
    move(chart,'木星','未')
    assert inspect(chart)['結構判讀']['方向']=='見制，仍須核制化'


def test_both_sides_retained_and_not_voted(chart):
    move(chart,'土星','寅')
    move(chart,'羅睺','寅')
    move(chart,'計都','申')
    result=inspect(chart)
    pool=result['條文對照']
    assert pool['同題異向']
    assert {r['條號'] for r in pool['官祿直引']}=={'B2-33','B2-77'}
    assert result['結構判讀']['方向']=='尚無單一方向'
    assert not pool['相反線索']
    raw=deepcopy(result['結構判讀'])
    result['本命']['諸主']['命宮主']['相對星表']['恩'].clear()
    result['出處']['宮主'].clear()
    later=inspect(chart)
    assert later['本命']['諸主']['命宮主']['相對星表']['恩']
    assert later['出處']['宮主'] and later['結構判讀']==raw
    chart['晝夜']='夜'
    night=inspect(chart)['條文對照']
    assert night['同題異向']
    verse,=[r for r in night['官祿直引'] if r['條號']=='B2-77']
    assert verse['原句側重']=='扶助' and '夜半' in verse['時段限制']


def segment():
    return dict(start_utc='2025-03-01T00:00:00Z',end_utc='2025-04-01T00:00:00Z',
                scenario_id='civil+lichun',precision='instant',major_limit='寅',tai_sui_branch='申')


def test_time_and_natal_layers_are_separate(chart):
    seg=segment()
    old=inspect(chart)
    chain=[(y.instant(seg['start_utc']),{'土星':{'palace':'寅'},
                                          '火星':{'palace':'寅'}})]
    seg.update(y.segment_samples(chain,{},y.instant(seg['start_utc']),y.instant(seg['end_utc']),{}))
    result=inspect(chart,seg)
    assert old['結構判讀']==result['結構判讀']
    time,=result['分段引動']
    point,=time['交會']
    assert point['部位']==['官祿宮','官祿主落點']
    assert point['太歲四動']=='沖' and point['三層同支已觀測']
    assert [v['星'] for v in point['流曜到此']]==['土星']
    assert point['原守']==['水星','木星'] or point['原守']==['木星','水星']
    seg['coverage']['各星採樣數']['土星']=2
    assert inspect(chart,seg)['分段引動'][0]['交會'][0]['流曜到此'] is None
    seg['coverage']['各星採樣數']['土星']=1
    seg['transit_sample_ids']=['2025-05-01T00:00:00Z']
    assert inspect(chart,seg)['分段引動'][0]['交會'][0]['流曜到此'] is None


def test_no_cross_segment_borrowing(chart):
    seg=segment()
    result=inspect(chart,seg,dict(seg,precision='uncertain'),dict(seg,conflict=['盤面有異']))
    first,early,conflict=result['分段引動']
    assert first['交會'][0]['流曜到此'] is None
    assert first['交會'][0]['三層同支已觀測'] is None
    assert not early['交會'] and not conflict['交會']
    assert not inspect(chart)['分段引動']


def cli(chart,*args):
    done=subprocess.run([sys.executable,str(SCRIPTS/'chart_lookup.py'),*args],text=True,
                        input=json.dumps(chart),capture_output=True,check=True)
    return json.loads(done.stdout)


def test_cli_opt_in_and_unchanged_original(chart):
    ordinary=cli(chart,'--plan')
    richer=cli(chart,'--plan','--structure','career')
    assert richer.pop('事業結構')['結構判讀']['方向']=='扶助線索較明確'
    assert richer==ordinary


def test_cli_boundary_and_years(chart):
    pytest.importorskip('astronomy')
    chart['timeline']=dict(target_year=2025)
    chart['config'].update(event_timezone='Asia/Taipei')
    single=cli(chart,'--plan','--structure','career','--boundary-detail','--rule-check')['事業結構']
    many=cli(chart,'--scan-years','2025:2026','--structure','career','--boundary-detail')['事業結構']
    assert single['分段引動']==many['分段引動'][:len(single['分段引動'])]
    one,two,common=single['分段引動']
    assert one['太歲']!=two['太歲'] and one['起']==two['起']
    assert common['情境']=='civil+lichun'
    assert all(seg['大限'] is None for seg in many['分段引動'])


def test_day_and_season_independent(chart):
    standard=inspect(chart)['官祿']['官祿主']
    assert standard['有光'] and standard['時令對照']=='原段未分強弱'
    chart['晝夜']='夜'
    night=inspect(chart)
    assert night['官祿']['官祿主']['有光'] is False
    assert night['結構判讀']['方向']=='扶助線索較明確'
    assert '失光' in str(night['結構判讀']['參看附註'])
    chart['晝夜']='晝'
    chart['config']['solar_month_branch']='酉'
    autumn=inspect(chart)
    assert autumn['官祿']['官祿主']['有光']
    assert autumn['官祿']['官祿主']['時令對照']=='衰極'
    assert autumn['結構判讀']['方向']=='尚無單一方向'
    chart['config']['solar_month_branch']='辰'
    assert inspect(chart)['官祿']['官祿主']['時令對照']=='季月另核'


def test_help_needs_its_own_review(chart):
    chart['遲留逆伏']='木星順行 水星留逆'
    result=inspect(chart)
    helpers=result['官祿']['援星候選']
    water,=[r for r in helpers if r['星']=='水星']
    assert water['行度']=='留逆' and len(water['照見'])==2
    assert result['結構判讀']['方向']=='尚無單一方向'
    move(chart,'月孛','寅')
    extra,=[r for r in inspect(chart)['官祿']['援星候選'] if r['星']=='月孛']
    assert extra['取用角色']=='恩' and '七強宮' not in extra


def test_degree_lord_with_no_classical_row(chart):
    chart.update(命度主='月孛')
    chart.pop('命度')
    result=inspect(chart)
    assert result['本命']['諸主']['命度主'] is None
    assert result['結構判讀']['方向']=='待核'


def test_mars_cannot_transfer_between_segments(chart):
    seg=segment()
    stamp=y.instant(seg['start_utc'])
    chain=[(stamp,{'火星':{'palace':'寅','motion':'逆'}})]
    seg.update(y.segment_samples(chain,y.qualify_mars(chain),stamp,y.instant(seg['end_utc']),{}))
    sample,=inspect(chart,seg)['分段引動']
    assert sample['交會'][0]['流曜到此']==[dict(星='火星',相對角色='用',同支時點=[seg['start_utc']])]
    seg['start_utc']='2025-03-02T00:00:00Z'
    stale,=inspect(chart,seg)['分段引動']
    assert not stale['採樣星'] and stale['交會'][0]['流曜到此'] is None
    assert stale['採樣核對']=='時間或編號不符'


def test_local_eph_through_cli(chart):
    pytest.importorskip('astronomy')
    chart['timeline']=dict(target_year=2025)
    chart['config'].update(event_timezone='Asia/Taipei',tai_sui_boundary='civil',
        coord_system='ECT',degree_model='uniform_30',xiu_system='回歸今宿',
        local_ephemeris=dict(zero_branch='戌',branch_step=-1,utc_time='9:5',step_days=15))
    args=('--boundary-detail','--local-ephemeris','--structure','career')
    one=cli(chart,'--plan',*args)['事業結構']
    many=cli(chart,'--scan-years','2025:2025',*args)['事業結構']
    assert one==many and one['分段引動']
    for segment_row in one['分段引動']:
        assert segment_row['採樣核對']=='已核'
        assert '土星' in segment_row['採樣星']
        assert '紫氣' not in segment_row['採樣星']
        assert segment_row['大限'] is None


def test_other_book_kept_separate(chart):
    move(chart,'木星','戌')
    chart['身宮']='戌宮'
    wealth=inspect(chart)['官祿']['官祿主']
    assert wealth['宮職']=='財帛' and wealth['七強宮'] is True
    assert '次弱' in wealth['宮強異說'] and '近強' in wealth['宮強異說']
    move(chart,'木星','卯')
    travel=inspect(chart)['官祿']['官祿主']
    assert travel['宮職']=='遷移' and travel['七強宮'] is False
    assert '近強' in travel['宮強異說']


def test_support_cannot_reverse_a_structure(chart,monkeypatch):
    move(chart,'羅睺','寅')
    move(chart,'計都','申')
    before=inspect(chart)
    assert not before['條文對照']['相反線索']
    assert 'B2-33' in [r['條號'] for r in before['條文對照']['官祿直引']]
    monkeypatch.setattr(cs.rc,'catalog',lambda: [])
    after=inspect(chart)
    assert not after['條文對照']['官祿直引']
    assert before['結構判讀']==after['結構判讀']


def test_independent_of_unrelated_metadata(chart):
    before=inspect(chart)
    chart.update(年干='甲',年支='戌')
    after=inspect(chart)
    assert before['結構判讀']==after['結構判讀']


def test_zheng_structure_geometry_without_guessing():
    import chart_import as ci
    config=dict(xiu_system='shoushi',coord_system='equatorial',degree_model='ancient_30_4375',
                tongxian_method='degree_split',limit_system='dongwei_100_5')
    cases=cs.t.table('zheng-charts')['charts']
    assert len(cases)==40
    blocked = []
    for case in cases:
        chart=ci.normalize(case,'zheng',config=config,notes=[])
        report=inspect(chart)
        branch=case['printed']['lifePalace']
        office=dict(zip('子丑寅卯辰巳午未申酉戌亥','卯辰巳午未申酉戌亥子丑寅'))[branch]
        assert report['官祿']['官祿宮']['支']==office
        assert report['官祿']['官祿主']['落支']
        assert report['本命']['月份原標']==chart['月份']
        if not chart.get('身宮'):
            assert report['本命']['諸主']['身宮主'] is None
            status=report['結構判讀']
            assert '身宮待核' in status['未核精修項']
            if status['骨架缺口']:
                assert status['方向']=='待核'
                blocked.extend(status['骨架缺口'])
            else:
                assert status['證據層次']=='體用骨架初判（缺精修項）'
                assert status['方向'].startswith('體用')
        if not config.get('solar_month_branch'):
            assert report['本命']['四時'] is None
    assert sorted(blocked)==sorted(['本命缺星：水星','本命缺星：金星'])


def test_documented_sample_is_reproducible():
    pytest.importorskip('astronomy')
    path=SCRIPTS.parents[1]/'docs/檢查/R83_事業合成盤.json'
    sample=json.loads(path.read_text('utf8'))
    output=cli(sample,'--plan','--boundary-detail','--structure','career')['事業結構']
    assert output['條文對照']['同題異向']
    assert output['結構判讀']['方向']=='見制，仍須核制化'
    civil,lichun,common,after=output['分段引動']
    assert (civil['太歲'],lichun['太歲'],common['太歲'])==('申','未','申')
    assert (common['大限'],after['大限'])==('丑','寅')
    assert after['交會'][0]['三層同支已觀測'] is None


def test_dignity_needs_independent_support(chart):
    initial=inspect(chart)
    move(chart,'水星','丑')
    after=inspect(chart)
    assert initial['結構判讀']['方向']=='扶助線索較明確'
    assert after['官祿']['官祿主']['歸垣'] and after['官祿']['官祿主']['升殿']
    assert after['官祿']['官祿宮']['見']['恩'] is False
    assert after['結構判讀']['方向']=='尚無單一方向'


def test_seeing_help_alone_is_not_dignity(chart):
    move(chart,'木星','丑')
    chart['星曜宿度']['木星']['宿']='尾'
    after=inspect(chart)
    assert after['官祿']['官祿宮']['見']['恩']
    assert not after['官祿']['官祿主']['歸垣'] and not after['官祿']['官祿主']['升殿']
    assert after['結構判讀']['方向']!='扶助線索較明確'


@pytest.mark.parametrize('month,season',list(zip('寅卯辰巳午未申酉戌亥子丑','春春春夏夏夏秋秋秋冬冬冬',strict=True)))
def test_calendar_months_are_complete(chart, month, season):
    chart['config']['solar_month_branch']=month
    result=inspect(chart)
    assert result['本命']['四時']==season
    assert not result['結構判讀']['缺口']
    if month in '辰未戌丑':
        assert result['官祿']['官祿主']['時令對照']=='季月另核'
    if month=='子':
        assert cs.season_hint('水星',month)=='得令'


def test_winter_control_as_reported(chart):
    chart.update(命宮='巳宮',命度='翼宿',命度主='火',星曜宿度={'木星':{'宿':'箕'},'水星':{'宿':'尾'}})
    chart['config']['solar_month_branch']='子'
    result=inspect(chart)
    assert result['官祿']['官祿宮']['支']=='申'
    assert result['官祿']['官祿主']['星']=='水星'
    assert result['本命']['諸主']['身宮主']['升殿'] is False


@pytest.mark.parametrize('cause,reason',[
    ('四餘','四餘另核'),('弱宮','七強以外'),('行度','行度待核')])
def test_unverified_assistance(chart,cause,reason):
    assert inspect(chart)['結構判讀']['方向']=='扶助線索較明確'
    if cause=='四餘':
        move(chart,'水星','亥')
        move(chart,'月孛','寅')
    elif cause=='弱宮':
        for star,where in [('水星','午'),('土星','卯'),('計都','亥'),('羅睺','巳')]:
            move(chart,star,where)
    else:
        chart['遲留逆伏']='木星順行'
    result=inspect(chart)
    helper,=[h for h in result['官祿']['援星候選'] if h['取用角色']=='恩']
    if cause=='弱宮':
        assert helper['自身見難'] is False and helper['有光']
    assert reason in str(helper['限制'])
    assert reason in str(result['結構判讀']['另核'])
    assert result['結構判讀']['方向']=='尚無單一方向'


@pytest.mark.parametrize('key,value',[('七強宮',None),('有光',None),
                                       ('自身見難',None),('自身見難',True)])
def test_untrusted_helper_qualities_do_not_pass(chart,key,value):
    helper,=[r for r in inspect(chart)['官祿']['援星候選'] if r['星']=='水星']
    assert not cs.helper_limits(helper)
    helper[key]=value
    assert cs.helper_limits(helper)


def test_weak_body_is_recorded_separately(chart):
    chart['身宮']='辰宮'
    move(chart,'金星','卯')
    result=inspect(chart)
    assert result['本命']['諸主']['身宮主']['七強宮'] is False
    assert '身宮主落處' in str(result['結構判讀']['參看附註'])
    assert result['結構判讀']['方向']=='扶助線索較明確'


@pytest.mark.parametrize('month,life,where,star,phrase',[
    ('辰','亥','申','金星','春木逢金'),('戌','午','酉','火星','秋金逢火')])
def test_season_exceptions_require_actual_seasonal_strength(chart,month,life,where,star,phrase):
    chart['命宮']=life+'宮'
    chart['config']['solar_month_branch']=month
    move(chart,star,where)
    assert phrase not in str(inspect(chart)['結構判讀'])
    chart['config']['solar_month_branch']={'辰':'卯','戌':'酉'}[month]
    assert phrase in str(inspect(chart)['結構判讀'])


def test_only_invalid_star_removed_from_segment(chart):
    seg=segment()
    stamp=y.instant(seg['start_utc'])
    chain=[(stamp,{'土星':{'palace':'寅'},'木星':{'palace':'丑'}})]
    seg.update(y.segment_samples(chain,{},stamp,y.instant(seg['end_utc']),{}))
    seg['coverage']['各星採樣數']['木星']=3
    old=deepcopy(seg)
    result=inspect(chart,seg)
    layer,=result['分段引動']
    assert layer['採樣星']==['土星'] and layer['剔除星']=={'木星':'採樣數不符'}
    hit,=layer['交會'][0]['流曜到此']
    assert hit['星']=='土星' and hit['相對角色']=='仇'
    assert layer['交會'][0]['三層同支已觀測']
    assert old==seg and result['結構判讀']==inspect(chart)['結構判讀']
    seg['coverage']['各星採樣數'].update(木星=1,土星=2)
    second,=inspect(chart,seg)['分段引動']
    assert second['採樣星']==['木星']
    assert second['交會'][0]['流曜到此']==[]
    assert second['交會'][0]['三層同支已觀測'] is False


def test_no_contradiction_against_a_provisional_or_missing_direction(chart):
    move(chart,'羅睺','寅')
    move(chart,'計都','申')
    chart.pop('config')
    for branch in ('丑',None):
        move(chart,'金星',branch)
        result=inspect(chart)
        assert not result['條文對照']['相反線索']
        assert result['結構判讀']['方向']==('體用見恩（另有限制）' if branch else '待核')
        if branch:
            assert '自身見難' in str(result['結構判讀']['初判限制'])


def test_noon_life_priority_and_simultaneous_exceptions(chart):
    chart.update(命宮='午宮',命度='箕水二度',遲留逆伏='金星順行 土星順行 水星順行',
                 星曜宿度={'金星':{'宿':'亢'}},晝夜='夜')
    chart['落星']={'午宮':['太陽','太陰'],'酉宮':['金星','土星'],'丑宮':['水星'],
                 '戌宮':['木星','月孛'],'亥宮':['紫氣'],'辰宮':['火星'],'申宮':['羅睺'],'寅宮':['計都']}
    chart['config']['solar_month_branch']='申'
    out=inspect(chart)
    assert out['官祿']['官祿宮']['支']=='酉'
    assert out['本命']['主查']==['命宮主']
    assert '命度主落處在七強以外' in str(out['結構判讀']['參看附註'])
    assert '命度主落處' not in str(out['結構判讀']['另核'])
    chart['命度']='星日二度'
    assert inspect(chart)['本命']['主查']==['命宮主','命度主']
    chart['命宮']='亥宮'
    assert inspect(chart)['本命']['主查']==['命度主']


def test_month_comparison_requires_explicit_options(chart):
    chart['月份']='正月'
    chart['config']={}
    assert inspect(chart)['節月並查'] is None
    chart['config']['solar_month_candidates']=['寅','卯']
    original=deepcopy(chart)
    result=cli(chart,'--plan','--structure','career')['事業結構']
    assert result['節月並查']['候選一致項']['官祿主時令']=='得令'
    assert result['本命']['四時'] is None and result['結構判讀']['未核精修項']
    assert original==chart
    chart['config']['solar_month_candidates']=['卯','辰']
    move(chart,'金星','申')
    result=inspect(chart)['節月並查']
    assert result['候選一致項']['四時']=='春'
    assert '官祿主時令' not in result['候選一致項']
    early,late=result['分案']
    assert '春木逢金' in str(early) and '春木逢金' not in str(late)


@pytest.mark.parametrize('options',[['子'],['子','子'],['子','一'],['丑',None],'卯辰'])
def test_month_comparison_rejects_ambiguous_input(chart,options):
    chart['config']={'solar_month_candidates':options}
    with pytest.raises(ValueError,match='候選月支'):
        inspect(chart)


def test_month_comparison_does_not_override_known_month(chart):
    chart['config']['solar_month_candidates']=['寅','卯']
    with pytest.raises(ValueError,match='已定節月'):
        inspect(chart)


def test_confirmed_direction_can_have_opposite_verse(pressure_chart):
    pressure_chart['config']['natal_benefics']=['土星']
    move(pressure_chart,'太陽','卯')
    result=inspect(pressure_chart)
    assert result['結構判讀']['方向']=='受制線索較明確'
    assert 'B2-32' in result['條文對照']['相反線索']


def test_zheng_inferred_boundary_warnings_still_block():
    import chart_import as ci
    config=dict(xiu_system='shoushi',coord_system='equatorial',degree_model='ancient_30_4375',
                tongxian_method='degree_split',limit_system='dongwei_100_5')
    blocked=warnings=0
    for case in cs.t.table('zheng-charts')['charts']:
        chart=ci.normalize(case,'zheng',config=config,notes=[],use_inferred_year=True)
        status=inspect(chart)['結構判讀']
        if chart.get('boundary_warning'):
            warnings+=1
            assert status['方向']=='待核'
        if status['骨架缺口']:
            blocked+=1
    assert (blocked,warnings)==(5,3)
