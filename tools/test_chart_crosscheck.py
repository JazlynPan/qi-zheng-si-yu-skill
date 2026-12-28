"""補查地支入宮專卡與本盤事實。只讀公開卡與合成盤。"""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'qi-zheng-si-yu/scripts'))
import chart_lookup as c


class Sources(unittest.TestCase):
    def test_matrix(self):
        pairs=[(star,branch+'宮') for star in c.FULL.values() for branch in c.SIGNS]
        got=list(c.palace_sources(pairs))
        self.assertEqual({k for k,_,_ in got},set(pairs))
        self.assertEqual(len(got),262)
        self.assertEqual(len({card['id'] for _,card,_ in got}),262)
        for (star,palace),card,s in got:
            title=card['標題'].split('（')[0].replace('孛星','月孛').replace('炁','氣')
            self.assertEqual(title,star+'入'+palace)
            self.assertTrue(c.open_text(s))

    def test_pointer(self):
        row=c.palace_pointers([('太陽','寅宮')])['太陽']
        self.assertEqual(len(row),2)
        self.assertIn('晝夜',next(x for x in row if x['書名']=='張果星宗')['條件線索'])
        self.assertIn('原注',next(x for x in row if x['書名']=='星平總會命海')['條件線索'])
        self.assertTrue(all('文字' not in x for x in row))

    def test_specific(self):
        terms=['日','寅宮']
        matches=list(c.lookup(terms))
        self.assertEqual(len({r['卡號'] for r in matches}),3)
        for row in matches:
            results=list(c.lookup(terms,evidence_id=row['卡號']))
            self.assertTrue(results)
            for item in results:
                self.assertEqual(item['id'],row['卡號'])
                if row['標題']=='太陽入寅宮':
                    self.assertIn('夜生人主吉，日生人無成',item['引文'][0]['文字'])
        self.assertFalse(list(c.lookup(['日','申宮'],evidence_id='a49cddd3eed5c7db')))

    def test_limited(self):
        card=dict(標題='太陽入寅宮',引文=[])
        s=dict(欄位='使用規則',狀態='可搜尋',文字='夜生人另論。')
        rows=[(card,None,{**s,**kw},None,None) for kw in
              (dict(引用限制='節述'),dict(狀態='圖表待核對'),dict(欄位='備註'))]
        with patch.object(c.engine,'load',return_value=rows):
            self.assertFalse(list(c.palace_sources([('太陽','寅宮')])))

    def test_alternate(self):
        for s in ['夜誕','誕晝','日誕','晝則','晝夜','夜\n生']:
            self.assertIn('晝夜',c.engine.review_signals(dict(狀態='可搜尋',文字=s))['回查提示'])
        for text in ['夜\n\n生','夜\n【第2頁】\n生','夜\n濤注：生','夜\n《別篇》\n生']:
            self.assertNotIn('回查提示',c.engine.review_signals(dict(狀態='可搜尋',文字=text)))
        self.assertNotIn('回查提示',c.engine.review_signals(dict(狀態='可搜尋',文字='夜\n生',節選提醒='分行命中')))

    def test_annotated_context(self):
        v=dict(狀態='可搜尋',文字='同條。')
        c.engine.attach_context(v,dict(狀態='可搜尋',文字='同條。\n夜誕另論。'),v['文字'])
        self.assertEqual(c.engine.review_signals(v)['回查提示']['晝夜'],['鄰行'])


class Facts(unittest.TestCase):
    def errors(self,claim,day='晝'):
        facts=c.plan(dict(盤別='個人本命',落星={'亥宮':['金','火','孛'],'子宮':['土']},
                          晝夜=day,星曜宿度={'金':{'宿':'亢','度':0},'火':{'宿':'亢','度':1},
                                          '孛':{'宿':'亢','度':0},'土':{'宿':'角','度':0}}))
        return c.check_draft('本盤：金星在亥宮，'+claim+'。',facts,{})['差異']

    def test_day(self):
        self.assertFalse(self.errors('晝生'))
        self.assertTrue(self.errors('夜生'))
        self.assertTrue(self.errors('晝生',None))
        self.assertFalse(self.errors('若是夜生則另論',None))

    def test_relations(self):
        for v in ['金孛同宮','金星與月孛同度','火星、金星同宿','金土分宮','金星躔亢金宿']:
            self.assertFalse(self.errors(v),v)
        for v in ['土金同宮','金孛分宮','金土同度','火金同度','木星與太陽同度','金土同宿','金星躔亢火宿']:
            self.assertTrue(self.errors(v),v)

    def test_missing(self):
        data=c.plan(dict(盤別='個人本命',落星={'子宮':['日','金']},星曜宿度={'日':{'宿':'女'},'金':{'宿':'女'}}))
        self.assertTrue(c.check_draft('本盤：日金同宮，日金同度',data,{})['差異'])
        self.assertFalse(c.check_draft('本盤：日金同宮，日金同宿',data,{})['差異'])


if __name__=='__main__':
    unittest.main()
