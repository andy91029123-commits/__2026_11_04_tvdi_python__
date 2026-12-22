
# 黃金、WTI 原油與美元兌新台幣匯率之機器學習分析專題

## 一、專題介紹

本專題主要探討黃金價格、WTI 原油價格與美元兌新台幣匯率之間的關係，並運用機器學習方法分析歷史資料，建立黃金價格預測模型。

本研究採用監督式學習（Supervised Learning），比較線性迴歸（Linear Regression）、隨機森林（Random Forest）及基準模型（Baseline）的預測表現。

- **製作人：** 胡曜麟
- **專題人數：** 1 人
- **研究期間：** 2000 年 1 月至 2025 年 12 月
- **資料頻率：** 每月資料
- **預測目標：** 下一個月的黃金價格

## 二、研究目的

1. 分析黃金、WTI 原油及美元兌新台幣匯率的歷史變化。
2. 探討三項變數之間的價格與報酬率相關性。
3. 建立黃金價格機器學習預測模型。
4. 比較不同模型的預測誤差與效能。
5. 評估機器學習應用於黃金價格預測的可行性。

## 三、資料來源

本專題使用以下兩個資料來源平台：

### 1. 世界銀行（World Bank）

提供黃金與 WTI 原油的歷史月資料。

- 黃金價格（Gold Price）
- WTI 原油價格（WTI Crude Oil Price）

資料網址：
https://thedocs.worldbank.org/en/doc/74e8be41ceb20fa0da750cda2f6b9e4e-0050012026/world-bank-commodities-price-data-the-pink-sheet

### 2. 聯邦準備銀行聖路易分行資料庫（FRED）

使用美元兌新台幣匯率資料（EXTAUS）。

- 美元兌新台幣匯率（TWD per USD）

資料網址：
https://fred.stlouisfed.org/series/EXTAUS

## 四、使用技術與工具

- Python 3.12
- Pandas：資料整理與處理
- NumPy：數值運算
- Matplotlib：資料視覺化
- Scikit-learn：機器學習模型
- Joblib：模型儲存與載入

## 五、機器學習方法

本專題使用以下模型進行比較：

1. 基準模型（Baseline）
2. 線性迴歸（Linear Regression）
3. 隨機森林（Random Forest）

模型評估指標：

- 平均絕對誤差（MAE）
- 均方根誤差（RMSE）
- 決定係數（R²）

## 六、專案資料夾結構

```text
Gold_Oil_ML_Project/
│
├── data/                       # 原始資料與整合資料
├── models/                     # 訓練完成的模型
├── notebooks/                  # Jupyter Notebook
├── outputs/                    # 分析結果與圖表
│
├── correlation_analysis.py     # 相關性分析
├── evaluate_models.py          # 模型評估
├── plot_prices.py              # 歷史價格繪圖
├── prepare_dataset.py          # 資料前處理
├── run_analysis.py             # 分析流程執行程式
├── train_models.py             # 模型訓練
│
├── .gitignore
├── README.md
└── requirements.txt
```

## 七、模型評估結果

目前測試資料的模型比較結果如下：

| 模型 | MAE | RMSE | R² |
|---|---:|---:|---:|
| 基準模型 | 65.952 | 98.140 | 0.978 |
| 線性迴歸 | 59.996 | 85.989 | 0.983 |
| 隨機森林 | 470.907 | 789.163 | -0.430 |

註：MAE 與 RMSE 的單位為美元／金衡盎司。R² 為決定係數，並非預測準確率百分比。

目前結果顯示，線性迴歸模型在本次測試資料中的整體表現優於另外兩種模型，但相較於基準模型的改善幅度有限。

## 八、分析成果

目前專題已完成以下分析：

1. 黃金、WTI 原油及美元兌新台幣匯率歷史曲線圖。
2. 價格相關性熱力圖。
3. 報酬率相關性熱力圖。
4. 模型效能比較。
5. 年度預測誤差比較。

相關圖表及分析結果存放於 `outputs/` 資料夾。

## 九、執行環境

建議使用 Python 3.12。

建立虛擬環境：

```bash
python -m venv .venv
```

Windows PowerShell 啟動環境：

```powershell
.\.venv\Scripts\Activate.ps1
```

安裝所需套件：

```bash
pip install -r requirements.txt
```

## 十、研究限制與未來發展

1. 黃金價格會受到國際經濟、利率、地緣政治等因素影響。
2. 歷史資料中的相關性不代表變數之間具有因果關係。
3. 機器學習模型的預測結果不代表未來實際價格。
4. 未來可增加更多經濟指標，改善模型的分析能力。
5. 後續規劃增加下一個月黃金價格預測操作功能。