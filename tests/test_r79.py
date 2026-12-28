"""R78 複驗反例，只用合成輸入。"""
import json
from pathlib import Path
import subprocess
import sys

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'qi-zheng-si-yu/scripts'))
import chart_import as ci
import chart_lookup as lookup
import evidence_formatter as fmt
import timeline_calc as t


def chart():
    return ci.normalize(dict(命宮='亥宮',年支='午',落星={'寅宮':[], '申宮':['木星']},
                        timeline=dict(birth_month=4,birth_year=2000,life_deg_in_palace=12)))


def test_scan_reminder_matches_plan():
    d=chart()
    rows=t.scan_years(d,2010,2014)
    for row in rows:
        d['timeline'].update(target_year=row['年份'],tai_sui_branch=row['太歲'])
        current=lookup.plan(d)['timeline']['算表'][0]['現行']
        assert row.get('轉譯提醒')==current['太歲']['證據簡報'].get('轉譯提醒')
    assert rows[0]['小限']=='卯' and '轉譯提醒' in rows[0]
    assert rows[-1]['小限']=='亥' and '轉譯提醒' not in rows[-1]


def test_before_birth():
    a,b,c=t.scan_years(chart(),1999,2001)
    assert a['限制']=='出生前，不試算' and not a['情境']
    assert b['情境'] and c['年份']==2001


def test_cli_scan():
    d=chart()
    d['timeline']['transit_planets']=[dict(星='土星',支='午',年份=y) for y in (2013,2014)]
    proc=subprocess.run([sys.executable,lookup.__file__,'--scan-years','2013','2014'],
                        input=json.dumps(d),capture_output=True,text=True,check=True)
    assert json.loads(proc.stdout)['逐年引動事實表']==t.scan_years(d,2013,2014)


@pytest.mark.parametrize('phrase',['今日入居京師，本月會試','氣沖斗牛，水上臨流','水臨溪畔','月會試'])
def test_plain(phrase):
    facts=dict(星宮查詢=[(s,'午宮') for s in lookup.FULL.values()],宿度原標={})
    assert fmt.specificity([phrase],facts)['專盤數']==0


def mars(date,place,motion='順'):
    return dict(date='2014-'+date,stars=[dict(name='火星',palace=place,motion=motion)])


def test_mars_departure():
    group=[mars('05-01','午'),mars('01-01','午'),mars('03-01','未')]
    assert not ci.annual_transits(group,2014,t.settings({}))[1]
    group.append(mars('07-01','午'))
    rows=ci.annual_transits(group,2014,t.settings({}))[1]
    assert sorted(r['採樣'] for r in rows)==['2014-05-01','2014-07-01']
    group[1]=mars('01-01','午','留')
    assert len(ci.annual_transits(group,2014,t.settings({}))[1])==3


@pytest.mark.parametrize('clock',['9:5','09:5','9:5:0','2014-06-30T9:5:00+08:00'])
def test_clock(clock):
    assert ci.boundary_warnings(dict(trueSolarTime=clock),{})[0]['距時辰界分鐘']==5


@pytest.mark.parametrize('clock',['9:60','24:5','9:5:60'])
def test_bad_clock(clock):
    with pytest.raises(ValueError):
        ci.boundary_warnings(dict(trueSolarTime=clock),{})


@pytest.mark.parametrize('rows',[None,[None],[dict(年份=2014,星='金星',支='甲')]])
def test_bad_snapshot(rows):
    d=chart()
    d['timeline']['transit_planets']=rows
    with pytest.raises(ValueError):
        t.scan_years(d,2013,2014)
