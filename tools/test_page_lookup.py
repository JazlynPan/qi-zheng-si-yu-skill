"""檢驗單書頁面定位、跨頁、無權讀取的段落與同卡多來源隔離。"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path('qi-zheng-si-yu/scripts').resolve()))
from search import search,evidence

def get(query,card_id=None):
    return evidence(search(query,card_id=card_id,limit=5),query)

for page in range(47,52):
    result=get(f'《天星选择秘旨》第{page}页附图')
    assert result[0]['id']=='487c2a88b205be77'
    refs=result[0]['引文']
    assert len(refs)==1 and refs[0]['書名']=='天星選擇秘旨'
    assert '文字' not in refs[0] and '未提取' in refs[0]['說明']
for page in (46,52):
    assert not get(f'《天星選擇秘旨》第{page}頁附圖','487c2a88b205be77')
assert not get('《五星玉鏡》第０頁')
assert get('《五星玉鏡》第５頁辰宮')[0]['標題']=='辰宮'
assert get('《袁天罡五星三命指南》第26頁四正宮')[0]['引文'][0]['起行']==11
assert not get('《袁天罡五星三命指南》第27頁四正宮','f4f1cec08215f4ac')
print('書頁定位 11 項通過')
