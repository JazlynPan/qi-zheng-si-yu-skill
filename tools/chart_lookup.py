"""相容第 54–56 輪的命令與測試。實作隨 Skill 發布。"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'qi-zheng-si-yu'))
from scripts.chart_lookup import (FULL, HOUSES, LODGES, SIGNS, STARS, engine,
    lookup, main, matches_title, natal, open_text, plan, probes, related_sources,
    same_location, variants)

if __name__=='__main__':
    main()
