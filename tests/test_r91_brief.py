"""確認閱讀稿沿用結構判讀，沒有另算強弱、擴張語意或洩漏輸入。"""
import json
import re
import subprocess
import sys
from copy import deepcopy
from pathlib import Path
import pytest
from test_r83_career import SCRIPTS, cli, lookup, move
from test_r835 import construct, WITNESSES, cs
import structure_brief as brief

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from r88_controls import ci, sample, topics, CONFIG


def build(chart,kind='all'):
    return topics.build(chart,lookup.plan(chart),[],kind)


def run(chart,*flags):
    return subprocess.run([sys.executable,str(SCRIPTS/'chart_lookup.py'),*flags,'--brief'],
                          input=json.dumps(chart),text=True,capture_output=True)


def check_sources(markdown,report):
    sources=set()
    for key in brief.TOPICS:
        if key in report:
            for src in report[key]['出處'].values():
                sources.add((src['source_card_id'],str(src['line'])))
    for hit in report.get('事業結構',{}).get('條文對照',{}).get('官祿直引',[]):
        sources.add((hit['來源']['source_card_id'],str(hit['來源']['line'])))
    rows=re.findall(r'卡號 `([0-9a-f]{16})` 第 (\d+) 行',markdown)
    assert set(rows)<=sources and len(rows)==len(set(rows))
    ids={card for card,line in rows}
    assert f'列出 {len(ids)} 張不同卡片' in markdown
    cited={int(k) for label in re.findall('〔([0-9、]+)〕',markdown) for k in label.split('、')}
    assert cited==set(range(1,len(rows)+1))
    return ids


@pytest.mark.parametrize('kind,heading', [('career','事業'),('marriage','夫妻宮'),('wealth','財帛與田宅')])
def test_single_domain_limits_and_mode(kind,heading):
    chart=sample()
    data=build(chart,kind)
    original=deepcopy(data)
    output=run(chart,'--plan','--structure',kind)
    assert output.returncode==0,output.stderr
    assert output.stdout==brief.render(data) and data==original
    assert re.findall(r'^## (.+)$',output.stdout,re.M)==[heading,'出處索引']
    assert 1<=len(check_sources(output.stdout,original))<=5
    if kind=='career':
        for record in data['事業結構']['條文對照']['官祿直引']:
            assert record['來源']['source_card_id'] in output.stdout


def test_alias_and_conflicting_source_roles():
    chart=sample()
    chart['config'].pop('natal_gender')
    chart['config']['solar_month_branch']='辰'
    chart['轉接備註']=['DO-NOT-PRINT']
    md=brief.render(build(chart))
    assert '未明選古籍分支' in md and '夫家財帛' not in md
    assert '季月須另核' in md and '春木逢金' not in md
    assert 'DO-NOT-PRINT' not in md
    chart['遲留逆伏']+=' 木星逆行'
    md=brief.render(build(chart))
    assert '衝突' in md and '木星，寅宮（行度待核）' in md
    assert '夫妻、田宅共用水星' in md
    move(chart,'水星',None)
    chart['timeline']['natal_ect'].clear()
    md=brief.render(build(chart))
    assert '缺星，空宮待核' in md and '共用水星' not in md
    # 財主已知未到田宅，合取可判不成立。改為財主已到田宅才須等田主。
    assert '未形成互換落宮' in md
    move(chart,'火星','申')
    assert '是否互到仍待核' in brief.render(build(chart))


def test_missing_palace_does_not_recover_or_predict():
    md=brief.render(build(dict(盤別='個人本命',落星={'午宮':['太陰']})))
    assert '命宮未定' in md and '空宮 |' not in md and '落在午宮' not in md
    assert '整體較偏向支持' not in md


@pytest.mark.parametrize('day','晝夜')
def test_light_does_not_substitute_for_strength(day):
    for args in WITNESSES:
        chart=construct(*args,day)
        data=build(chart,'career')
        helper,=data['事業結構']['結構判讀']['已核正恩']
        md=brief.render(data)
        assert '整體較偏向支持' in md
        assert data['事業結構']['官祿']['官祿主']['勢'] in md
        move(chart,helper,cs.t.shift(args[0],1))
        assert '整體較偏向支持' not in brief.render(build(chart,'career'))


def test_zheng_printed_only():
    rows=topics.ps.t.table('zheng-charts')['charts']
    assert len(rows)==40
    for row in rows:
        chart=ci.normalize(dict(printed=row['printed']),'zheng',config=CONFIG)
        report=build(chart)
        md=brief.render(report)
        assert all(k in md for k in ('身宮待核','晝夜待核','節月支未核','未明選古籍分支'))
        assert '整體較偏向支持' not in md and 'None' not in md
        check_sources(md,report)


def test_clocks_and_missing_samples():
    pytest.importorskip('astronomy')
    opts=['--structure','all','--boundary-detail','--contact-windows']
    chart=sample()
    raw=cli(chart,'--plan',*opts,'--local-ephemeris')
    md=brief.render(raw)
    assert run(chart,'--scan-years','2028:2028',*opts,'--local-ephemeris').stdout==md
    assert '原列 5 筆' in md and '共 3 個' in md
    assert md.count('流年木星與本命水星 | 夫妻、田宅')==3
    assert '小限缺命宮' not in md and md.count('小限缺年支、起點')==1
    assert '合成測試前段' not in md and 'natal_ect' not in md
    assert '未採樣紫氣' in md
    check_sources(md,raw)
    chart['boundary_warning']=['尚未定界']
    pending=run(chart,'--plan',*opts,'--local-ephemeris')
    assert '沒有可列的精確同經時窗' in pending.stdout and '2028-01-03' not in pending.stdout
    assert '沒有可列的精確同經時窗' in run(sample(),'--plan',*opts).stdout


@pytest.mark.parametrize('opts',[['--plan'],['--plan','--structure','all','--rule-check']])
def test_cannot_mask_audit_output(opts):
    result=run(sample(),*opts)
    assert result.returncode==2 and not result.stdout and '--brief' in result.stderr
