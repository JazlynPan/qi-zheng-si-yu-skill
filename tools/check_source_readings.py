"""以 PyMuPDF 核對四份本機 PDF。依序傳入增訂、指南、玉鏡、璇璣。"""
import hashlib, sys, json
from pathlib import Path
import fitz
D=Path(__file__).resolve().parents[1]/'docs'
ledger={r[1]:r for s in (D/'來源清單.md').read_text().splitlines()
        if s.startswith('|') and (r:=s.split('|'))[4].isdigit()}
books=['增訂天官五星','五星三命指南大全','五星玉鏡—','璇璣抉微']
def verify(paths):
    result=[]
    for book,path,page,value in zip(books,paths,[337,49,46,66],'强弱弱强',strict=True):
        digest=hashlib.sha256(Path(path).read_bytes()).hexdigest()
        if digest!=ledger[book][5]:raise ValueError(book+' 雜湊不同')
        with fitz.open(path) as doc:
            if len(doc)!=int(ledger[book][4]):raise ValueError(book+' 頁數不符')
            def check(p,phrase,note):
                if phrase not in ''.join(doc[p-1].get_text().split()):
                    raise ValueError(f'{book} 第{p}頁未找到原句')
                result.append(dict(帳本書名=book,頁碼=p,SHA256=digest,文字層核對=note))
            check(page,'命主居'+value+'实之宫，及坐官贵生旺之地，主贵。','命主居'+('強' if value=='强' else '弱')+'實之宮（轉繁）')
            if book==books[1]:
                check(1,'本次整理的书为《袁天罡五星三命指南》','內題《袁天罡五星三命指南》')
                check(13,'定三元星（天地人相生）亥卯未为命宫者，木为天元印，火为地元禄，土为人元绶。','定三元星及亥卯未句')
            if book==books[3]:
                check(6,'阑干：张十四柳三参四毕七奎一危二女二箕二尾四亢二翼十二','闌干宿度連文，僅旁證，不推補缺格')
    return result
if __name__=='__main__':
    rows=verify(sys.argv[1:])
    (D/'階段2全庫/四書原頁核對.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n')
