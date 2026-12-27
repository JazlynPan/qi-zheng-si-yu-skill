"""只讀四份盤面 JSON。其餘 ZIP 成員（包括疏箋）不解壓、不讀取。"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import zipfile

script = Path(__file__).resolve().parents[1] / 'qi-zheng-si-yu/scripts/chart_lookup.py'


def adapt(d):
    m = d['命身宮度']
    def palace(label):
        return re.match(r'^[子丑寅卯辰巳午未申酉戌亥]宮', label)[0]
    chart = {'盤別':'個人本命', '落星':d['落星'], '命宮':palace(m['命宮']),
             '身宮':palace(m.get('身宮') or m['身宮_依太陰'])}
    for field in ('命度','身度','命度主','身度主'):
        if field in m:
            chart[field] = m[field]
    # Horosa 雙宿制不選邊。古籍用交付表主讀值，異本括注不併入。
    software = '十一星精確宿度與動態' in d
    records = d['十一星精確宿度與動態' if software else '十一星原刻宿度']
    if len(records) != 11 or len(chart['落星']) != 12:
        raise ValueError('星宮資料不足')
    for star,record in records.items():
        if software:
            position = record['宮位']
        else:
            position,lodge,degree = re.match(r'(..)[ ](.)([0-9]+)',record).groups()
            chart.setdefault('星曜宿度',{})[star] = {'宿':lodge,'度':int(degree)}
        if star not in chart['落星'][position]:
            raise ValueError(star+'落宮不一致')
    return chart


def check(d):
    chart = adapt(d)
    def run():
        return subprocess.run([sys.executable,script,'--plan'],input=json.dumps(chart),
                              capture_output=True,text=True)
    r = run()
    r.check_returncode()
    plan = json.loads(r.stdout)
    stars = chart['落星'].values()
    next(v for v in stars if '羅睺' in v).remove('羅睺')
    next(v for v in stars if '計都' in v).append('羅睺')
    bad = run()
    if len(plan['星宮查詢']) != 11 or bad.returncode != 2 or '非對宮' not in bad.stderr:
        raise ValueError('盤面或錯置檢查未通過')
    return [plan['命身落星']['命宮'],len(plan['餘奴待核']),
            len(plan['同宿同度待核']) if '星曜宿度' in chart else None]


def main():
    p = argparse.ArgumentParser()
    p.add_argument('archive',type=Path)
    path = p.parse_args().archive
    print(hashlib.sha256(path.read_bytes()).hexdigest())
    with zipfile.ZipFile(path) as archive:
        files = sorted(n for n in archive.namelist()
                       if re.fullmatch(r'盤面資料/0[1-4]_[^/]+/chart_structured.json',n))
        if [n.split('/')[1][:2] for n in files] != ['01','02','03','04']:
            raise ValueError('四份盤面缺件或重複')
        for name in files:
            if archive.getinfo(name).file_size > 1000000:
                raise ValueError('盤面超過預期大小')
            print(name.split('/')[1],check(json.loads(archive.read(name))))


if __name__=='__main__':
    main()
