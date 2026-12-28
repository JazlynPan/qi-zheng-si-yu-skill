import hashlib
from pathlib import Path
import sys
import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import r81_pairs as pair


def synthetic(i):
    stars='太陽 太陰 水星 金星 火星 木星 土星 羅睺 計都 月孛 紫氣'.split()
    br=pair.timeline.BR
    slots={b+'宮':[] for b in br}
    for name,pos in zip(stars,[0,1,3,10,5,8,9,4,10,1,2]):
        slots[br[(pos+i)%12]+'宮'].append(name)
    return dict(命宮=br[i]+'宮',年支=br[(1984+i-4)%12],落星=slots,
        timeline=dict(birth_year=1984+i,life_deg_in_palace=5+i,birth_month=i+1),
        config=dict(coord_system='ECT',degree_model='uniform_30',xiu_system='回歸今宿',
            node_convention='rahu_descending',local_ephemeris=dict(zero_branch='戌',
            branch_step=-1,utc_time='12:00:00',step_days=15,node_mode='mean',apogee_mode='mean')))


@pytest.mark.parametrize('i',range(5))
def test_pair(i):
    pytest.importorskip('astronomy')
    a,b=pair.paired(synthetic(i),2000+5*i)
    assert len(a)==len(b)==5
    assert all(not row['已接入流曜'] for row in a)
    assert all(any(e['星']=='木星' for e in row['已接入流曜']) for row in b)


def test_scoring():
    out=pair.score({'a':2000,'b':2000},{'a':2000,'b':2003},{'a':2001,'b':2001},{'a':2001,'b':2003})
    assert out['a']['精確命中']==[0,1] and out['a']['一年內']==[1,1]
    assert out['b']['誤差縮減']==-2


@pytest.mark.parametrize('answer',[{},dict(a=2005),dict(a=[2000,2001])])
def test_bad(answer):
    with pytest.raises(ValueError):
        pair.score(dict(a=2000),answer,dict(a=2000),dict(a=2000))


def test_lock(tmp_path):
    file=tmp_path/'synthetic.json'
    file.write_bytes(b'{"a":2001}')
    digest=hashlib.sha256(file.read_bytes()).hexdigest()
    assert pair.load(file,digest)=={'a':2001}
    file.write_bytes(b'{"a":2002}')
    with pytest.raises(ValueError):
        pair.load(file,digest)
