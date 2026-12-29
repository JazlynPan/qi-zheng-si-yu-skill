"""十二命宮的合成可達性與單一變因對照。並非自然星曆。"""
import pytest
from test_r83_career import chart, inspect, move, cs, segment, y


def construct(life,month,node,where,day='晝'):
    office=cs.t.shift(life,3)
    lord=cs.palace_lord(office)
    aid=cs.roles()[lord]['恩'][0]
    root=cs.palace_lord(life)
    pos={s:cs.t.shift(life,1) for s in cs.STARS}
    pos.update({root:cs.t.shift(life,where),lord:office,aid:office,
                '羅睺':cs.t.shift(life,node),'計都':cs.t.shift(life,node+6)})
    places={}
    for s,b in pos.items():
        places.setdefault(b+'宮',[]).append(s)
    lodge=next(k for k,v in cs.lodge_lords().items() if v==cs.lookup.STARS[lord])
    return dict(盤別='個人本命',命宮=life+'宮',身宮=life+'宮',命度主=root,晝夜=day,
                config=dict(solar_month_branch=month),遲留逆伏='金星順行 木星順行 火星順行 土星順行 水星順行',
                星曜宿度={lord:{'宿':lodge}},落星=places)


# 命宮、節月、羅睺相對位、命宮主相對位。只改晝夜再逐一移走七政正恩。
WITNESSES = [
    ('子','巳',0,0),('丑','申',0,0),('寅','寅',0,0),('卯','寅',0,0),
    ('辰','寅',0,0),('巳','寅',0,0),('午','申',0,3),('未','寅',0,3),
    ('申','寅',0,0),('酉','申',1,0),('戌','巳',0,0),('亥','寅',0,0)]


@pytest.mark.parametrize('args',WITNESSES)
@pytest.mark.parametrize('day','晝夜')
def test_reachable_and_removable(args,day):
    c=construct(*args,day)
    out=inspect(c)
    assert out['結構判讀']['方向']=='扶助線索較明確'
    aid,=out['結構判讀']['已核正恩']
    assert len({star for stars in c['落星'].values() for star in stars})==11
    assert out['官祿']['官祿主']['勢'] in ('有光','失光')
    move(c,aid,cs.t.shift(args[0],1))
    after=inspect(c)['結構判讀']
    assert not after['已核正恩']
    assert after['方向']!='扶助線索較明確'


def test_extra_unconfirmed_support_is_not_counterevidence(chart):
    move(chart,'月孛','午')
    r=inspect(chart)['結構判讀']
    assert r['方向']=='扶助線索較明確' and r['已核正恩']==['水星']
    assert '四餘另核' in str(r['參看附註'])
    move(chart,'金星','午')
    assert inspect(chart)['結構判讀']['方向']=='見制，仍須核制化'


def test_provisional_is_not_consensus(chart):
    chart.pop('身宮')
    assert not inspect(chart)['結構判讀']['初判限制']
    chart['遲留逆伏']='木星逆 水星留'
    status=inspect(chart)['結構判讀']
    assert status['初判限制'] and status['方向']=='體用見恩（另有限制）'
    assert '君前' in str(status['另核'])
    chart['config']={'solar_month_candidates':['丑','寅']}
    assert '方向' not in inspect(chart)['節月並查']['候選一致項']


def test_priority(chart):
    chart['命度']='亢金三度'
    for season,primary in [('申',['命度主']),('寅',['命宮主']),('丑',['命宮主','命度主'])]:
        chart['config']['solar_month_branch']=season
        assert inspect(chart)['本命']['主查']==primary


def test_adverse_delay_is_not_automatic_cancellation(chart):
    move(chart,'金星','寅')
    chart['遲留逆伏']+=' 金星遲'
    out=inspect(chart)['結構判讀']
    assert out['受制'] and out['行度分查'][0]['依據']=='仇難遲行'
    chart['遲留逆伏']=chart['遲留逆伏'].replace('金星遲','金星留')
    assert inspect(chart)['結構判讀']['行度分查'][0]['依據']=='考伏逆'


def test_self_role(chart):
    seg=segment()
    start=y.instant(seg['start_utc'])
    seg.update(y.segment_samples([(start,{'木星':{'palace':'寅'}})],{},start,y.instant(seg['end_utc']),{}))
    point,=inspect(chart,seg)['分段引動'][0]['交會']
    assert point['流曜到此'][0]['相對角色']=='本主'
