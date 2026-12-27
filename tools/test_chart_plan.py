"""只用已公開盤面，從 Skill 外部測試命令列。"""
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest

SCRIPT=Path(__file__).resolve().parents[1]/'qi-zheng-si-yu/scripts/chart_lookup.py'


def run(*args, data=None, ok=True):
    with tempfile.TemporaryDirectory() as directory:
        result=subprocess.run([sys.executable,SCRIPT,*args],cwd=directory,
                              input=data,capture_output=True,text=True)
    if not ok:
        assert result.returncode==2 and 'Traceback' not in result.stderr, result
        return
    result.check_returncode()
    return json.loads(result.stdout)


def plan(groups, **fields):
    data={'盤別':'個人本命','落星':groups,**fields}
    return run('--plan',data=json.dumps(data))


class ChartTests(unittest.TestCase):
    def test_first_chart(self):
        r=plan({'辰宮':[],'戌宮':['日','金'],'子宮':['木','土'],'申宮':['火','計'],
                '丑宮':['月'],'寅宮':['羅'],'酉宮':['孛'],'未宮':['炁'],'亥宮':['水']},
               命宮='辰宮',命度='軫水三度',晝夜='標夜但早於日落')
        self.assertIn('空宮',r['命身落星']['命宮'])
        self.assertEqual(len(r['同宮分查']),3)
        self.assertNotIn(['太陰','羅睺','同宮'],r['同宮分查'])
        self.assertIn('分列',r['晝夜處理'])
        self.assertEqual(r['未定位星曜'],[])

    def test_second_chart(self):
        r=plan({'子宮':['金'],'丑宮':['日','水'],'巳宮':['月','計','紫炁'],
                '申宮':['木','孛'],'酉宮':['土'],'戌宮':['火'],'亥宮':['羅']},
               命宮='子宮',命度='女土六度')
        self.assertEqual(r['命身落星'],{'命宮':['金星'],'身宮':'未確認'})
        self.assertEqual(r['主星查詞']['命度'],['女土六度','命度主'])
        self.assertEqual(r['須另查合論'],[['巳宮','太陰','計都','紫氣']])
        self.assertEqual(len(r['同宮分查']),5)
        self.assertIn('節氣',r['未提供'])
        self.assertIn('星曜宿度',r['未提供'])
        self.assertEqual(len(r['星宮查詢']),11)

    def test_partial_labels_do_not_fill_missing_fields(self):
        r=plan({'卯宮':['月']},身度主='亢宿金',命度主='室宿火',年干='甲',時辰='午',晝夜='矛盾')
        self.assertEqual(r['盤圖另標']['身度主'],'亢宿金')
        self.assertEqual(r['命身落星']['身宮'],'未確認')
        self.assertNotIn('身度',r['主星查詞'])
        gaps={x['待核']:x['相關缺項'] for x in r['分項檢查']}
        self.assertEqual(len(gaps),12)
        self.assertEqual(gaps['身宮與身度'],['身宮','身度'])
        self.assertEqual(gaps['神煞起例'],['年支'])
        self.assertEqual(gaps['晝夜'],['晝夜'])

    def test_reverse_pair(self):
        def ids(a,b):
            return {row['卡號'] for row in run(a,b,'同宮')['僅供定位，無候選不表示未載']}
        targets={'3136b0b16a1df3e2','b397cbb094001c71'}
        self.assertTrue(targets <= ids('月孛','金星') & ids('金星','月孛'))

    def test_audit(self):
        steps=plan({'申宮':['木']})['分項檢查']
        data={s['待核']:'未核：測試缺項' for s in steps}
        a,b,c,d='3136b0b16a1df3e2 b397cbb094001c71 7b215744673d3424 577b342d3a72b445'.split()
        data.update(命宮=[a,b,a,c],命主落點=[b,d])
        result=run('--audit',data=json.dumps(data))
        self.assertEqual(result['完整卡片ID'],[a,b,c,d])
        self.assertEqual(result['實際引用總張數'],4)
        self.assertEqual(result['各步張數']['命宮'],3)
        self.assertEqual(len(result['未核']),10)
        for invalid in ([a,b,c,d],[],['0000000000000000'],'未核：'):
            run('--audit',data=json.dumps(dict(data,命宮=invalid)),ok=False)
        del data['命宮']
        run('--audit',data=json.dumps(data),ok=False)

    def test_search_cli(self):
        def query(*args):
            return [json.loads(line) for line in subprocess.check_output(
                [sys.executable,SCRIPT.with_name('search.py'),*args],text=True).splitlines()]
        for terms in [('女命','身度'),('餘奴犯主',),('魁官穿度',)]:
            row=query(*terms,'--limit','1','--evidence')[0]
            self.assertTrue(row['search_trace'])
            self.assertTrue(all(t in row['引文'][0]['文字'] for t in terms))
        rows=query('命宮','--per-book','1','--limit','5')
        seen=set()
        self.assertGreater(len(rows),1)
        for r in rows:
            books={x.rsplit(' ',1)[0] for x in r['出處']}
            self.assertFalse(seen & books)
            seen.update(books)
        r=query('金孛同行','--id','efa66b37c1f1a406','--evidence')[0]
        self.assertIn('或見金同',''.join(r['引文'][0]['同段鄰行']))
        self.assertIn('亦主文科',''.join(r['引文'][0]['同段鄰行']))
        self.assertNotIn('計都同土',''.join(r['引文'][0]['同段鄰行']))

    def test_structure(self):
        r=plan({'辰宮':[],'戌宮':['木','炁'],'子宮':['火','羅'],'午宮':['計']},
               命宮='辰宮',時辰='酉時',星曜宿度={'木':{'宿':'奎','度':0},'紫氣':{'宿':'奎','度':0.2},'火':{'宿':'虛'}})
        self.assertEqual(r['命宮結構']['本宮']['星曜'],[])
        self.assertIsNone(r['命宮結構']['前鄰']['星曜'])
        self.assertEqual(r['命宮結構']['對宮']['宮位'],'戌宮')
        self.assertEqual(len(r['餘奴待核']),2)
        self.assertEqual(r['同宿同度待核'][0][-1],'標值不同')
        self.assertIn('晝夜警語',r)
        for g in [{'子宮':['羅','計']},{'子宮':['羅'],'巳宮':['計']}]:
            run('--plan',data=json.dumps({'盤別':'個人本命','落星':g}),ok=False)

    def test_draft(self):
        chart={'盤別':'個人本命','落星':{'寅宮':['金','孛']},'星曜宿度':{'金':{'宿':'氐'}}}
        ids={s['待核']:'未核：缺項' for s in plan(chart['落星'])['分項檢查']}
        ids['格局']=['3136b0b16a1df3e2']
        draft='本盤：金星在寅宮，金星躔氐宿。\n古例：金星在子宮。\n「金星與孛若縱橫，百六逢之大吉亨。」 3136b0b16a1df3e2'
        with tempfile.TemporaryDirectory() as d:
            a,b=Path(d)/'chart.json',Path(d)/'draft.md'
            a.write_text(json.dumps(chart))
            for old,new,code in [('','','0'),('寅','子','1'),('氐','箕','1'),('大吉','大凶','1'),('3136','0000','1')]:
                b.write_text(draft.replace(old,new))
                r=subprocess.run([sys.executable,SCRIPT,'--audit','--chart',a,'--draft',b],
                                text=True,input=json.dumps(ids),capture_output=True)
                self.assertEqual(r.returncode,int(code),r.stderr+r.stdout)
                self.assertEqual(bool(json.loads(r.stdout)['差異']),bool(old))

    def test_unknown_and_day(self):
        r=plan({'申宮':['木']},命宮='辰宮',晝夜='晝')
        self.assertEqual(r['命身落星']['命宮'],'未確認')
        self.assertEqual(r['晝夜處理'],'晝')
        self.assertIn('命度',r['未提供'])

    def test_reject_bad_chart(self):
        for g in [{'子宮':['紫氣'],'戌宮':['炁']},{'子':['木']},{'子宮':['不明']},{}]:
            run('--plan',data=json.dumps({'盤別':'個人本命','落星':g}),ok=False)
        run('--plan',data='{"盤別":"擇日","落星":{"午宮":["日"]}}',ok=False)
        run('--plan',data='{"盤別":"個人本命","落星":{"午宮":[],"午宮":["日"]}}',ok=False)

    def test_rule_source(self):
        r=run('紫炁','官祿宮','--evidence-id','9d0baf838ec423c4')['引文結果']
        self.assertEqual(len(r),1)
        self.assertEqual(r[0]['引文'][0]['書名'],'望斗仙經')
        self.assertIn('官祿宮中紫炁辰',r[0]['引文'][0]['文字'])
        self.assertFalse(run('金星','子宮','--evidence-id','9d0baf838ec423c4')['引文結果'])

    def test_natal_source(self):
        r=run('--natal','太陽','辰宮','--evidence-id','7b48a5279ad4136b')['引文結果']
        self.assertIn('與日同躔辰宮',r[0]['引文'][0]['文字'])
        self.assertFalse(run('--natal','太陽','辰宮','--evidence-id','02477bb1dd4501cb')['引文結果'])


if __name__=='__main__':
    unittest.main()
