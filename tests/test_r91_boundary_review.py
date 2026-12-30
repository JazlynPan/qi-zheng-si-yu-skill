"""只用合成宮位與採樣，隔離婚姻旁證及跨界複核。"""
from datetime import timedelta
import pytest
from test_r91_year_comparison import original, move, window, analyze, y, structure_brief, yc


def marriage_sample(point='申',star='月孛',year=2040):
    return window(year,major=point,small=point,tai=point,point=point,star=star)


def at_point(result,point):
    return next(row for row in result['宮位層']['夫妻']['同段證據'][0]['逐點'] if row['支']==point)


@pytest.mark.parametrize('point',['巳','申'])
@pytest.mark.parametrize('natal',['酉',None])
def test_marriage_transit_only_kept_as_observation(point,natal):
    c=original()
    move(c,'月孛',natal)
    data=analyze(c,[dict(年份=2040,segments=[marriage_sample(point)])])
    row=at_point(data,point)
    assert row['流曜'][0]['星']=='月孛' and row['原守']
    assert row['流孛旁證']['本命孛支']==natal
    assert set(row['流孛旁證']['依據'])<=data['出處'].keys()
    assert row['引動']==['大限','小限','太歲']
    assert not row['同引來源'] and row['同向複核']['查證方向']==yc.OPEN
    assert '保留為旁證' in ''.join(structure_brief.year_order(data))


@pytest.mark.parametrize('point',['巳','申'])
def test_same_apogee_keeps_original_evidence_without_inferring_marriage(point):
    c=original()
    move(c,'月孛',point)
    row=at_point(analyze(c,[dict(年份=2040,segments=[marriage_sample(point)])]),point)
    assert row['原流同星']==['月孛'] and not row['流孛旁證']
    assert row['同引來源']=='大小限歲流同引'
    assert row['同向複核']['查證方向']==yc.OPEN


def test_other_anchor_and_repeat_are_not_corroboration():
    c=original()
    move(c,'月孛','巳')
    seg=marriage_sample()
    a,b=map(y.instant,[seg['start_utc'],seg['end_utc']])
    samples=[(a+timedelta(days=i),{'月孛':{'palace':'申'}}) for i in (0,10)]
    seg.update(y.segment_samples(samples,{},a,b,{}))
    row=at_point(analyze(c,[dict(年份=2040,segments=[seg])]),'申')
    assert row['流孛旁證'] and len(row['流曜'][0]['同支時點'])==2
    samples[0][1]['土星']={'palace':'申'}
    seg.update(y.segment_samples(samples,{},a,b,{}))
    row=at_point(analyze(c,[dict(年份=2040,segments=[seg])]),'申')
    assert not row['流孛旁證'] and '原流同支' in row['引動']
    assert not row['原流同星'] and row['同向複核']['查證方向']==yc.OPEN


def test_unmatched_apogee_cannot_break_tie_slow_star_requires_resident():
    c=original()
    years=[dict(年份=n,segments=[marriage_sample(star=s,year=n)]) for n,s in
           [(2040,'月孛'),(2041,'土星'),(2042,'木星')]]
    years[-1]['segments']=[window(2042,major='申',small='申',tai='申',point=None)]
    def order():
        return [r['年份'] for r in analyze(c,years)['宮位層']['夫妻']['各年界查證順序']['civil']]
    assert order()==[[2041],[2040,2042]]
    move(c,'月孛','申')
    assert order()==[[2040,2041],[2042]]
    # 保留七宮主，移走七宮內所有星。空宮慢星也不升格。
    for star in c['落星']['巳宮'][:]:
        move(c,star,'酉' if star!='計都' else '卯')
    move(c,'羅睺','酉')
    row=at_point(analyze(c,[dict(年份=2040,segments=[marriage_sample('巳','木星')])]),'巳')
    assert not row['原守'] and '原流同支' not in row['引動']


@pytest.mark.parametrize('name,branch',[('官祿','寅'),('財帛','戌'),('田宅','申')])
def test_no_cross_topic_change(name,branch):
    c=original()
    move(c,'太陰',branch)
    r=analyze(c,[dict(年份=2040,segments=[marriage_sample(branch)])])['宮位層'][name]
    row=r['同段證據'][0]['逐點'][0]
    assert '原流同支' in row['引動'] and not row['流孛旁證']


@pytest.mark.parametrize('first,other',[('lichun','civil'),('civil','lichun')])
def test_single_boundary_leader_is_compared_to_shared_leader(first,other):
    c=original()
    # 甲年只在一界太歲填寅兼木星回寅。乙年兩界同居首，僅土星同支。
    years=[dict(年份=2040,segments=[window(2040,tai='寅',mode=first),
                                     window(2040,tai='丑',point=None,mode=other)]),
           dict(年份=2041,segments=[window(2041,star='土星',mode='civil+lichun')])]
    data=analyze(c,years)
    review=data['宮位層']['官祿']['年界首層複核']
    assert [r['年份'] for r in review]==[2040,2041]
    a,b=[r['各界'] for r in review]
    assert a[first]['層序']==1 and a[other]['層序']==2
    assert a[first]['逐點'][0]['同星兼四動'] and a[first]['逐點'][0]['四動']=='填'
    assert all(v['層序']==1 and not v['逐點'][0]['同星兼四動'] for v in b.values())
    assert '木星同星兼填' in ''.join(structure_brief.year_order(data))
    c['boundary_warning']=['宮界不明']
    assert not analyze(c,years)['宮位層']['官祿']['年界首層複核']


def test_separate_segments_or_branches_never_combine():
    c=original()
    move(c,'木星','卯')
    # 申沖寅，未及卯。另一段才填卯。
    segs=[window(2040,point='卯',tai='申'),window(2040,point=None,tai='卯',month=4)]
    r=analyze(c,[dict(年份=2040,segments=segs)])['宮位層']['官祿']
    points=r['年界首層複核'][0]['各界']['civil']['逐點']
    assert any(p['原流同星'] for p in points) and any(p['四動'] for p in points)
    assert not any(p['同星兼四動'] for p in points)
