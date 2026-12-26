"""第 39 輪原圖、段落範圍、取證及下批清單回歸檢查。"""
import csv
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, 'qi-zheng-si-yu/scripts')
from search import search

D = Path("docs/階段3協作")
def read(name):
    with (D / name).open() as f:
        return list(csv.DictReader(f, delimiter="\t"))

images = [r for r in read("manifest_round38.tsv") if r["檔名"].endswith(".png")]
assert len(images) == 2
for r in images:
    raw = (D / r["檔名"]).read_bytes()
    assert len(raw) == int(r["位元組"]) and hashlib.sha256(raw).hexdigest() == r["SHA256"]

with open("qi-zheng-si-yu/index/cards.jsonl") as f:
    cards = {c["id"]: c for c in map(json.loads, f)}
segments = {(cid,s["起行"]):s for cid,c in cards.items() for s in c["引文"]}
poem = [s for s in segments.values() if s["書名"]=="源髓歌" and s["狀態"]=="引文待勘校"]
assert len(poem)==6 and all(not s["文字"] for s in poem)
assert not any("源髓歌雲：滾滾桃花遂水飄" in s["文字"] for s in segments.values())
editor = [s for s in segments.values() if s["書名"]=="太黅" and s["篇名"].startswith("赤黃合度")]
assert sum("整理者附文" in s["狀態"] for s in editor)==5 and not any(s["文字"] for s in editor)
assert all(segments["ae36b16ae93a09d1",i]["文字"] for i in (5,11))
for query,page,line in [("《司臺》先看命度、身度受克與不受克","41頁",92),
                         ("《司臺》疾厄先看命度還是身度？","46—46頁",96)]:
    result=search(query)[0]
    assert result["id"]=="b4376c76be72ab7e" and "未指定" in result["查證提醒"]
    assert ("司臺曆數袖裡璇璣 "+page,line) in zip(result["出處"],result["引文起行"])
tasks=read("40原頁查核清單.tsv")
assert len({r["組號"] for r in tasks})==len(tasks)==181
fixes=json.loads(Path('docs/勘校修訂/第43輪/三十段.json').read_text())['修訂']
moved={r['定位']:r for r in fixes if r['原頁碼']!=r['頁碼']}
seen=set()
for r in tasks:
    for ref in r["卡片ID@起行"].split("、"):
        cid,start=ref.split("@")
        s=segments[cid,int(start)]
        assert s["書名"]==r["書名"]
        change=moved.pop(ref,None)
        if change:
            assert change['原頁碼']==r['實頁範圍'] and s['定位']==change['頁碼']
            assert s['文字']==change['新段']
        else:
            assert s['定位']==r['實頁範圍']
        if r["組號"] in {"R40-004","R40-020","R40-024","R40-026","R40-045"}:
            assert s["原頁核對"]==r["組號"] and s["核對結果"]=="原頁已修復"
            assert s["文字"] and s["狀態"]=="可搜尋"
        else:
            assert s["文字"]
        assert ref not in seen
        seen.add(ref)
assert len(seen)==213 and not moved
print("原圖 2、待勘校同文 6、整理者附文 5、疾厄查詢 2、下批 181 組 213 段通過")
