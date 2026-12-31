"""R93 僅使用合成見證。"""
import sys
from pathlib import Path

import pytest

from test_r91_year_comparison import construct, WITNESSES, window, analyze, yc

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools import r93_compare as diag


def packet():
    years = [dict(年份=n,segments=[window(n,tai='卯',star='木星',point='卯',major='卯',small='卯')])
             for n in range(2040,2045)]
    return dict(候選年比較=analyze(construct(*WITNESSES[0]),years))


def track(data):
    return diag.report(data)['各宮']['官祿']['年界']['civil']


def test_baseline():
    assert [diag.threshold(n) for n in (5,20,30)] == [4,8,11]
    data = packet()
    assert track(data)['首層數']==dict(A1=5,A2=5,A3=5,A4=5)
    assert track(data)['A0']['固定中年']==2042


@pytest.mark.parametrize('change,valid',[
    ({},True),({'情境':'lichun'},False),({'年':2042},False),({'太歲':'未'},False),
    ({'流曜':'火星'},False),({'日':'2041-03-26'},False),({'日':'2041-02-28'},False)])
def test_same_star(change,valid):
    data=packet()
    date=change.get('日','2041-03-01')+'T00:00:00Z'
    ref=dict(年=2041,大限='卯',小限='卯',太歲='卯',情境='civil')
    event=dict(原星='木星',流曜=change.get('流曜','木星'),支='卯',時窗UTC=[date,date],來源=[ref|change])
    data['應期事實']=dict(同經彙整=dict(時窗=[event]))
    r=track(data)
    assert r['首層數']['A2']==5
    assert r['首層數']['A3']==(1 if valid else 5)
    assert r['層序']['A4']==r['層序']['A3']


def test_not_a_fused_contact():
    data=packet()
    ref=dict(年=2040,大限='卯',小限='卯',太歲='卯',情境='civil')
    hit=dict(原星='木星',流曜='木星',支='卯',時窗UTC=['2040-03-05T00:00:00Z']*2,來源=[ref])
    top=dict(**ref,原星='木星',原星支='卯',UTC='2040-03-06T00:00:00Z',交界=False)
    data['應期事實']=dict(同經彙整=dict(時窗=[hit]),大限頂度=[top])
    assert len([r for r in track(data)['見證'] if r['精修']])==2
    top['交界']=True
    assert len([r for r in track(data)['見證'] if r['精修']])==1


def test_direction_and_parity():
    data=packet()
    name='官祿'
    q=data['候選年比較']['宮位層'][name]
    assert q['結構']['方向']==yc.POS
    assert diag.report(data,{name:yc.POS})['各宮'][name]['年界']['civil']['方向相符見證']
    assert not diag.report(data,{name:yc.NEG})['各宮'][name]['年界']['civil']['方向相符見證']
    q['各年界查證順序']['civil'][0]['年份'].reverse()
    with pytest.raises(ValueError,match='A2'):
        track(data)


def test_notes_do_not_veto_a_decision():
    data=packet()
    s=data['候選年比較']['宮位層']['官祿']['結構']
    s['保留']=['星位未核（相對宮主）紫氣〔表外〕']
    r=diag.report(data)
    assert r['各宮']['官祿']['事後附註']==s['保留']
    assert not r['各宮']['官祿']['決策前保留']
    assert r['各宮']['官祿']['宮位方向']==yc.POS
    assert not r['精修資料']['同經表']
    assert track(data)['方向相符見證'] is None
