"""格式及引文訊號檢查，不計算命中率或自造信心。"""
import re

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
    unique = set(verified)
    anchors = {star for star,_ in facts['星宮查詢']}
    anchors.update(p for _,p in facts['星宮查詢'])
    anchors.update(v['宿']+'宿' for v in facts['宿度原標'].values())
    day = facts.get('晝夜處理')
    if day in ('晝','夜'):
        anchors.add(day+'生')
    def relevant(s):
        return (any(a in s for a in anchors)
                and re.search('同宮|躔|若|惟|反|忌|則|喜|逢|守|入|臨|照|會|晝生|夜生',s))
    count = sum(bool(relevant(s)) for s in unique)
    return {'去重直引':len(unique),'條件句候選':count,
            '專盤實質條文比例':count/len(unique) if unique else None,
            '限制':'詞面代理，未確認全部前提，非評分'}
