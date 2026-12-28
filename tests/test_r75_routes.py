import json
from pathlib import Path
import subprocess
import sys

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]/'qi-zheng-si-yu/scripts'
sys.path.insert(0,str(SCRIPTS))
import chart_lookup as c
import chart_import as ci
import evidence_routes as routes

CORE, CHANGE, OPEN, SINGLE = routes.COLUMNS


def annual(*roles, config=None):
    chart = dict(盤別='個人本命',命宮='子宮',年干='甲',config=config or {},
                 落星={'子宮':['太陰','火星'],'午宮':['金星']},
                 timeline=dict(birth_year=1980,life_deg_in_palace=5,elapsed_years=25,
                               tai_sui_branch='子',natal_stars=list(roles)))
    return c.plan(chart)['timeline']['算表'][0]['現行']['太歲']['證據簡報']


@pytest.mark.parametrize('good',['天祿','恩星','當令吉星'])
def test_fill_over_unqualified_opposition(good):
    row=annual(dict(星='太陰',支='子',核定角色=[good]))
    assert good in str(row[CORE]) and '沖金星' in str(row[SINGLE])
    assert not row[OPEN]


def test_explicit_school_only():
    assert not annual()[CORE]
    assert '填火星' in str(annual(config={'huayao_mode':'xingzong_A'})[CORE])


@pytest.mark.parametrize('risk',['難星','忌星','無救傷命度主'])
def test_real_risk_kept(risk):
    row=annual(dict(星='金星',支='午',核定角色=['遷移星',risk]))
    assert risk in str(row[OPEN]) and 'TRANSFORM' in str(row[CHANGE])


def test_migration_lord_neutral():
    # 子命逆數第九宮辰，辰宮主金。
    row=annual()
    assert '中性偏動' in str(row[CHANGE]) and not row[OPEN]


def test_no_force_on_outer_only():
    row=routes.polarity([dict(星='火星',支='子',動='填',層='流',會型='外會(勿論)',核定角色=['天祿'])])
    assert not row[CORE]


def test_rescue():
    chart=ci.normalize(dict(命宮='午宮',stars=[
        dict(name='木星',palace='申',motion='迟',huayao=['天嗣','产星','禄神']),
        dict(name='火星',palace='午')],timeline={'natal_stars':[dict(星='火星',支='午',核定角色=['恩星'])]}))
    assert not c.plan(chart)['空宮救應']
    chart['落星']['寅宮']=[]
    row,=c.plan(chart)['空宮救應']
    assert row['宮職']=='男女' and row['對宮']==['木星']
    assert row['三合二'] is None
    assert '恩星' in str(row[CORE]) and '天嗣' in str(row[CORE])
    assert '產星' in str(row[OPEN]) and '祿神' in str(row[OPEN])
    assert len(row[CHANGE])==2
    chart['遲留逆伏']='木星未標逆行'
    assert not c.plan(chart)['空宮救應']


def test_cycle_rejected(monkeypatch):
    monkeypatch.setitem(routes.DEPENDENCIES,'原標',('裁決',))
    with pytest.raises(ValueError,match='循環'):
        annual()


def test_delivery(tmp_path):
    chart=dict(盤別='個人本命',落星={'子宮':['木星']},身度='參0.1234567890123456度')
    cid='bda2352d211de332'
    data={k:[cid] for k,_ in c.CHECKS}
    fields=c.plan(chart)['must_cover_fields']
    ledger='\n'.join('- '+k+'：'+(v if isinstance(v,str) else json.dumps(v)) for k,v in fields.items())
    draft="""## 原局根基
四時、宮主及度主各別查考。
本盤：木星在子宮。
## 格局成敗與救應
正證、反證與救應分列。
《星學綱目正傳》第240頁「十二宮之論，皆以宮主度主而論」 bda2352d211de332
## 單宮詩訣與神煞
僅供輔助。
實際引用共 1 張
bda2352d211de332
### 機讀附表
"""+ledger
    (tmp_path/'chart').write_text(json.dumps(chart))
    def check(text):
        (tmp_path/'draft').write_text(text)
        run=subprocess.run([sys.executable,SCRIPTS/'chart_lookup.py','--audit','--delivery',
            '--chart',tmp_path/'chart','--draft',tmp_path/'draft'],input=json.dumps(data),
            capture_output=True,text=True)
        return json.loads(run.stdout)['差異']
    assert check(draft)  # 75.5 不再接受缺題頭
    draft+='\n### Q1\n'+fmt.answer('偏動','低','未核救應')
    assert not check(draft)
    assert check(draft+'\n### Q1\n主斷：或進或退\n信心：低\n反證／保留條件：未知')
    assert check(draft+'\n「偽造一段引文」 '+cid)
    assert check(draft.replace(json.dumps(['木星']),'["火星"]'))
    assert check(draft+'\n本盤：木星在午宮。')


def test_source_ids():
    ids=set(sum(routes.SOURCES.values(),[])) | {x[0] for x in routes.WHITELIST.values()}
    with (SCRIPTS.parent/'index/cards.jsonl').open() as f:
        for line in f:
            card=json.loads(line)
            if card['id'] in ids and any(s['狀態']=='可搜尋' and not s.get('引用限制') for s in card['引文']):
                ids.remove(card['id'])
    assert not ids


import timeline_calc as t
import evidence_formatter as fmt


@pytest.mark.parametrize('model',t.SPANS)
def test_direction(model):
    def at(age):
        chart=dict(命宮='子宮',落星={'子宮':['金星']},
                   config=dict(degree_model=model,tongxian_base=10),
                   timeline=dict(birth_year=1980,life_deg_in_palace=15,elapsed_years=age))
        return t.chart_timeline(chart)['算表'][0]['現行']
    assert [at(x)['限度'] for x in (0,1,14,15)]==[0,1,14,0]
    assert at(14)['剩餘度']==1 and at(15)['剩餘度']==t.SPANS[model]
    assert at(15)['限宮']=='丑' and at(17)['限度']>at(16)['限度']>0


def test_engine_contract():
    raw=dict(preset='郑案恒星',life=dict(palace='子',mansion='女',mansionDegree=0),
             self=dict(palace='辰'),dayBirth=False,lifeLord='土星',
             settings=dict(coordSystem='equatorial',dayNightMethod='engine_default'),
             stars=[dict(name='金星',palace='子',huayao=['天禄','科甲','未辨'])],
             timeline=dict(birth_year=1980,life_deg_in_palace=12,elapsed_years=25,tai_sui_branch='子'))
    ch=ci.normalize(raw)
    assert ch['命度']=='女0度' and ch['晝夜']=='夜'
    cfg=ch['config']
    assert (cfg['xiu_system'],cfg['coord_system'],cfg['day_night_method'])==('鄭案恆星','equatorial','engine_default')
    assert cfg['huayao_mode']=='unspecified'
    plan=c.plan(ch)
    assert plan['化曜分流'][2]['用途']=='僅對照'
    assert not plan['timeline']['算表'][0]['現行']['太歲']['證據簡報'][CORE]
    assert ci.normalize(raw,config={'coord_system':'ecliptic'})['config']['coord_system']=='ecliptic'
    with pytest.raises(ValueError,match='衝突'):
        ci.normalize(dict(raw,coord_system='ecliptic'))


def test_marks_distinct():
    row=routes.polarity([dict(星='水星',支='子',動='填',層='原',會型='內會',核定角色=['天嗣','天狗','產星','天刑'])])
    assert not row[CORE] and '產星' in str(row[OPEN])
    assert all(len(cid)==16 for cid,_ in routes.WHITELIST.values())


def test_specificity():
    f={'星宮查詢':[('木星','寅宮')],'宿度原標':{}}
    quote='十二宮之論皆以宮主度主而論'
    assert fmt.specificity([quote,quote,'子息宮以五宮主星是也','木星若在寅宮'],f)['專盤實質條文比例']==pytest.approx(1/3)


@pytest.mark.parametrize('phrase',['利或不利','偏順但也可能受阻','可進可退','吉凶參半','先升。反之則降'])
def test_hedge(phrase):
    assert fmt.check('### Q1 分析\n主斷：'+phrase+'\n信心：中\n反證／保留條件：未知時刻')
    assert not fmt.check('### Q1 分析\n'+fmt.answer('傾向移動','低','原盤未定'))


def test_transit():
    row=dict(星='金星',支='子',年份=2005,宮內度=1)
    ch=ci.normalize(dict(命宮='子宮',落星={'子宮':['太陽']},transit_planets=[row],
                         timeline=dict(target_year=2005,birth_year=1980,life_deg_in_palace=12,tai_sui_branch='子')))
    p=c.plan(ch)
    assert len(p['星宮查詢'])==1
    trigger=p['timeline']['算表'][0]['現行']['太歲']
    assert trigger['引動'][-1]['層']=='流'
    for bad in ([dict(row,年份=2006)],[dict(row,宮內度=30)],[row,row],
                [dict(星='羅睺',支='子'),dict(星='計都',支='卯')]):
        with pytest.raises(ValueError):
            t.transit_snapshot(dict(transit_planets=bad,target_year=2005))


def test_zheng_routes_and_synthetic_controls():
    config=dict(xiu_system='shoushi',coord_system='equatorial',degree_model='ancient_30_4375',
                tongxian_method='degree_split',limit_system='dongwei_100_5')
    cases=t.table('zheng-charts')['charts']
    assert len(cases)==40
    for case in cases:
        chart=ci.normalize(case,'zheng',config=config,use_inferred_year=True)
        at=chart['timeline']
        at.update(elapsed_years=25,tai_sui_branch=t.shift(chart['年支'],25))
        facts=c.plan(chart)
        assert not facts['空宮救應']
        for table in facts['timeline']['算表']:
            current=table['現行']
            assert current['限度']+current['剩餘度']==pytest.approx(30.4375)
            assert all(k in current['太歲']['證據簡報'] for k in routes.COLUMNS)
        # 只對副本注入反例，絕不當作原案判讀。
        missing=next(b for b,master in zip(t.BR,routes.LORDS)
                     if b+'宮' not in chart['落星'] and master not in ('太陽','太陰')
                     and master in dict(facts['星宮查詢']))
        lord=routes.LORDS[t.idx(missing)]
        test=dict(chart,落星={**chart['落星'],missing+'宮':[]},遲留逆伏=lord+'逆行')
        star,place=next((s,b) for s,b in facts['星宮查詢'] if s==lord)
        test['timeline']=dict(at,tai_sui_branch=place[0],
            natal_stars=[dict(星=star,支=place[0],化曜原標=['天祿'],核定角色=['恩星'])],
            transit_planets=[dict(星='火星',支=place[0])])
        trial=c.plan(test)
        row=next(r for r in trial['空宮救應'] if r['宮']==missing+'宮')
        assert ('SUPPRESS' in str(row[CHANGE]))==bool(row[CORE])
        trigger=trial['timeline']['算表'][0]['現行']['太歲']
        assert '天祿' not in str(trigger['證據簡報'][CORE]) and '恩星' in str(trigger['證據簡報'][CORE])
        assert trigger['引動'][-1]['層']=='流'
        assert not fmt.check('### Q1\n'+fmt.answer('偏動','低','待核救應'))
        assert fmt.specificity(['十二宮之論皆以宮主度主而論'],trial)['條件句候選']==0
        for key,value in trial['must_cover_fields'].items():
            if isinstance(value,list):
                assert c.twelve_step_coverage_gate.machine_row(key+'：'+json.dumps(value),trial['must_cover_fields'])


def test_conflicting_lu_is_not_promoted():
    row=annual(dict(星='太陰',支='子',化曜原標=['天祿']),config=dict(huayao_mode='xingzong_A'))
    assert '填火星' in str(row[CORE]) and '填太陰' not in str(row[CORE])


def test_academic_label_requires_context():
    for year,star,flags,active in [('甲','木星',['高強'],True),('甲','木星',[],False),
                                   ('乙','金星',['高強'],False),('丁','木星',['高強'],False)]:
        ch=dict(盤別='個人本命',命宮='子宮',年干=year,落星={'子宮':[star]},
                timeline=dict(birth_year=1980,life_deg_in_palace=5,elapsed_years=25,tai_sui_branch='子',
                              natal_stars=[dict(星=star,支='子',核定角色=flags,化曜原標=['科甲'])]))
        row=c.plan(ch)['timeline']['算表'][0]['現行']['太歲']['證據簡報']
        assert ('科甲' in str(row[CORE]))==active
