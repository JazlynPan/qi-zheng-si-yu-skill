"""以現有卡片的實際段落分書，已核與未開放段落不再派件。"""
import csv, json
from collections import Counter, defaultdict
from pathlib import Path

D = Path("docs/階段3協作")
S = Path("qi-zheng-si-yu")
def read(p):
    with p.open(encoding="utf-8-sig") as f:
        yield from csv.DictReader(f, delimiter="\t")

cards = {c["id"]: c for c in map(json.loads, (S / "index/cards.jsonl").open())}
known = {(r["卡片ID"], int(r["起行"])) for r in read(D / "31_百卡.tsv")}
groups = defaultdict(list)
counts = Counter()
def schedule(key, c, seg, batch, seq):
    if (c["id"], seg["起行"]) in known or not seg["文字"]:
        counts["已抽查或未開放"] += 1
        return
    text = seg["文字"].split("\n",1)[-1].strip()
    if not text:
        counts["無正文"] += 1
        return
    groups[(key, seg["書名"], seg["定位"], text)].append(
        (c["id"], seg["起行"], batch, seq))

for r in read(D / "39本機核對.tsv"):
    if r["比對原項"] in ("原項", "無正文"):
        continue
    c = cards[r["卡片ID"]]
    n = int(r["行"])
    seg = max((x for x in c["引文"] if x["起行"] <= n), key=lambda x: x["起行"])
    key = r["類別"].removeprefix("同")
    book = {"3":"七政四餘命學","40":"太黅","41":"太黅","92":"源髓歌"}[key]
    if seg["書名"] != book:
        counts["來源不符"] += 1
        continue
    if key == "41":
        counts["整理者附文已查或其他篇"] += 1
        continue
    schedule(key, c, seg, r["比對原項"], r["資料序號"])
for c in cards.values():
    for s in c["引文"]:
        if s["書名"] == "唐·洞微歌" and s["文字"]:
            schedule("25", c, s, "同書條件", "-")
with (D / "40原頁查核清單.tsv").open("w") as f:
    w = csv.writer(f, delimiter="\t", lineterminator="\n")
    w.writerow(["組號","原類別","書名","實頁範圍","卡片ID@起行","來源批次","39序號","短句定位"])
    for i, ((key, book, page, text), links) in enumerate(sorted(groups.items()),1):
        locs = dict.fromkeys(f"{cid}@{line}" for cid,line,*_ in links)
        w.writerow([f"R40-{i:03}",key,book,page,"、".join(locs),
                    "、".join(sorted({r[2] for r in links})), "、".join(r[3] for r in links),
                    " ".join(text.split())[:55]])
print(counts, Counter(x[1] for x in groups),len(groups))
