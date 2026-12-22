# 黃金、WTI 原油與新台幣匯率－互動式儀表板

## 功能
- 日期區間篩選，圖表與資料表同步更新
- 黃金、WTI、美元兌新台幣歷史走勢
- 依篩選期間即時計算 Pearson 相關係數
- 模型 MAE 比較、年度 MAE 圖表
- 實際價格與模型預測回測圖
- 查詢、篩選及下載 CSV
- 使用 SQLite 作為本機資料庫

## 安裝位置
將 `app.py`、`setup_database.py` 放在 `Gold_Oil_ML_Project` 專題根目錄（與 `data/`、`outputs/` 同一層）。

## Windows / Mac 執行方式
在 VS Code 終端機切換至專題根目錄，啟動原本的 Python 虛擬環境，執行：

```bash
pip install -r requirements_dashboard.txt
python setup_database.py
streamlit run app.py
```

瀏覽器會開啟本機互動式儀表板。停止服務請在終端機按 `Ctrl+C`。

## 資料需求
必須保留專題原有檔案：
- `data/gold_oil_fx_monthly_2000_2025.csv`
- `outputs/model_comparison.csv`
- `outputs/model_predictions.csv`
- `outputs/yearly_error_summary.csv`
- `outputs/price_level_correlation.csv`
- `outputs/monthly_change_correlation.csv`

缺少部分 outputs CSV 時，對應區塊會顯示提醒；月資料 CSV 是必要檔案。

## 更新資料
將更新後的 CSV 放回原本路徑，再執行 `python setup_database.py` 重新匯入 SQLite，然後重新整理儀表板。

## 重要限制
這是使用既有歷史資料的本機互動式系統，不會自動連線即時黃金或原油行情，也不會自行產生新的未來預測。若要做即時行情，需另接合法且穩定的資料 API；若要顯示最新月份預測，需先確認模型輸入欄位及已儲存模型檔。
