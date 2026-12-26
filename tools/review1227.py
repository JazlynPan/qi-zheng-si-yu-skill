"""用交接 ZIP、同版《唐·洞微歌》與現有卡段重作核對，不執行包內程式。"""
from collections import Counter
import csv, hashlib, io, re, subprocess, sys, zipfile
from pathlib import Path
from opencc import OpenCC

D = Path("docs/檢查/1227")
S = Path("qi-zheng-si-yu/knowledge")
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def read(raw):
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig")),delimiter="\t"))
def write(name,header,rows):
    with (D/name).open('w',encoding='utf-8') as f:
        w=csv.writer(f,delimiter="\t",lineterminator="\n")
        w.writerow(header.split())
        w.writerows(rows)

package,pdf=map(Path,sys.argv[1:])
assert sha(package.read_bytes())=="1660811553bcc22a8b2ae73f79c18d9d6a64546c5139b4751872667d8273a7df"
z=zipfile.ZipFile(package)
manifest="manifest_1227_總表_v4.tsv"
files=read(z.read(manifest))
assert len(files)==25 and len(z.namelist())==26
for r in files:
    data=z.read(r['檔名'])
    assert len(data)==int(r['大小bytes']) and sha(data)==r['SHA256']
(D/manifest).write_bytes(z.read(manifest))
def dataset(prefix):
    name,=[n for n in z.namelist() if n.startswith(prefix)]
    return read(z.read(name))

base=read(Path("docs/階段3協作/35_校勘待決.tsv").read_bytes())
answers=dataset("H1_")
by_id={r["編號"]:r for r in answers}
assert len(by_id)==len(answers)==154 and len({x['卡片ID'] for x in base})==156
assert {x['卡片ID'] for x in base}-by_id.keys()=={"GM-104候選","擎遊分類"}
plan=[]
for r in base:
    k=r['卡片ID']
    a=by_id.get(k,{})
    choice=a.get("人類裁決","")
    note=a.get("補充備註","")
    flags=[]
    if not choice: flags.append("未列入，暫緩")
    elif choice in ("保留","僅保留報告"): flags.append("不寫卡")
    elif choice=="看不清": flags.append("未確認，備註不得作定字")
    elif k.startswith("UG-07 "): flags.append("喜神與天嗣錯欄，不轉填")
    elif k=="SRC34": flags.append("只列31張來源候選，不含戊申3張")
    elif k.startswith("BZ-"): flags.append("丙子年頭破損，保留限制")
    elif "更正" in choice or note: flags.append("逐格對備註與舊案")
    elif r["待決分類"]=="補卡": flags.append("補卡候選，先比預覽及現檔")
    else: flags.append("核對舊值與原圖")
    if choice and choice not in r["白話選項"].split("／"): flags.append("選項需核對")
    imgs=[s for s in r["對應紅框圖路徑"].split(";") if s]
    if not imgs or not all((Path("docs/待裁決/原圖")/s).is_file() for s in imgs): flags.append("圖徑待核")
    plan.append([k,r['待決分類'],r['最短原句'],choice,note,"、".join(flags),r["對應紅框圖路徑"]])
write("裁決預檢.tsv","題號 類別 原題 交接答案 補充備註 預檢分流 圖徑",plan)
print('預檢',Counter(row[5].split('、')[0] for row in plan))
assert sha(pdf.read_bytes())=='108c9ee355dbfd1cb25f227549f1eb8312fe97dad674978155cc16e28f4edd0e'
cc=OpenCC('t2s')
def norm(s):
    return re.sub('[^一-鿿]','',cc.convert(s))
pages=[norm(x) for x in subprocess.check_output(['pdftotext','-layout',pdf,'-']).decode().split('\f') if x.strip()]
assert len(pages)==16
def ranges(p):
    return [(int(a),int(b or a)) for a,b in re.findall(r'(\d+)(?:—(\d+))?',p)]
segments={}
for line in Path('docs/階段2全庫/逐段定位.tsv').read_text().splitlines()[1:]:
    n,field,i,j,b,h,p,state=line.split('\t')
    if n in ('洞微.md','計都.md') or b=='唐·洞微歌':
        segments[n,int(i)]=(int(j),b,p)
batch=[]
for r in dataset("B1_洞"):
    n,i=r['卡片檔名'],int(r['來源行'])
    start=max(a for f,a in segments if f==n and a<=i)
    end,book,p=segments[n,start]
    assert end>=i
    raw=(S/n).read_text().splitlines()[start+1:end]
    body=norm(''.join(raw))
    assert body and norm(r["卡片引文摘錄"]) in body
    tail=body[-10:]
    if book!='唐·洞微歌':
        status="他書段落，不作本書證據"
        context=''
    else:
        parts=[''.join(pages[a-1:b]) for a,b in ranges(p)]
        hits=[x.split(tail,1)[1][:40] for x in parts if tail in x]
        context='／'.join(hits)
        status="全段連續" if any(body in x for x in parts) else "僅尾句定位" if hits else "未直配"
    batch.append([n,i,start,book,p,r['風險判定'],tail,status,context])
write("洞微歌重掃.tsv","卡名 交接行 引文起行 實際書名 定位 原判 末十字 重掃 後文線索",batch)
print(Counter(r[7] for r in batch),Counter(r[7] for r in batch if '未直接' in r[5]))
