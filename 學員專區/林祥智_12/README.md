# 台股 AI 多空預測專題（林祥智_12）

本專案為一個以 **Streamlit** 建立的台股趨勢預測儀表板，結合 **Yahoo Finance** 技術面資料與 **FinMind** 三大法人籌碼資料，透過機器學習模型預測未來 N 個交易日的股價方向（大漲 / 盤整 / 大跌），並提供回測結果與圖表視覺化。

## 專案位置

- 主要程式與設定：`專案/`
- 本說明文件：`README.md`

## 專案結構

```text
林祥智_12/
├─ README.md                  # 本說明文件
└─ 專案/
   ├─ app.py                  # Streamlit 主程式（資料處理、特徵工程、模型訓練/預測、UI）
   ├─ pyproject.toml          # 專案與依賴設定（使用 uv）
   ├─ uv.lock                 # 依賴鎖定檔
   ├─ .python-version         # Python 版本（3.12）
   ├─ .gitignore
   ├─ README.md               # 原始簡短執行說明
   ├─ 11王裕凱.pptx            # 專題簡報檔
   └─ data_cache/             # 本地 CSV 快取（原始資料快取）
      ├─ stock_info.csv
      ├─ *_price.csv / *.meta.json
      └─ *_institutional.csv / *.meta.json
```

## 執行方式

在 `專案/` 目錄下執行（建議使用 `uv`）：

```bash
uv run streamlit run app.py
```

> 需先安裝 [uv](https://docs.astral.sh/uv/) 與可用的 Python 3.12 環境。`uv run` 會依 `pyproject.toml` / `uv.lock` 準備依賴後啟動。

## 主要功能

- **股票輸入與辨識**：輸入台股代碼（數字即可），自動透過 FinMind 股票基本資料辨識股票名稱與市場（上市/上櫃），並對應 Yahoo Finance 代碼（`.TW` / `.TWO`）。
- **資料來源**
  - Yahoo Finance（`yfinance`）：個股與大盤（`^TWII`）日 K 價量資料（含還原價格）。
  - FinMind（`FinMind.data.DataLoader`）：台股基本資料、三大法人買賣超資料。
- **本地 CSV 快取（`data_cache/`）**
  - 快取原始資料（股價、大盤、法人、股票基本資料），非特徵結果；調整預測天數/門檻/模型不需重下載。
  - 僅補抓缺少或需重疊更新的區間（股價尾端重疊 10 天、法人 14 天），並以 `.meta.json` 記錄涵蓋範圍與檢查時間，避免短時間重複請求。
  - 盤中/收盤定版、歷史除息還原等情境有對應的重抓策略；側邊欄可按「強制更新資料」立即重抓。
- **特徵工程（精簡 12 個特徵）**
  - 報酬/動能：`Return_3d`、`Return_5d`
  - 均線乖離：`BIAS_5`、`BIAS_20`
  - 技術指標：`RSI_14`、`MACD_Hist`
  - 量價/波動：`Vol_Ratio`、`ATR_Ratio_14`、`Close_Position`
  - 籌碼/大盤：`Foreign_Ratio_5d`、`Trust_Ratio_5d`、`Market_Return_5d`
- **標籤定義（未來 N 日報酬）**
  - 大漲（0）：未來報酬 > 門檻
  - 盤整（1）：介於 ±門檻之間
  - 大跌（2）：未來報酬 < -門檻
- **模型與訓練**
  - 可選：`Ensemble (三模型平均)`（預設）、`LightGBM`、`XGBoost`、`Random Forest`
  - Ensemble 以三個模型的預測機率平均作為結果。
  - 支援類別平衡（class weight / sample weight）以降低「偏向預測盤整」的情況。
  - 訓練/測試切分保留 gap（避免標籤吃到測試期價格）；可選擇評估後用全部乾淨資料重訓再做「明日/未來」預測。
- **評估與展示**
  - 顯示測試集準確率、分類報告、混淆矩陣。
  - 顯示特徵重要性。
  - 顯示最近資料的 AI 判斷與信心度，以及最新一筆資料對未來 N 日的預測機率。
  - 提供回測/走勢等 Plotly 互動圖表。
- **資料品質提醒**
  - 當大盤資料全為 0、法人資料疑似缺漏或最新一日法人全為 0 時，會在畫面顯示警告（僅提醒，不靜默改動模型邏輯）。

## 側邊欄可調參數

- 強制更新資料
- 股票代碼（預設：`2324`）
- 歷史資料年數（1~10 年，預設 6 年）
- 預測未來幾天表現（1~20，預設 5）
- 漲跌幅門檻（1.0%~10.0%，預設 2.5%）
- 訓練比例（0.6~0.9，預設 0.8）
- 模型選擇（預設 Ensemble）
- 類別平衡（預設開啟）
- 評估後用全部資料重訓（預設開啟）
- 買進最低信心門檻（30%~70%，預設 45%）

## 依賴套件（節錄）

主要依賴見 `專案/pyproject.toml`，包含：

- `streamlit`、`plotly`
- `pandas`、`numpy`
- `yfinance`、`FinMind`
- `scikit-learn`、`lightgbm`、`xgboost`
- `matplotlib`、`seaborn`、`tqdm`

## 注意事項

- 本專案為課程/專題用途，預測結果僅供研究與展示，**不構成投資建議**。
- 資料來自外部 API（Yahoo Finance / FinMind），可能受網路、來源端更新延遲或缺資料影響；畫面上的資料品質警告需留意。
- `data_cache/` 內的 CSV/JSON 為本地快取，可刪除後重新下載（或使用側邊欄「強制更新資料」）。
- 首次執行或更換股票/拉長歷史區間時，可能需要較久的下載時間。
