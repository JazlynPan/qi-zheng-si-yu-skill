"""格式及引文訊號檢查，不計算命中率或自造信心。"""
import re

if __package__:
    from .evidence_routes import SOURCES
else:
    from evidence_routes import SOURCES

QUESTION = re.compile(r'(?mi)^\s*#{1,6}[ \t]*(?:Q\s*\d+|第[一二三四五六七八九十\d]+題)[^\n]*(?:\n|$)')
HEDGE = re.compile(
    r'先升後降|先降後升|先吉後凶|先凶後吉|先順後逆|先逆後順|喜憂參半|難言定論|勝負難料|'
    r'或(?:偏|不|升|降|上升|下降|轉好|轉差|順|逆|吉|凶|勝|負|受阻|失敗|退)|'
    r'也許|可能|一方面|另一方面|不排除|可進可退|有好有壞|亦可能|一則|皆有|都有|吉凶參半|[／/；]|但|然而|也可|亦可|也偏|未必')


def answer(main, confidence, counter):
    if (confidence not in ('高','中','低') or not main.strip() or not counter.strip()
            or re.search('偏順.*偏逆|偏逆.*偏順|上升.*下降|下降.*上升|一面.*一面|同時.*(?:下跌|上揚)',main)
            or '\n' in main or HEDGE.search(main) or re.search('[。！？].+',main.strip())):
        raise ValueError('每題須有單一方向、信心高／中／低及獨立反證')
    return f'主斷：{main.strip()}\n信心：{confidence}\n反證／保留條件：{counter.strip()}'


def check(text):
    errors = []
    questions = QUESTION.split(text)[1:]
    if not questions:
        return [[0,'缺分題標題，請用 ### Q1 或 ### 第一題']]
    for n,body in enumerate(questions,1):
        m = re.match(r'\s*主斷：([^\n]+)\n信心：([高中低])\n反證／保留條件：([^\n]+)',body)
        try:
            if not m:
                raise ValueError('先列主斷、信心、反證／保留條件')
            answer(*m.groups())
        except ValueError as exc:
            errors.append([n,str(exc)])
    return errors


def specificity(verified, facts):
    # 僅計可對上盤面名詞的條件句。定義句不會因重複引述而加分。
    # 同一短句只計一次。通則以實際通過核對的卡號判斷。
    general_ids = {cid for group in SOURCES.values() for cid in group}
    unique, general = set(),set()
    for item in verified:
        body,cid = item if isinstance(item,tuple) else (item,None)
        unique.add(body)
        if cid in general_ids:
            general.add(body)
    positions = dict(facts['星宮查詢'])
    anchors = set(positions) | set(positions.values())
    anchors.update(v['宿']+'宿' for v in facts['宿度原標'].values())
    day = facts.get('晝夜處理')
    if day in ('晝','夜'):
        anchors.add(day+'生')
    short = dict(zip('太陽 太陰 水星 金星 火星 木星 土星 羅睺 計都 月孛 紫氣'.split(),
                     '日 月 水 金 火 木 土 羅 計 孛 氣炁'.split()))
    chars = ''.join(short.get(star,'') for star in positions)
    # 單字須有星宮語境；「孛羅夾」等雙星關係可省略賓語。
    obj = (r'[子丑寅卯辰巳午未申酉戌亥命身限度]|財帛|兄弟|田宅|男女|奴僕|夫妻|疾厄|遷移|官祿|福德|相貌'
           r'|[角亢氐房心尾箕斗牛女虛危室壁奎婁胃昴畢觜參井鬼柳星張翼軫]宿')
    pair = re.compile(
        rf'[{chars}]{{2}}(?:夾|拱|沖|同宮)|[{chars}]躔[角亢氐房心尾箕斗牛女虛危室壁奎婁胃昴畢觜參井鬼柳星張翼軫]'
        rf'|[{chars}](?:入|守|臨|居|照|會|克|犯|夾|拱|沖)(?:{obj}|[{chars}])') if chars else None

    def relevant(s):
        s = re.sub(r"今日|本月|日時"," ",s)
        return (pair and pair.search(s)) or (any(a in s for a in anchors)
                and re.search('同宮|躔|若|惟|反|忌|則|喜|逢|守|入|臨|居|照|會|克|犯|晝生|夜生',s))

    count = sum(1 for s in unique-general if relevant(s))
    return {'去重直引':len(unique),'通則數':len(general),'專盤數':count,
            '其他引文數':len(unique-general)-count,'條件句候選':count,
            '專盤實質條文比例':count/len(unique) if unique else None,
            '限制':'詞面代理，未確認全部前提，非評分'}
