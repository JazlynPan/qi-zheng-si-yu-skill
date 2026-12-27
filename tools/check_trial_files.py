"""內部試用候選清單。無預設壓縮或上傳動作，亦不認定已獲發行權。"""
from pathlib import Path
from subprocess import check_output

root = Path(__file__).resolve().parents[1]
skill = root/'qi-zheng-si-yu'
fixed = set('''SKILL.md ETHICS.md scripts/chart_lookup.py scripts/search.py scripts/requirements.txt
references/chart-input.md references/glossary.md references/query_aliases.md references/variants.md
references/書籍總覽.md index/cards.jsonl index/search.sqlite index/topics.jsonl index/keywords.md
index/其他.md index/命例.md index/單句詩訣.md index/圖表待核對.md index/術語.md index/規則.md'''.split())


def candidates():
    raw = check_output(['git','ls-files','-z','--','knowledge/*.md'],cwd=skill)
    cards = set(raw.decode().strip('\0').split('\0'))
    if len(cards)!=20474:
        raise ValueError('卡片數變動，須複核清單')
    for name in sorted(fixed | cards):
        path = skill/name
        if (not path.is_file() or path.resolve()!=path or len(Path(name).parts)>2 or
                any(t in name for t in ('封存答案','作者疏箋','交接包','author_notes'))):
            raise ValueError(name)
        yield path
    for name in ['LICENSE','THIRD_PARTY_NOTICES.md']:
        path = root/name
        if not path.is_file() or path.resolve()!=path:
            raise ValueError(name)
        yield path


if __name__=='__main__':
    print('內部候選檔',sum(1 for _ in candidates()),'未建立發行包')
