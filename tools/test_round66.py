"""只測公開引文、工程盤與合成負例。"""
import json
from pathlib import Path
import subprocess
import sys
import unittest

root=Path(__file__).resolve().parents[1]
scripts=root/'qi-zheng-si-yu/scripts'
sys.path.insert(0,str(scripts))
import chart_lookup as c
import search as s


def example(groups):
    return dict(盤別='個人本命',命宮='寅宮',落星=groups)


class Compare(unittest.TestCase):
    def setUp(self):
        self.a=example({'寅宮':['火','木'],'卯宮':[]})

    def test_split(self):
        d=c.compare_charts(self.a,example({'卯宮':['火'],'寅宮':['木']}))
        self.assertEqual(d['僅甲見同宮'][0]['另盤'],'分宮')
        self.assertEqual(d['命身結構']['命宮']['乙']['本宮']['星曜'],['木星'])

    def test_missing(self):
        d=c.compare_charts(self.a,example({'寅宮':['木']}))
        self.assertEqual(d['僅甲見同宮'][0]['另盤'],'未定位，不能排除')
        self.assertEqual(d['宮內星曜']['卯宮'],dict(甲=[],乙=None))

    def test_order(self):
        d=c.compare_charts(self.a,example({'寅宮':['木星','火星'],'卯宮':[]}))
        for k in ['宮內星曜','命身結構','落宮','僅甲見同宮','僅乙見同宮']:
            self.assertFalse(d[k])

    def test_invalid_second(self):
        with self.assertRaises(ValueError):
            c.compare_charts(self.a,example({'寅宮':['羅','計']}))


class Delivery(unittest.TestCase):
    def setUp(self):
        self.card='1'*16
        self.result={'完整卡片ID':[self.card],'未核':{'行限':'未核：缺時點'}}
        self.report=f'正文 {self.card}\n行限未核：缺時點\n## 實際引用共 1 張\n{self.card}'

    def test_valid(self):
        self.assertFalse(c.check_delivery(self.report,self.result))

    def test_missing(self):
        for part in ['行限未核','實際引用共','正文 '+self.card,'1 張']:
            self.assertTrue(c.check_delivery(self.report.replace(part,''),self.result))

    def test_id(self):
        for text in [self.report+' '+self.card,self.report[:-16],self.report+' '+'2'*16,
                     self.report.replace('正文','2'*16)]:
            self.assertTrue(c.check_delivery(text,self.result))


class Evidence(unittest.TestCase):
    def test_boundaries(self):
        for status,limit in [('可搜尋','只供定位'),('可搜尋','節述'),('圖文混合待核','')]:
            v=dict(文字='原注：若',狀態=status,引用限制=limit)
            self.assertNotIn('回查提示',s.review_signals(v))

    def test_adjacent(self):
        v=dict(文字='上句。',狀態='可搜尋')
        s.attach_context(v,{**v,'文字':'上句。\n夜生人另論。'},v['文字'])
        self.assertEqual(s.review_signals(v)['回查提示']['晝夜'],['鄰行'])

    def test_sources(self):
        for text,cid,required in [
            ('日居人馬','a49cddd3eed5c7db',{'晝夜'}),
            ('火羅來照','4b6ef7a29f8fc1cf',{'晝夜'}),
            ('羅躔井宿','9031d9e7cb89fab2',{'原注','條件與救應','度與限'}),
            ('紫氣木星','abbfc6dd5aff4d64',{'原注','條件與救應'}),
            ('行四土度','1fccf9067b661aff',{'度與限'}),
            ('木躔翼宿','61daba22baf03726',{'原注'}),
            ('雖有文章','b1c724fdebfb937a',{'條件與救應'})]:
            with self.subTest(text=text):
                row=json.loads(subprocess.check_output([sys.executable,s.__file__,text,'--id',cid,'--evidence']))
                self.assertTrue(any(required<=set(e.get('回查提示',{})) for e in row['引文']))


if __name__=='__main__':
    unittest.main()
