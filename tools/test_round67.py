"""公開引文及合成負例。禁止以個案反饋決定吉凶。"""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'qi-zheng-si-yu/scripts'))
import chart_lookup as c

CID='1'*16


def segment(text, **kw):
    return dict(狀態='可搜尋',書名='甲書',定位='9頁',起行=7,文字=text) | kw


def inspect_quote(*segments, day=None):
    facts=c.plan(dict(盤別='個人本命',命宮='子宮',落星={'子宮':['金']},晝夜=day))
    tasks=[]
    text='本盤：金星在子宮。\n《甲書》第9頁「正文命中」'+CID
    result=c.check_draft(text,facts,{CID:dict(引文=segments)},review=tasks)
    assert not result['差異'],result
    c.review_keys(tasks,text,facts)
    return tasks


class Review(unittest.TestCase):
    def test_split_quote(self):
        task,=inspect_quote(segment('正文\n命中。\n夜生另論。\n原注：有救。'))
        self.assertEqual(set(task['須核']),{'晝夜','原注','條件與救應'})

    def test_unrelated(self):
        for sep in ['\n\n','\n【第10頁】','\n《乙書》\n','\n新條。\n','\n編者按：','\n濤注：']:
            self.assertFalse(inspect_quote(segment('正文命中。'+sep+'原注：另論。')),sep)

    def test_wrong_source(self):
        for kw in [dict(書名='乙書'),dict(定位='10頁'),dict(狀態='圖表待核對'),dict(引用限制='節述')]:
            self.assertFalse(inspect_quote(segment('正文命中。'),segment('正文命中。原注：另論。',**kw)))

    def test_ambiguous(self):
        tasks=inspect_quote(segment('正文命中。夜生另論。'),segment('正文命中。原注：待查。',起行=9))
        self.assertEqual([t['起行'] for t in tasks],[7,9])

    def test_repeat(self):
        tasks=inspect_quote(segment('正文命中。\n新條。\n正文命中。\n原注：後條。'))
        self.assertEqual(len(tasks),1)

    def test_changed(self):
        a,b=[inspect_quote(segment('正文命中。夏令另論。'),day=d) for d in ['晝','夜']]
        record={a[0]['核對碼']:dict(處置='分列',理由='節氣未知')}
        self.assertFalse(c.check_review(a,record))
        self.assertTrue(c.check_review(b,record))
        changed=[{k:v for k,v in a[0].items() if k!='核對碼'}]
        c.review_keys(changed,'另一稿',{})
        self.assertTrue(c.check_review(changed,record))

    def test_unknown(self):
        tasks=inspect_quote(segment('正文命中。日生另論。'))
        for status,reason in [('採用','直接用晝生'),('待定','未填'),('分列',' ')]:
            self.assertTrue(c.check_review(tasks,{tasks[0]['核對碼']:dict(處置=status,理由=reason)}))
        self.assertTrue(c.check_review(tasks,{}))
        self.assertFalse(c.check_review(tasks,{tasks[0]['核對碼']:dict(處置='分列',理由='時辰未核')}))

    def test_short_quotes_from_real_cards(self):
        examples=[
            ('9031d9e7cb89fab2','羅躔井宿號天空','若得木星同在度','先難後易'),
            ('abbfc6dd5aff4d64','紫氣木星雖吉曜','宮主強時','主財虛耗'),
            ('a49cddd3eed5c7db','日居人馬號天桑','夜生人主吉','日生人無成'),
            ('61daba22baf03726','木躔翼宿號天才','翼火蛇','火星升殿')]
        cards={}
        entries={key:'未核：測試' for key,_ in c.CHECKS}
        entries['命宮']=[e[0] for e in examples[:2]]
        entries['格局']=[e[0] for e in examples[2:]]
        c.audit(entries,cards)
        for cid,phrase,first,second in examples:
            with self.subTest(cid=cid):
                tasks=[]
                facts=c.plan(dict(盤別='個人本命',命宮='子宮',落星={'子宮':['金']}))
                r=c.check_draft('本盤：金星在子宮。\n「'+phrase+'」'+cid,facts,cards,review=tasks)
                self.assertFalse(r['差異'])
                lines=json.dumps(tasks,ensure_ascii=False)
                self.assertIn(first,lines)
                self.assertIn(second,lines)


if __name__=='__main__':
    unittest.main()
