"""只使用合成盤，年界、單變因、反例、退階與資料隔離。"""
from copy import deepcopy
from datetime import timedelta
import json
import subprocess
import sys

import pytest
from test_r83_career import lookup, move, cli, SCRIPTS, segment, y
from test_r835 import WITNESSES, construct
import chart_import as ci
import year_comparison as yc
import structure_brief


def original(rescue=True):
    chart=dict(盤別='個人本命',命宮='亥宮',身宮='寅宮',晝夜='晝',年支='子',
               config=dict(solar_month_branch='子',natal_gender='女'),
               遲留逆伏='木星順行 金星順行 水星順行',
               落星={'寅宮':['金星','木星'],'申宮':['水星'],'亥宮':['羅睺'],
                     '巳宮':['太陽','太陰','土星','火星','月孛','紫氣','計都']})
    if not rescue:
        chart['晝夜']='夜'
        chart['config']['solar_month_branch']='酉'
        move(chart,'木星','辰')
        move(chart,'水星','巳')
    return chart


def reading(chart,topic='官祿'):
    ctx=yc.ps.rc.context(chart,lookup.plan(chart))
    return yc.judge(ctx,yc.ps.house(ctx,topic),[])


def window(year,small='寅',major='寅',tai='申',point='寅',star='木星',mode='civil',month=3):
    a=y.instant(f'{year}-{month:02}-01T00:00:00Z')
    b=a+timedelta(days=25)
    seg=dict(segment(),start_utc=y.iso(a),end_utc=y.iso(b),major_limit=major,
             small_limit=small,tai_sui_branch=tai,scenario_id=mode)
    chain=[(a,{star:{'palace':point}})] if point else []
    seg.update(y.segment_samples(chain,{},a,b,{}))
    return seg


def analyze(chart,years):
    return yc.build(chart,lookup.plan(chart),years,'all')


def one(chart,seg):
    return analyze(chart,[dict(年份=2025,segments=[seg])])['宮位層']['官祿']['同段證據'][0]


def test_operative_rescue_with_counterexample():
    chart=original()
    result=reading(chart)
    assert result['方向']==yc.POS and result['救應星']==['水星']
    assert result['正恩逐星'][0]['長生']
    assert reading(original(False))['方向']==yc.NEG
    assert result['守照']['難']==['金星']
    assert result['守照']['恩']==['水星']


@pytest.mark.parametrize('variant',['night','month','season','weak','motion','hidden','clash','partial','missing'])
def test_do_not_promote(variant):
    chart=original()
    if variant=='night':
        chart['晝夜']='夜'
    if variant=='month':
        chart['config'].pop('solar_month_branch')
    if variant=='season':
        chart['config']['solar_month_branch']='卯'
    if variant=='weak':
        move(chart,'水星','午')
    if variant=='motion':
        chart['遲留逆伏']=chart['遲留逆伏'].replace('水星順行','水星伏逆')
    if variant=='hidden':
        move(chart,'水星',None)
    if variant=='clash':
        move(chart,'土星','申')
    if variant=='partial':
        # 缺仇星不能排除破恩。原缺太陽案例另驗表外缺星。
        move(chart,'土星',None)
    if variant=='missing':
        chart.pop('遲留逆伏')
    result=reading(chart)
    assert result['方向']==yc.OPEN and not result['救應星']
    assert result['保留']


@pytest.mark.parametrize('variant',['逆','留','伏逆','留逆','遲'])
def test_adverse_delay_is_material(variant):
    chart=original(False)
    chart['遲留逆伏']='木星順行 金星'+variant
    assert reading(chart)['方向']==yc.OPEN


def test_day_night_do_not_deadlock_or_create_support():
    for life,month,node,where in WITNESSES:
        for day in ['晝','夜']:
            chart=construct(life,month,node,where,day)
            result=reading(chart)
            assert result['方向']==yc.POS
            move(chart,result['已核正恩'][0],None)
            assert reading(chart)['方向']!=yc.POS


def test_strict_inclusion_without_votes():
    chart=original()
    windows=[
        window(2025),window(2026,major='未'),window(2027,small='丑',major='未'),
        window(2028,small='丑',major='未',point='未'),window(2029,small='丑',major='未',point='未',tai='巳')]
    years=[dict(年份=n,segments=[row]) for n,row in enumerate(windows,2025)]
    report=analyze(chart,years)
    out=report['宮位層']['官祿']
    assert [t['年份'] for t in out['各年界查證順序']['civil']]==[[2025],[2026],[2027],[2028],[2029]]
    assert out['同段證據'][0]['逐點'][0]['層別']=='大小限歲流同引'
    assert out['同段證據'][0]['逐點'][0]['部位']==['本宮','宮主落點']
    assert out['同段證據'][0]['逐點'][0]['引動'].count('小限')==1
    assert all(set(item['依據']+item['結構']['依據'])<=report['出處'].keys()
               for item in report['宮位層'].values())


def test_small_master_separate_and_missing_is_unknown():
    c=original()
    check=one(c,window(2025,small='亥'))
    assert check['小限主']=='木星' and check['小限主落支']=='寅'
    assert check['逐點'][0]['小限依據']==['小限主臨']
    assert check['逐點'][0]['小限歲流同引']
    for seg in [window(2025,small='unresolved'),window(2025,point=None)]:
        assert one(c,seg)['逐點'][0]['小限歲流同引'] is None


def test_no_composite_across_clocks_or_periods():
    y1=dict(年份=2025,segments=[window(2025,small='丑'),window(2025,point='未',month=5),
                                  window(2025,mode='lichun')])
    y2=dict(年份=2026,segments=[window(2026),window(2026,small='丑',mode='lichun')])
    out=analyze(original(),[y1,y2])['宮位層']['官祿']
    order=out['各年界查證順序']
    assert order['civil'][0]['年份']==[2026]
    assert order['lichun'][0]['年份']==[2025]
    assert len(order['civil'][1]['各年最完整見證'][0]['同段條件'])==2


def test_exclude_bad_dates_empty_and_unrelated_stars():
    c=original()
    seg=window(2025)
    seg['precision']='uncertain'
    results=analyze(c,[dict(年份=2025,segments=[seg])])['宮位層']['官祿']
    assert not results['各年界查證順序'] and results['未列入段']
    seg=window(2025)
    seg['coverage']['各星採樣數']['木星']=0
    assert one(c,seg)['逐點'][0]['流曜'] is None
    move(c,'木星','卯')
    move(c,'金星','卯')
    empty=one(c,window(2025))['逐點'][0]
    assert empty['流曜'] and not empty['原守'] and not empty['小限歲流同引']
    assert '原流同支' not in empty['引動']


def test_no_cross_topic_or_refinement_leakage():
    chart=original()
    years=[dict(年份=2025,segments=[window(2025)])]
    baseline=analyze(chart,years)
    deep=deepcopy(chart)
    deep.update(命度主='角木',星曜宿度={'木星':{'宿':'角','度':2}})
    refined=analyze(deep,years)
    assert baseline['宮位層']==refined['宮位層']
    assert refined['精修層']['命度主']=='木星'
    assert refined['精修層']['各宮']['官祿']['升殿'] is True
    chart['config'].pop('natal_gender')
    without=analyze(chart,years)
    assert without['宮位層']['夫妻']['結構']['方向']==yc.OPEN
    for name in ('官祿','財帛','田宅'):
        assert baseline['宮位層'][name]==without['宮位層'][name]
    chart['boundary_warning']=['宮界待核']
    assert all(not p['各年界查證順序'] for p in analyze(chart,years)['宮位層'].values())


def test_original_transit_does_not_flip_facts():
    # 酉命，官祿在子。年度流曜只取慢星與四餘，土主、木難。
    c=dict(盤別='個人本命',命宮='酉宮',身宮='寅宮',晝夜='夜',年支='子',
           config=dict(solar_month_branch='卯'),遲留逆伏='木星順行 土星順行',
           落星={'子宮':['木星'],'辰宮':['土星'],'酉宮':['羅睺'],
                 '卯宮':['太陽','太陰','金星','火星','月孛','紫氣','計都','水星']})
    seg=window(2025,small='子',point='子',star='木星')
    row=one(c,seg)['逐點'][0]
    assert row['同向複核']['查證方向']==yc.NEG
    other=window(2025,small='子',point='子',star='土星')
    assert one(c,other)['逐點'][0]['同向複核']['查證方向']==yc.OPEN
    assert reading(c)['方向']==yc.NEG


def test_true_incomparable_and_tied():
    s={2021:{frozenset('甲乙')},2022:{frozenset('甲丙丁')},2023:{frozenset('甲乙')}}
    assert yc.strata(s)==[[2021,2022,2023]]


def test_import_and_birthday_turn():
    pytest.importorskip('astronomy')
    chart=original()
    cfg=dict(chart['config'],xiaoxian_start='mingxue_zhongqi',after_zhongqi=False,
             xiaoxian_handover='birthday',birth_timezone='Asia/Taipei',event_timezone='UTC')
    chart.update(config=cfg,timeline=dict(xiaoxian_source='合成生日交接',birth_instant='2000-05-02T01:00:00+08:00'))
    raw=ci.normalize(chart)
    assert raw['config']['after_zhongqi'] is False
    segments=y.split_year(raw,2026)['segments']
    visible=analyze(raw,[dict(年份=2026,segments=segments)])['宮位層']['官祿']['同段證據']
    start='2026-05-01T17:00:00Z'
    before=next(x for x in visible if x['迄']==start)
    after=next(x for x in visible if x['起']==start)
    assert before['小限']!=after['小限'] and before['太歲']==after['太歲']
    assert len({x['小限'] for x in visible if x['起']<start})==1


def test_cli_real_engine_and_unchanged_default():
    pytest.importorskip('astronomy')
    raw=json.loads((SCRIPTS.parents[1]/'docs/檢查/R91_五年合成盤.json').read_text())
    flags=['--scan-years','2026:2030','--structure','all','--boundary-detail','--local-ephemeris']
    before=cli(raw,*flags,'--contact-windows')
    after=cli(raw,*flags,'--compare-years')
    comp=after.pop('候選年比較')
    assert before==after
    result=comp['宮位層']['官祿']
    assert result['各年界查證順序']['civil'][0]['年份']==[2030]
    assert result['各年界查證順序']['lichun'][0]['年份']==[2030]
    assert all(row['結構']['適用'] for row in comp['宮位層'].values())
    assert comp['精修層']['同經彙整']==before['應期事實']['同經彙整']
    fresh=comp['精修層']['各宮']
    assert fresh['夫妻']['同經時窗序號']==fresh['田宅']['同經時窗序號']
    assert fresh['夫妻']['同經時窗序號'] and fresh['官祿']['同經時窗序號'] is None
    raw['timeline'].pop('natal_ect')
    raw.pop('命度主')
    raw.pop('命度')
    raw.pop('星曜宿度')
    minimal=cli(raw,*flags,'--compare-years')['候選年比較']
    assert minimal['宮位層']==comp['宮位層']
    assert '2030' in structure_brief.render(dict(before,候選年比較=comp))


def test_compare_requires_explicit_segment_contract():
    done=subprocess.run([sys.executable,str(SCRIPTS/'chart_lookup.py'),'--plan','--compare-years'],
                        text=True,input='{}',capture_output=True)
    assert done.returncode==2 and '--boundary-detail' in done.stderr


@pytest.mark.parametrize('name,branch,star',[('官祿','寅','木星'),('夫妻','巳','土星'),
                                              ('財帛','戌','木星'),('田宅','申','土星')])
def test_topic_anchors_are_local(name,branch,star):
    c=original()
    if name=='財帛':
        move(c,'太陰','戌')
    seg=window(2025,small=branch,tai=branch,point=branch,star=star)
    data=analyze(c,[dict(年份=2025,segments=[seg])])['宮位層']
    target=data[name]['同段證據'][0]['逐點'][0]
    assert target['支']==branch and target['四動']=='填' and target['小限歲流同引']
    for key,result in data.items():
        if key!=name:
            assert not result['同段證據'][0]['逐點'][0]['小限歲流同引']


def test_parity_when_refinement_and_calendar_are_unavailable():
    c=original()
    c['config'].pop('solar_month_branch')
    years=[dict(年份=2025,segments=[window(2025)]),dict(年份=2026,segments=[window(2026,small='丑')])]
    result=analyze(c,years)
    first=result['宮位層']['官祿']
    assert first['各年界查證順序']['civil'][0]['年份']==[2025]
    assert first['結構']['方向']==yc.OPEN
    assert result['精修層']['命度主'] is None
    assert result['精修層']['度主疑點']
    move(c,'木星',None)
    assert not analyze(c,years)['宮位層']['官祿']['各年界查證順序']


def test_unsupported_rescue_not_carried_to_marriage():
    c=original()
    c['命宮']='申宮'
    assert reading(c,'夫妻')['方向']==yc.OPEN
    assert not reading(c,'夫妻')['救應星']


def test_no_union_of_two_positions_and_no_ranking_of_uncertain_year():
    c=original()
    move(c,'木星','辰')
    # 小限只到寅，主落辰，流曜落巳。不能拿別宮的流曜補足。
    seg=window(2025,small='寅',point='巳')
    assert all(not row['小限歲流同引'] for row in one(c,seg)['逐點'])
    data=analyze(c,[dict(年份=2025,segments=[dict(seg,conflict=['年界衝突'])])])
    assert not data['宮位層']['官祿']['各年界查證順序']


def test_no_hardcoded_date_and_no_inplace_mutation():
    c=original()
    inputs=[dict(年份=n,segments=[window(n)]) for n in (2020,2021,2022)]
    old=deepcopy(inputs)
    result=analyze(c,inputs)
    assert inputs==old
    assert result['宮位層']['官祿']['各年界查證順序']['civil'][0]['年份']==[2020,2021,2022]
    result['出處']['制化'].clear()
    assert analyze(c,inputs)['出處']['制化']['source_card_id']=='6f0eeee4e236424d'


@pytest.mark.parametrize('tai,move_name',[('卯','填'),('酉','沖'),('亥','吊'),('寅','迎')])
def test_supported_event_requires_original_same_star(tai,move_name):
    c=construct(*WITNESSES[0])
    seg=window(2025,small='卯',point='卯',tai=tai)
    row=one(c,seg)['逐點'][0]
    assert row['四動']==move_name and row['同向複核']['查證方向']==yc.POS
    other=window(2025,small='卯',point='卯',tai=tai,star='土星')
    row=one(c,other)['逐點'][0]
    assert row['小限歲流同引'] and row['同向複核']['查證方向']==yc.OPEN


def test_interval_tie_is_not_a_score():
    c=original()
    seg=window(2025)
    single=analyze(c,[dict(年份=2025,segments=[seg])])['宮位層']['官祿']
    a=y.instant(seg['start_utc'])
    repeated=[(a+timedelta(days=i),{'木星':{'palace':'寅'}}) for i in range(5)]
    seg.update(y.segment_samples(repeated,{},a,y.instant(seg['end_utc']),{}))
    multi=analyze(c,[dict(年份=2025,segments=[seg])])['宮位層']['官祿']
    assert single['各年界查證順序']==multi['各年界查證順序']


@pytest.mark.parametrize('star',['太陽','紫氣'])
def test_unrelated_missing_star_preserves_confirmed_rescue(star):
    c=original()
    move(c,star,None)
    r=reading(c)
    assert r['缺星角色']=={star:'表外'} and star in str(r['保留'])
    assert r['方向']==yc.POS and r['救應星']==['水星']
    c=original(False)
    move(c,star,None)
    assert reading(c)['方向']==yc.NEG


@pytest.mark.parametrize('star,role',[('金星','難'),('水星','恩'),('火星','用'),('月孛','恩')])
def test_missing_threat_or_possible_support_blocks_adverse(star,role):
    c=original(False)
    assert reading(c)['方向']==yc.NEG
    move(c,star,None)
    r=reading(c)
    assert r['缺星角色']=={star:role} and r['方向']==yc.OPEN


@pytest.mark.parametrize('idx,role,expected',[
    (0,'恩',yc.POS),(1,'仇',yc.OPEN),(2,'用',yc.OPEN),(8,'表外',yc.POS),(9,'難',yc.OPEN)])
def test_missing_qi_depends_on_lord_and_helper(idx,role,expected):
    c=construct(*WITNESSES[idx])
    assert reading(c)['方向']==yc.POS
    move(c,'紫氣',None)
    r=reading(c)
    assert r['缺星角色']=={'紫氣':role} and r['方向']==expected
    if idx==2:
        assert '援星自身仇星缺位' in str(r['正恩逐星'])
    if idx==0:
        assert r['已核正恩']==['木星']
        move(c,'木星',None)
        assert reading(c)['方向']==yc.OPEN


@pytest.mark.parametrize('major,small,via',[
    ('卯','丑','大限歲流同引'),('丑','卯','小限歲流同引'),('卯','卯','大小限歲流同引'),
    ('丑','丑',None),('卯',None,'大限歲流同引'),(None,'卯','小限歲流同引')])
def test_limit_source_and_ten_star_response(major,small,via):
    c=construct(*WITNESSES[0])
    move(c,'紫氣',None)
    def check(**changes):
        args=dict(major=major,small=small,point='卯',tai='卯')
        return one(c,window(2025,**(args|changes)))['逐點'][0]
    row=check()
    assert row['大限歲流同引'] is (None if major is None else major=='卯')
    assert row['小限歲流同引'] is (None if small is None else small=='卯')
    assert row['同引來源']==row['同向複核']['同引來源']==via
    assert row['同向複核']['查證方向']==(yc.POS if via else yc.OPEN)
    if via:
        assert row['層別']==via
    for other in (check(point=None),check(star='土星'),check(tai=None),check(tai='辰')):
        assert other['同向複核']['查證方向']==yc.OPEN
    move(c,'水星',None)
    assert check()['同向複核']['查證方向']==yc.OPEN


def test_major_only_negative_response_requires_known_difficulty():
    c=construct(*WITNESSES[9],day='夜')
    c['config']['solar_month_branch']='卯'
    for star in yc.ps.STARS:
        move(c,star,{'土星':'辰','木星':'子','羅睺':'酉'}.get(star,'卯'))
    seg=window(2025,major='子',small='卯',tai='子',point='子')
    row=one(c,seg)['逐點'][0]
    assert row['同引來源']=='大限歲流同引'
    assert row['同向複核']['查證方向']==yc.NEG
    move(c,'紫氣',None)
    assert one(c,seg)['逐點'][0]['同向複核']['查證方向']==yc.OPEN


@pytest.mark.parametrize('idx,star',[(0,'月孛'),(1,'羅睺'),(2,'計都'),(9,'紫氣')])
def test_other_dangers_are_reported_without_invented_motion(idx,star):
    c=construct(*WITNESSES[idx])
    point=yc.ps.t.shift(c['命宮'][0],3)
    move(c,star,point)
    if star in ('羅睺','計都'):
        move(c,'計都' if star=='羅睺' else '羅睺',yc.ps.t.shift(point,6))
    r=reading(c)
    assert star in r['守照']['難'] and '四餘不套五星' in str(r['保留'])
    assert r['方向']!=yc.NEG
    assert not any({'太陽','太陰'} & set(g['難']) for g in yc.ps.roles().values())


def test_main_before_secondary_only_with_matching_evidence():
    for extra in [set(),{'太歲'},{'原流同支'},{'太歲','原流同支'}]:
        a,b=(frozenset(extra|{k}) for k in ['大限','小限'])
        assert yc.strata({1:{b},2:{a},3:{a|b},4:{a,b}})==[[3],[2,4],[1]]
    assert yc.strata({1:{frozenset(['大限'])},2:{frozenset(['小限','太歲'])}})==[[1,2]]


def test_priority_reports_true_witnesses_without_inventing_the_other_limit():
    c=construct(*WITNESSES[0])
    def year(n,major,small):
        return dict(年份=n,segments=[window(n,major=major,small=small,point='卯',tai='卯')])
    result=analyze(c,[year(2025,'丑','卯'),year(2026,'卯','丑')])
    order=result['宮位層']['官祿']['各年界查證順序']['civil']
    assert [r['年份'] for r in order]==[[2026],[2025]]
    first=order[0]['各年最完整見證'][0]
    assert '小限' not in first['同段條件'][0]
    assert first['回查'][0]['同引來源']=='大限歲流同引'
    assert '大限歲流同引' in ''.join(structure_brief.year_order(result))
