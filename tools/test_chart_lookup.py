"""公開盤的已知檢索缺口回歸，不載入正式驗證集。"""
import unittest
import chart_lookup as chart

class CandidateTests(unittest.TestCase):
    def test_order(self):
        self.assertEqual(chart.variants(['木','月孛','同宮']),['木孛同宮','孛木同宮'])
        for word in ['同度','在前','守照','相沖']:
            self.assertFalse(chart.variants(['木','月孛',word]))
        self.assertFalse(chart.variants(['月孛','月宿']))

    def test_candidates(self):
        for q,cid in [
            ('紫氣 井','b0ad5e71333b97fc'),('月孛 胃','1f5a85b3de48cf8a'),
            ('木 月孛 同宮','c3cfe5d3e5728662'),('金星 子宮','aef9efa54534dd54'),
            ('土星 酉宮','577b342d3a72b445'),('木星 申宮','d71a02e303826ae6'),
            ('紫氣 疾厄','dfa3a264565b28c6'),('金星 命宮','c478f9359cd96a30')]:
            with self.subTest(q=q):
                self.assertIn(cid,[r['卡號'] for r in chart.lookup(q.split())])

    def test_rule(self):
        row=next(chart.lookup(['土星','酉宮']))
        self.assertEqual((row['起行'],row['同頁另查']),([5],[11]))
        a=dict(書名='書',篇名='篇',定位='1頁',狀態='可搜尋',文字='甲',起行=1,欄位='核心概念')
        b=dict(a,起行=2,欄位='使用規則')
        for change in [dict(書名='另書'),dict(篇名='異篇'),dict(定位='2頁'),
                       dict(引用限制='只供定位'),dict(引用限制='節述'),dict(狀態='圖表待核對')]:
            self.assertFalse(chart.same_location({'引文':[a,{**b,**change}]},[1]))

    def test_normalized_names(self):
        for q,expected in [('金 田宅宮','金星守照田宅'),('羅睺 戌宮','羅星戌宮變曜'),
                           ('土星 夫妻宮','土星守照妻妾'),('太陽 柳土','日躔柳宿')]:
            self.assertEqual(chart.variants(q.split()),[expected])
        self.assertFalse(chart.variants(['太陽','柳水']))
        self.assertFalse(chart.matches_title('月火同宮','羅火同宮'))
        self.assertFalse(chart.matches_title('土星守照官祿','火星守照官祿'))

    def test_aliases_and_poems(self):
        expected={
            '紫炁 寅宮':'7f2a0af3973b2511',
            '紫炁 官祿宮':'ab3b577e69a46419 9d0baf838ec423c4',
            '紫炁 參水':'63699bb37ab1a0c2 a11621b4ed337308 db9f965194f475a4',
            '紫炁 月孛 同宮':'eab40f9cbede2dcd',
            '太陽 紫炁 同宮':'581e1aeada073a05 abe2e0ad45b326dc ec7155a054f92388',
            '金星 子女':'15e168947c0bfb87',
            '土星 僕役':'67f2eea7c4f6c049',
            '木星 羅睺 同宮':'78acf0b7aa6eac9b',
        }
        for q,ids in expected.items():
            with self.subTest(q=q):
                got=[r['卡號'] for r in chart.lookup(q.split())]
                self.assertTrue(set(ids.split())<=set(got[:10]))
                self.assertEqual(len(got),len(set(got)))
        self.assertFalse(chart.matches_title('同宮交會·木火','木羅同宮'))
        self.assertFalse(chart.matches_title('同宮交會·木羅金','木羅同宮'))

    def test_natal_joint(self):
        def ids(s,p):
            return {x[0] for x in chart.natal(s,p)}
        self.assertTrue(ids('紫炁','酉宮'))
        self.assertEqual(ids('紫炁','酉宮'),ids('紫氣','酉宮'))
        for s in ('太陽','金星'):
            self.assertIn('7b48a5279ad4136b',ids(s,'辰宮'))
        self.assertNotIn('7b48a5279ad4136b',ids('木星','辰宮'))
        self.assertNotIn('02477bb1dd4501cb',ids('太陽','辰宮'))

    def test_shared_line(self):
        row=next(chart.lookup(['木星','角宿']))
        self.assertEqual(row['同頁另查'],[15])
        self.assertEqual([s['書名'] for s in row['另查出處']],['三臺星平命書正宗'])

    def test_natal_phrase(self):
        for q,hit,blocked in [('火星 午宮','4db616936a8ceb92','9d9f599fce8c03dc'),
                              ('太陽 卯宮','aa4010319b5e7b72','8edabd45b4ca8071')]:
            ids={r[0] for r in chart.natal(*q.split())}
            self.assertIn(hit,ids)
            self.assertNotIn(blocked,ids)

    def test_natal(self):
        for q,blocked in [('金星 子宮',{'8f2e4c1dece0b7d7','18770f76dcd4196b'}),
                          ('太陰 巳宮',{'5f7dbec9e541d6ae'}),
                          ('太陰 丑宮',{'242cef1209d4c9f2','8edabd45b4ca8071'})]:
            ids={r[0] for r in chart.natal(*q.split())}
            self.assertTrue(ids)
            self.assertFalse(ids & blocked)
            if q=='太陰 丑宮':
                self.assertIn('47efa34d88baeaac',ids)

if __name__=='__main__':
    unittest.main()
