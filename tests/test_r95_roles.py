"""R95 僅用人造流盤，隔離跨層、缺星與並列干擾。"""
from copy import deepcopy
import pytest
from tools import r95_roles as r


def hit(role='用', hazard=True, help_=False, use=False, **kwargs):
    return dict(dict(局部方向='待核', 原守分句='待核', 流年分句='待核',
                     角色={'題宮主':role,'命主':None}, 見={'難':hazard,'恩':help_,'用':use},
                     交會={'流曜':'木星'}, 保留=['非直接恩難或度主未核'], 精修項=['同經']), **kwargs)


@pytest.mark.parametrize('role,hazard,help_,use,expected', [
    ('用',True,False,True,'吉'), ('用',True,None,True,'待核'),
    ('用',True,True,True,'待核'), ('用',False,False,True,'待核'),
    ('用',None,False,True,'待核'), ('仇',True,False,False,'兇'),
    ('仇',False,True,None,'兇'), ('仇',True,False,True,'待核'),
    ('仇',True,False,None,'待核'), ('仇',True,True,False,'待核'),
    ('仇',False,False,False,'待核'), ('仇',None,True,False,'待核'),
    ('次恩',True,False,False,'待核'), (None,True,False,False,'待核')])
def test_local_only(role, hazard, help_, use, expected):
    item = hit(role,hazard,help_,use)
    assert r.decision(item)[0] == expected
    assert r.allow(item, r.ROLE) == (expected != '待核')


@pytest.mark.parametrize('block', [
    {'保留':['非直接恩難或度主未核','原星無力，不據此升格']},
    {'原守分句':'兇'}, {'角色':{'題宮主':'用','命主':'難'}}, {'見':{}},
    {'原守分句':'相持'}, {'局部方向':'相持'}])
def test_no_override(block):
    assert not r.allow(hit(**block), r.ROLE)


@pytest.mark.parametrize('lord,star', [('水星','月孛'),('木星','紫氣'),('土星','計都')])
def test_no_promotion_of_servants(lord, star):
    item = r.audit(hit(None,交會={'流曜':star}), lord)
    assert item['分類'] == lord + star and item['研究判'] == '待核'


def test_snapshot_uses_topic_lord_whitelist_and_both_endpoints():
    event = {'流曜':'木星','時窗UTC':['left','right'],'支':'子'}
    seg = {'sampled_stars':['木星','土星','火星','計都'], 'observations':[]}
    sky = {'木星':'子','土星':'午','金星':'午','計都':'丑','火星':'子'}
    seen = r.scene(event,seg,'水星',lambda t:sky)
    assert seen['難'] is True and seen['恩'] is None and seen['仇'] is None
    seg['sampled_stars'].append('金星')
    assert r.scene(event,seg,'水星',lambda t:sky)['恩'] is True
    assert r.scene(event,seg,'水星',lambda t:dict(sky,金星='丑') if t=='right' else sky)['恩'] is None
    assert r.scene(event,seg,'水星',lambda t:dict(sky,木星='丑') if t=='right' else sky) == {}


def test_filter_only_contact_and_never_revive_second_tier():
    base = [[0,1],[2,3],[4]]
    rows = {n:{'逐點':[dict(引動=['小限'],大限頂度=False,同經=[])]} for n in range(5)}
    rows[0]['逐點'][0]['同經'] = [hit(局部方向='相持')]
    rows[2]['逐點'][0]['同經'] = [hit(局部方向='吉')]
    before = deepcopy(rows)
    assert r.refine(base,rows,r.ROLE) == base and rows == before
    rows[0]['逐點'][0]['大限頂度'] = True
    assert r.refine(base,rows,r.ROLE) == [[0],[1],[2,3],[4]]
    rows[0]['逐點'][0].update(大限頂度=False,同經=[hit()])
    assert r.refine(base,rows,r.STRICT) == base
    assert r.refine(base,rows,r.ROLE) == [[0],[1],[2,3],[4]]
