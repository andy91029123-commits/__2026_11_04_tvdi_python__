# 操作方式

**要執行的檔案是 `app.py`**（Streamlit 網頁）。

[← 回到專案說明](../README.md)

## 環境需求

- Python 3.12
- 使用 uv 管理虛擬環境

## 執行步驟

**1. 進入 `實作` 資料夾**

在 VS Code 的終端機，從課程專案的最外層執行：

```bash
cd 學員專區/吳婉琪_04/專案/實作
```

**2. 啟動網頁**

```bash
uv run streamlit run app.py
```

需要的套件（streamlit、pandas、scikit-learn、matplotlib）已經寫在課程專案的 `pyproject.toml`，不用另外安裝。

瀏覽器會開啟 <http://localhost:8501>。

**3. 結束**

Streamlit 是網頁伺服器，執行後會一直跑，在終端機按 `Ctrl + C` 停止。

## 網頁操作

| 區塊 | 怎麼用 |
|---|---|
| 查詢預測單價 | 選擇月份，看預測單價、實際單價和誤差；最上面是最新一期預測 |
| 每月實際與預測 | 拉動開始年份、選擇模型，比較預測和實際單價的走勢 |
| 試算 | 拉動期貨、運費、合理價缺口、匯率，看預測單價怎麼變（What-if 分析） |
| 查看模型評估 | 比較四個模型的 R²、MSE、RMSE |

## 程式架構

介面和模型分成兩個檔案：

```
咖啡進口量_每月_2003-2026.csv
        ↓ 讀取資料、計算特徵
模型訓練.py ── joblib.dump ──→ 模型.pkl
        ↓ import                  ↓ joblib.load
app.py（Streamlit 網頁）
```

- **`模型訓練.py` 負責模型**：讀取資料、計算特徵、`train_test_split` 分割資料、訓練四個模型、評估，最後用 `joblib.dump` 存成 `模型.pkl`。
- **`app.py` 負責介面**：用 `joblib.load` 載入模型後直接預測。模型訓練一次就存起來，打開網頁時不用重新訓練。
- **兩個檔案用模組連接**：`app.py` 用 `from 模型訓練 import 特徵, 讀取資料, 資料夾` 共用同一套特徵計算。訓練的程式寫在 `if __name__ == "__main__":` 底下，所以被 import 時不會重新訓練。

## 重新訓練模型（選用）

已經附上訓練好的 `模型.pkl`，平常不用執行。資料更新時才需要重新訓練：

```bash
uv run --with xgboost python 模型訓練.py
```

`--with xgboost` 是只在這次執行時加裝 XGBoost，不會改到課程專案的 `pyproject.toml`。

執行後會印出離群值、四個模型的分數，並更新 `模型.pkl`。資料分割固定 `random_state=42`，每次切法相同，才能公平比較模型。

## 檔案說明

| 檔案 | 用途 |
|---|---|
| `app.py` | Streamlit 網頁（要執行的檔案） |
| `模型訓練.py` | 特徵計算、訓練與評估四個模型 |
| `模型.pkl` | 訓練好的模型與評估結果 |
| `咖啡進口量_每月_2003-2026.csv` | 資料集 |
| `requirements.txt` | 部署到 Streamlit Cloud 用的套件與版本 |
| `packages.txt` | 部署到 Streamlit Cloud 用的中文字型 |
| `.streamlit/config.toml` | 網頁配色 |
| `啟動查詢頁面.bat` | Windows 啟動檔（套件要先裝在電腦的 Python） |
