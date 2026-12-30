# 七政四餘原文資料庫

查古籍條文、比較不同版本，也能依外部軟體提供的本命盤，逐項核對適用條件和例外。回答附書名、頁段及卡號，節述與原句分列。

## 為什麼做這個

- 不必在多本書裡反覆翻找同一個詞。
- 每個說法都能回到原書核對。
- 不同書的說法分開保存，避免混在一起。

## 現在能用嗎

**可個人非商用試用，尚未正式驗收。** 請先閱讀[有限試用條件](LICENSE)與[第三方來源](THIRD_PARTY_NOTICES.md)。本專案未授權整批提取受保護的語料。

| 工作 | 進度 |
|---|---|
| 把書整理成卡片（原有19本） | 完成 |
| 補整理新增的書 | 已建卡，疑字及未提取圖表保留限制 |
| 去重與檢查 | 完成 |
| 做成可用的 skill | 可查證與帶盤試讀，真人回饋待評 |
| 測試 | 進行中（正式測試未達標） |

[目前狀態](docs/狀態.md)　[書籍帳本](docs/來源清單.md)

## 卡片長什麼樣

取自[一日復來（蘭臺妙選）](qi-zheng-si-yu/knowledge/一日復來（蘭臺妙選）.md)，已截短：

```markdown
#七政四餘

## 核心概念

《司臺曆數袖裡璇璣》第75頁“蘭臺妙選上篇”：

一日復來：自本位順數至第七位是也。如甲子見庚午，乙丑見辛未，丙寅見壬申之類。
```

## 怎麼運作

1. 逐頁閱讀，把書中內容整理成卡片。
2. 建立索引，查詢時只找相關卡片。
3. 回答只依卡片，不同書的說法並列。

## 個人試用

在專案根目錄以獨立 Python 環境執行。先讀 [Skill 入口](qi-zheng-si-yu/SKILL.md)及[使用界線](qi-zheng-si-yu/ETHICS.md)。

```sh
cd qi-zheng-si-yu
python -m pip install -r scripts/requirements.txt
python scripts/search.py --conditions 月計 同宮 --evidence --limit 3
python scripts/chart_lookup.py --plan < chart.json
```

最後一行需要自行提供符合[盤面欄位](qi-zheng-si-yu/references/chart-input.md)的本命 JSON。先記宿度制、安命安身法、羅計方向及時間基準。回歸今宿與恆星制可能改變命宮、入宿與宮職，分檔查證。宿內度數不可填黃經。未知欄位用 null，確認空宮才填 []。請勿提交真人出生資料。

單項查詢最多五張卡。整盤按十二步各查一至三張，缺證就標明缺項。搜尋命中仍要讀上下文及原注。

## 它不做什麼

可匯入外部盤，或用出生資料做[本地排盤試算](qi-zheng-si-yu/references/chart-input.md#本地排盤)。古籍與星曆的對照僅供研究。請勿依單條古文決定醫療、婚姻、財務或其他重大事項。

## 資料夾說明

- `docs/`：書籍帳本、工作規則與目前狀態。
- `docs/catalog/`：每本書的章節結構及待核對頁。
- `docs/歷史/`：過去的進度與檢查報告。
- `evals/`：測試題目與結果。
- `tools/`：整理資料與檢查用的程式。
- `qi-zheng-si-yu/`：給 AI 使用的技能說明。
- `qi-zheng-si-yu/knowledge/`：原文卡片。
- `qi-zheng-si-yu/index/`：查詢索引。
- `qi-zheng-si-yu/references/`：術語、書籍與盤面欄位說明。
- `qi-zheng-si-yu/scripts/`：查詢卡片的程式。
