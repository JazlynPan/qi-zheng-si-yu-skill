"""合成盤前置查證，無需封存資料。"""
from pathlib import Path
import sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'qi-zheng-si-yu/scripts'))
import chart_lookup as c

def prep(**kw):
    chart={'盤別':'個人本命','落星':{'子宮':['日']},**kw}
    return c.preflight(chart,c.plan(chart))

class Test(unittest.TestCase):
    def test_month(self):
        for b,s in zip('寅卯辰巳午未申酉戌亥子丑','春春春夏夏夏秋秋秋冬冬冬'):
            self.assertTrue(prep(月份=b+'月')['任務']['四時']['正查'].startswith(s))
        self.assertIn('夏令',prep(月份='辛巳月')['任務']['四時']['正查'])
        self.assertTrue(prep(月份='五月')['任務']['四時']['僅供查證'])

    def test_missing(self):
        self.assertEqual(prep()['任務'],{})
        self.assertTrue(prep(時辰='卯時')['任務']['晝夜']['僅供查證'])
        self.assertNotIn('年干',prep(年支='卯')['任務']['神煞起例']['原標'])

    def test_lunar(self):
        self.assertTrue(prep(落星={'酉宮':['日','月']})['任務']['格局']['僅供查證'])
        self.assertNotIn('格局',prep(落星={'酉宮':['日'],'戌宮':['月']})['任務'])

    def test_gate(self):
        p=prep(月份='亥月')
        self.assertTrue(c.check_preflight(p,{}, {},{}))
        r=dict(盤面核對碼=p['盤面核對碼'],紀錄={})
        self.assertTrue(c.check_preflight(p,r,{},{}))
        r['紀錄']['四時']=dict(查詞='冬令',反查結果='交節日未知',處置='保留',理由='缺節氣交界')
        self.assertFalse(c.check_preflight(p,r,{'四時':'未核：缺節氣'},{}))
        self.assertTrue(c.check_preflight(p,r,{'四時':'未核：缺月份'},{}))
        self.assertTrue(c.check_preflight(prep(月份='子月'),r,{},{}))

    def test_claim(self):
        p=prep(晝夜='晝')
        row=dict(查詞='晝生',反查結果='夜生不取',處置='採用',理由='盤標晝',卡號='a',依據='晝生另論')
        r=dict(盤面核對碼=p['盤面核對碼'],紀錄={'晝夜':row})
        cards={'a':dict(引文=[dict(狀態='可搜尋',定位='1頁',文字='晝生另論。')])}
        self.assertFalse(c.check_preflight(p,r,{'晝夜':['a']},cards))
        self.assertTrue(c.check_preflight(p,r,{'晝夜':['b']},cards))
        row['依據']='晝生偽引'
        self.assertTrue(c.check_preflight(p,r,{'晝夜':['a']},cards))
if __name__=='__main__':
    unittest.main()
