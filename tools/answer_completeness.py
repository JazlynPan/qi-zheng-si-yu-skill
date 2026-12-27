"""通用回答完整性檢查：偵測引號／括號未閉合、引文截斷與異常結尾。"""
import re

QUOTE_PAIRS = (('「', '」'), ('『', '』'), ('“', '”'), ('‘', '’'))
BRACKET_PAIRS = (('《', '》'), ('〈', '〉'), ('（', '）'), ('〔', '〕'), ('【', '】'))
OPEN_MARKS = ''.join(a for a, _ in QUOTE_PAIRS + BRACKET_PAIRS) + '(['
DANGLING_PUNCT = '，、：；—–-·,'
DANGLING_TAILS = set('的了而且則若或與及於為在將把被由因但惟然如以其之又並亦乃即')
VALID_ENDINGS = set('。！？…；.!?)」』》〉）〕】頁段行}]"' + "'")


def _strip_code_blocks(text):
    return re.sub(r'```[\s\S]*?```', '', text)


def check_completeness(text):
    """回傳偵測到的完整性異常標籤列表；空串列表示結構完整。"""
    if not text or not text.strip():
        return ['空回答']
    cleaned = _strip_code_blocks(text).strip()
    if not cleaned:
        return []
    issues = []

    unclosed_quote = any(cleaned.count(o) > cleaned.count(c) for o, c in QUOTE_PAIRS)
    extra_quote = any(cleaned.count(c) > cleaned.count(o) for o, c in QUOTE_PAIRS)
    if unclosed_quote:
        issues.append('引號未閉合')
    elif extra_quote:
        issues.append('引號未成對')

    unclosed_bracket = any(cleaned.count(o) > cleaned.count(c) for o, c in BRACKET_PAIRS)
    extra_bracket = any(cleaned.count(c) > cleaned.count(o) for o, c in BRACKET_PAIRS)
    if unclosed_bracket:
        issues.append('括號或書名號未閉合')
    elif extra_bracket:
        issues.append('括號或書名號未成對')

    lines = [ln.strip() for ln in cleaned.splitlines() if ln.strip()]
    last = lines[-1] if lines else ''
    tail = last.rstrip('*_` ')
    if not tail:
        return issues

    is_table_row = tail.startswith('|') and tail.endswith('|')
    is_heading = tail.startswith('#')
    if not is_table_row and not is_heading:
        if tail[-1] in OPEN_MARKS:
            issues.append('結尾落於開引號或括號')
        elif tail[-1] in DANGLING_PUNCT:
            issues.append('結尾落於未完標點')
        elif tail[-1] not in VALID_ENDINGS:
            plain = re.sub(r'^(?:[-*+]|\d+[.、)])\s*', '', tail)
            cjk_len = len(re.findall(r'[\u4e00-\u9fff]', plain))
            if unclosed_quote or unclosed_bracket:
                issues.append('引文疑截斷')
            elif plain and plain[-1] in DANGLING_TAILS:
                issues.append('異常結尾(語句未完)')
            elif (cjk_len >= 15
                  and not re.search(r'(?:[a-f0-9]{16}|未載|未提取|未提及|無此條|未見記載)$', plain)):
                issues.append('異常結尾(無句末標點)')

    return list(dict.fromkeys(issues))


def main():
    """讀取新回答 JSONL，逐筆報告，不改動輸入檔或既有題庫的分數。"""
    import json
    import sys
    bad = 0
    for n, line in enumerate(sys.stdin, 1):
        try:
            row = json.loads(line)
            if not isinstance(row, dict):
                raise ValueError
            answer = row.get('answer', row.get('回答', ''))
            if not isinstance(answer, str):
                raise ValueError
        except ValueError:
            print(json.dumps({'行': n, '警示': ['無效回答格式']}, ensure_ascii=False))
            bad += 1
            continue
        flags = check_completeness(answer)
        if row.get('finish_reason') in ('length', 'content_filter', 'max_tokens'):
            flags.append('生成提前結束')
        if flags:
            print(json.dumps({'行': n, '題號': row.get('id'), '警示': flags}, ensure_ascii=False))
            bad += 1
    return int(bool(bad))


if __name__ == '__main__':
    raise SystemExit(main())
