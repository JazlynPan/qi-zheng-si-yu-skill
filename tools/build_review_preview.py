"""從受測提交製作獨立預覽，不改工作樹。參數為要新增的 ZIP 路徑。"""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys
import zipfile
import hashlib

BASE = 'ee0ea2b9eb2ff7667f1d6add30fc8bcb78c615a3'
ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / 'docs/交付準備/修補預覽/檢索.diff'
FILES = ['qi-zheng-si-yu/SKILL.md','qi-zheng-si-yu/scripts/search.py']


def build(dest):
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        archive = folder/'base.zip'
        subprocess.run(['git','archive','--format=zip','-o',str(archive),BASE,
                        'qi-zheng-si-yu'],cwd=ROOT,check=True)
        with zipfile.ZipFile(archive) as original:
            for name in FILES:
                original.extract(name,folder)
            subprocess.run(['git','apply',str(PATCH)],cwd=folder,check=True)
            with zipfile.ZipFile(dest,'x',compression=zipfile.ZIP_DEFLATED) as out:
                for name in original.namelist():
                    data=(folder/name).read_bytes() if name in FILES else original.read(name)
                    info=original.getinfo(name)
                    info.extra=b''
                    out.writestr(info,data)
        with zipfile.ZipFile(archive) as original, zipfile.ZipFile(dest) as out:
            if out.namelist()!=original.namelist() or out.testzip():
                raise ValueError('壓縮檔檢查失敗')
            changed=[n for n in out.namelist() if original.read(n)!=out.read(n)]
            if set(changed)!=set(FILES):
                raise ValueError(changed)
        print(hashlib.sha256(dest.read_bytes()).hexdigest(), dest.name)


if __name__=='__main__':
    build(Path(sys.argv[1]).resolve())
