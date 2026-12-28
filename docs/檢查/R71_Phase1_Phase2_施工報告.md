# 第 71 輪施工報告

基準為本機 da48d1ba 加先前已暫存的第 66–70 輪整盤與查證工作。讀取私人交接第 70、71 輪文件，沿用第 70 輪四時、格局、神煞與前置查證流程。封存題、正式卡片與索引均未改動。本輪工程測試無法衡量真人判讀的改善幅度。

## 變更與限制

- scripts/twelve_step_coverage_gate.py、chart_fact_faithfulness_gate.py、chart_lookup.py 提供 --plan 的具名查核欄位與兩道交付檢查。已知欄位漏寫、衝突或寫未核均擋下。後者辨認明示星宮、星宿、命身主、限年，要求三層標題與正反救應。獨立 CLI 失敗回傳 1。結構檢查採格式與關鍵詞，無法判斷所有自由文句或理由是否合理，須配合既有引文與人工複核。年標採各試算共同支持的交宮區間，個別情境分歧保留附表。
- scripts/search.py 補齊八種轉折提示，移除四行二次裁切，沿用同段每側最多三行與頁題邊界。既有交付核對碼要求記錄轉折處置。長距離條件仍須讀原段。合成盤直接查連寫詞時兩組皆空，改分查「辰宮 行限」「木星 行限」各得三張候選，只供再核。
- scripts/timeline_calc.py 原創 Python，標準庫離線計算。A 訣與御定調換權、貴、印，正魁另查。小限以命宮起或依中氣分支，月限分生月與正月。度數童限以月計，未選取整方式時列原始月數試算。飛宮獨立列十五歲，早交截斷、晚交守命。洞微先列 100.5 年名義宮表與 67 歲分界，再依實算童限列交宮表。飛限每宮重新起算，末年註明長度。太歲四動與相對限宮力分分開，伏段僅採明標，雙刃不直接定事。缺基數比較 10、9、11，缺度制比較兩宮幅，缺宮內度或出生年列缺項。未換算節氣交界、實宿幅、真實交宮日期或其他大限體系。度差示例按每年 365.25 日，歲月日表示按每月 30 日。
- NOTICE 與 qi-zheng-si-yu/data/ 四份 GoodStar 原表。化曜與年數讀 huayao.json、limits.json，life-degree-ruler.json、shoushi-mansions.json 只留作對照，不替使用者選宿制。未移植外部演算法。SKILL.md 與 references/chart-input.md 更新交付指引。
- [卡號對齊表](R71_古籍六大規則卡號對齊表.md) 在同書頁段比對規格片段並回查 knowledge 檔案與起行，29/34 列至少定位一處（85.3%）。五列未定位，總目與局部命中不得當作整段已核。

## 測試紀錄

從倉庫根目錄，使用已安裝 OpenCC、pytest 的 Python 環境，僅指定下列檔案。

```sh
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q -p no:cacheprovider tests/test_r71_timeline_and_gates.py tools/test_chart_lookup.py tools/test_chart_plan.py tools/test_chart_crosscheck.py tools/test_round66.py tools/test_round67.py tools/test_round70.py
```

實測 84 passed, 27 subtests passed。新增 31 項，既有 53 項。六組例題皆通過，包括甲年兩訣、五月戌至四月亥、13 年 8 月與 0.8049、29 年 4 月 24 日對 1 日、申限第 3 年沖吊伏段、果老酉宮修正 12 度與琴堂午宮。另測命令列負例、跨層星位、轉折、年標和分查候選。
