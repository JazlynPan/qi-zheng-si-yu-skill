"""用獨立副本及合成段落檢查預覽，禁止使用正式驗證題。"""
import importlib.util
from pathlib import Path
import shutil
import subprocess
import tempfile
from unittest.mock import patch
from answer_completeness import check_completeness

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT/'qi-zheng-si-yu'


def check(search):
    def query(body, restricted='', terms=('金星','夏令')):
        c=dict(id='test',標題='合成',檔案路徑='SKILL.md',狀態='正常')
        s=dict(起行=1,書名='測試',定位='1—2頁',文字=body,狀態='可搜尋',
               欄位='使用規則',引用限制=restricted)
        with patch.object(search,'load',return_value=[(c,'合成',s,search.norm(body),'')]):
            return search.condition_search(terms,details=True)

    assert not query('【第1頁】金星【第2頁】夏令')
    assert not query('金星\n【原文對照】\n夏令')
    assert not query('金星\n\n二、夏令')
    assert not query('金星\n夏令','只供定位')
    assert not query('金星\n夏令','節述，不得冒充原句')
    assert not query('金星\n夏令','含異文須對照')
    assert not query('金\n星夏令')
    assert query('金星\n夏令')[0]['跨行提醒']
    assert query('【第1頁】金星\n【第1頁】夏令')
    assert not search._adjacent_lines('金星\n'+'夏'*401,[0])
    assert not search._adjacent_lines('金星\n編者按\n夏令',[0])
    assert search._adjacent_lines('金星\n但夏令另論',[0])==['但夏令另論']
    assert check_completeness('引文「東風')
    assert not check_completeness('「東風」')
    assert not check_completeness('{"答案":"資料中未載"}')
    print('15 項隔離、跨行及完整性測試通過')


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)/SKILL.name
        d.mkdir()
        for path in ('SKILL.md','scripts/search.py'):
            (d/path).parent.mkdir(exist_ok=True)
            shutil.copyfile(SKILL/path,d/path)
        (d/'references').symlink_to(SKILL/'references',target_is_directory=True)
        subprocess.run(['git','apply',str(ROOT/'docs/交付準備/修補預覽/檢索.diff')],cwd=tmp,check=True)
        spec=importlib.util.spec_from_file_location('review_search',d/'scripts/search.py')
        module=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        check(module)
