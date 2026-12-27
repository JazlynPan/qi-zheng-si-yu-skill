"""公開合成資料與公開搜尋回歸，無需讀取驗收答案。"""
import sys
import unittest
from unittest.mock import patch
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'qi-zheng-si-yu/scripts'))
import chart_lookup as c
import search as s


def chart(degree=0, **extras):
    return c.plan(dict(盤別='個人本命',落星={'子宮':['計都','太陰'],'午宮':['羅睺'],'辰宮':['火星','月孛']},
                       身宮='子宮',命宮='辰宮',星曜宿度={'計都':{'宿':'女','度':degree},
                       '太陰':{'宿':'女','度':6.2},'月孛':{'宿':'亢'},'火星':{'宿':'虚'}},**extras))


class Checks(unittest.TestCase):
    def test_source(self):
        cid='1'*16
        def errors(prefix):
            segments=[dict(狀態='可搜尋',書名=b,定位=p,文字=t) for b,p,t in
                      [('甲書','8—10頁','星臨本宮'),('乙書','11頁','星照對宮')]]
            return c.check_draft('本盤：命宮在辰宮。\n'+prefix+'「星臨本宮」'+cid,
                                 chart(),{cid:dict(引文=segments)})['差異']
        self.assertFalse(errors('《甲書》第8–10頁'))
        self.assertFalse(errors('《甲書》第9頁'))
        for prefix in ['《乙書》第11頁','《甲書》第999頁','《甲書》第7—9頁','《乙書》']:
            self.assertTrue(errors(prefix))

    def test_unrelated_note(self):
        entry={}
        s.attach_context(entry,dict(文字='前條。\n新條。\n注：後條說明',狀態='可搜尋'),'前條。')
        self.assertNotIn('同段鄰行',entry)

    def test_real_cases(self):
        import json
        import subprocess
        def query(*args):
            raw=subprocess.check_output([sys.executable,s.__file__,*args,'--limit','1','--evidence'],text=True)
            return json.loads(raw)
        cid='efa66b37c1f1a406'
        sel=query('金孛同行','--id',cid)['引文'][0]
        self.assertIn('計乃好勝',sel['段首主詞'])
        self.assertIn('或見金同',''.join(sel['同段鄰行']))
        self.assertNotIn('同段鄰行',query('計乃好勝','--id',cid)['引文'][0])
        self.assertTrue(query('--conditions','月計','同宮')['search_trace'])

    def test_invalid_degree(self):
        for x in [-1,36,247.82,True,float('nan'),float('inf'),-float('inf')]:
            with self.assertRaises(ValueError):
                chart(x)

    def test_degree(self):
        self.assertEqual(chart()['同宿同度待核'][0][-2],6.2)
        self.assertEqual(chart(35.999)['同宿同度待核'][0][-2],29.799)
        self.assertEqual(chart(None)['同宿同度待核'][0][-1],'缺度')

    def test_simple(self):
        self.assertEqual(chart(晝夜='昼')['晝夜處理'],'晝')
        self.assertEqual(chart()['宿度原標']['火星']['宿'],'虛')

    def test_cross(self):
        self.assertIn(['計都','羅睺','對宮',None],chart()['穿度待核'])

    def test_host(self):
        for args in [dict(身度='女 6度14分',身度主='土'),dict(身度主='女宿土')]:
            self.assertIn(['土星','計都',['身宮見餘星','身度同宿']],chart(**args)['餘奴待核'])

    def test_host_conflict(self):
        with self.assertRaises(ValueError):
            chart(身度='女 6度',身度主='亢金')

    def test_facts(self):
        result=c.check_draft('本盤：命宮在辰宮，身宮在子宮，火星、月孛同在辰宮，孛躔亢金宿，火在辰宮',chart(),{})
        self.assertEqual(result['差異'],[])
        self.assertEqual(result['核對星宮宿數'],6)

    def test_false_facts(self):
        for wrong in ['火星、月孛同在子宮','孛躔箕宿','火在子宮','命宮在午宮','身宮在辰宮','計都躔亢金宿']:
            self.assertTrue(c.check_draft('本盤：火在辰宮，'+wrong,chart(),{})['差異'],wrong)

    def test_quotes(self):
        cid='a'*16
        def errors(quote):
            entry=dict(狀態='可搜尋',定位='1頁',文字='《篇題不可引用》\n正文原句。\n濤注：整理者說明\n\n【編者按】個人推論')
            return c.check_draft('本盤：火在辰宮。\n「正文原句」'+cid+'\n「'+quote+'」'+cid,chart(),{cid:dict(引文=[entry])})['差異']
        self.assertFalse(errors('正文，原句'))
        for wrong in ['原','篇題不可引用','整理者說明','個人推論','根本沒有此句']:
            self.assertTrue(errors(wrong),wrong)

    def test_context(self):
        entry={}
        s.attach_context(entry,dict(文字='前篇\n【新篇】\n主詞\n某行\n選句\n原注：或有例外\n編者按：不收',狀態='可搜尋'),'選句')
        self.assertEqual(entry['段首主詞'],'主詞')
        self.assertIn('原注：或有例外',entry['同段鄰行'])
        self.assertNotIn('編者按：不收',entry['同段鄰行'])

    def test_ranking(self):
        def row(n,title,gap,field='使用規則'):
            body='子宮\n'+'某行\n'*gap+'午宮'
            return dict(id=n,標題=title,狀態='',檔案路徑=''),s.norm(title),dict(
                起行=1,欄位=field,書名='甲',定位='1頁',文字=body,狀態='可搜尋'),s.norm(body),None
        data=[row(0,'其他',1),row(1,'子宮',1,'概念'),row(2,'子宮',5),row(3,'子宮',2)]
        with patch.object(s,'condition_search',return_value=[]),patch.object(s,'load',return_value=data):
            rows,_=s.multi_search(['子宮','午宮'],3,None,False)
            self.assertEqual([r['id'] for r in rows],[3,2,1])


if __name__=='__main__':
    unittest.main()
