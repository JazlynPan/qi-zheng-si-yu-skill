"""核對本盤直述、相對年標及三層摘要，古文引文由既有 audit 另核。"""
import re

if __package__:
    from . import timeline_calc, twelve_step_coverage_gate
else:
    import timeline_calc, twelve_step_coverage_gate


def check(chart,text,facts):
    if __package__:
        from .chart_lookup import FULL, STARS, SIGNS, LODGES, TRAD
    else:
        from chart_lookup import FULL, STARS, SIGNS, LODGES, TRAD
    rows = []
    def record(label,actual,expected):
        state = 'invented' if expected is None else 'supported' if actual==expected else 'contradicted'
        rows.append({'欄位':label,'陳述':actual,'依據':expected,'status':state})
    pos = dict(facts['星宮查詢'])
    star = '(?:'+'|'.join(sorted(STARS,key=len,reverse=True))+')'
    series = rf'{star}(?:[、與及和]{star})*'
    place = rf'([{SIGNS}])宮|([{LODGES}])[日月金木水火土]?宿'
    pat = rf'({series})(?:同在|同居|同落|落宮於|落在|位於|入宿於|落於|躔於|坐守|坐落|落入|入於|[入居在落守躔於:：])(?:{place})'
    tables = timeline_calc.chart_timeline(chart).get('算表',[])
    def years(b,start,end):
        ranges = [{(int(r['年標'][0]),int(r['年標'][1])) for r in t['宮表']
                   if not b or b==r['支']} for t in tables]
        valid = set.intersection(*ranges) if ranges else set()
        pair = (int(start),int(end))
        record('大限',pair,pair if pair in valid else sorted(valid) or None)

    for line in text.translate(TRAD).splitlines():
        line = re.sub('「[^」]*」|『[^』]*』|\\s+','',line)
        for group,p,lodge in re.findall(pat,line):
            for s in re.findall(star,group):
                name = FULL[STARS[s]]
                expected = pos.get(name) if p else facts['宿度原標'].get(name,{}).get('宿')
                record(name,p+'宮' if p else lodge,expected)
        for field,s in re.findall(rf'([命身](?:度|宮)?主)(?:為|是|取|[:：])?({star})',line):
            raw = chart.get(field) or ''
            match = re.search(star+'$',raw)
            record(field,STARS[s],STARS[match[0]] if match else None)
        for s,field in re.findall(rf'({star})(?:為|是)([命身](?:度|宮)?主)',line):
            match = re.search(star+'$',chart.get(field) or '')
            record(field,STARS[s],STARS[match[0]] if match else None)
        for field,b in re.findall(rf'([命身]宮)(?:在|為|落|[:：])?([{SIGNS}])宮',line):
            record(field,b+'宮',chart.get(field))
        for s,b in re.findall(rf'({star})(?:落宮|在|入|居|守|落)([{SIGNS}])(?=[，。；]|$)',line):
            name = FULL[STARS[s]]
            record(name,b+'宮',pos.get(name))
        for b,s in re.findall(rf'([{SIGNS}])宮(?:有|坐|見|為|[:：])?({star})(?:坐守|獨坐|守宮|[，。；]|$)',line):
            name = FULL[STARS[s]]
            record(name,b+'宮',pos.get(name))
        interval = r'(\d{4})年?[至到~～—–-](\d{4})'
        for b,start,end in re.findall(rf'([{SIGNS}])?宮?大限(?:在|為|[:：])?'+interval,line):
            years(b,start,end)
        for b,start,end in re.findall(rf'大限(?:在|為|[:：])?([{SIGNS}])宮[（(：:]?'+interval,line):
            years(b,start,end)
    errors = [r for r in rows if r['status']!='supported']
    headings = ['原局根基','格局成敗與救應','單宮詩訣與神煞']
    parts = re.split(r'(?m)^\s*#*\s*[①②③]?\s*('+'|'.join(headings)+r')\s*$',text)
    if parts[1::2]!=headings:
        errors.append('三層標題缺失或順序錯誤')
    else:
        for label,body,checks in zip(headings,parts[2::2],[
                ['四時|令星','宮主|命主','度主'],['正證','反證','救應'],['輔助|僅供參考']]):
            if any(not re.search(term,body) for term in checks):
                errors.append(label+'缺少必要核對')
        if re.search('(?<!不)(?<!可)(?<!能)(?<!禁)(?:單憑|僅憑|推翻原局|覆蓋原局)',parts[6]):
            errors.append('輔助層疑越級')
    return {'status':'FAIL' if errors else 'PASS','事實':rows,'缺失':errors}


if __name__=='__main__':
    twelve_step_coverage_gate.cli(check)
