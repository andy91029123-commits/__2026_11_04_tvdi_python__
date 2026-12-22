# 子任務規格：集成學習 Streamlit 互動實作

## 目標

建立結構化、模組化的「集成學習（Ensemble Learning）」核心程式模組、單元測試與符合 Streamlit 最新最佳實踐的繁體中文互動教學應用程式，讓學生透過視覺化實驗與即時操作，直觀理解集成學習的原理、各演算法差異與投票決策過程。

## 範圍

### 包含

- `2026_12_22_早上/ensemble_models.py`：核心資料載入、模型訓練、評估、單筆投票預測、PCA 2D 決策邊界與群眾智慧模擬模組。
- `2026_12_22_早上/test_ensemble_models.py`：針對核心模組的 `unittest` 單元測試。
- `2026_12_22_早上/app.py`：繁體中文 Streamlit 互動教學應用程式。

### 不包含

- 教學 Markdown 文件與 Jupyter Notebook（由另一子任務負責）。
- 外部資料庫連線或需要連網下載的資料集。
- 修改與本次需求無關的既有目錄或課堂練習檔案。

## 需求

### 1. 核心模組 `2026_12_22_早上/ensemble_models.py`

1. 具備完整 Python 型別標註與清楚的文件字串（Docstrings）。
2. 支援 3 個 scikit-learn 經典資料集：
   - `iris`（鳶尾花分類）
   - `wine`（葡萄酒分類）
   - `breast_cancer`（威斯康辛乳癌診斷）
   - 提供資料集簡介、中文顯示名稱、特徵 DataFrame、目標陣列與類別名稱。
3. 提供基準模型與 6 種集成模型：
   - 基準模型：`Decision Tree`（單一決策樹）
   - 集成模型：`Bagging`、`Random Forest`、`AdaBoost`、`Gradient Boosting`、`Voting (Soft)`、`Stacking`
4. 支援可調超參數：`test_size`、`n_estimators`、`max_depth`、`learning_rate`、`random_state`。
5. 評估結果需回傳結構化資料，包含：
   - Train Accuracy、Test Accuracy、Macro F1、5-fold CV Mean/Std
   - 混淆矩陣（Confusion Matrix）
   - 特徵重要性（針對支援 `feature_importances_` 的樹模型）
   - PCA 2D 投影的訓練／測試資料點與決策邊界網格資料（用於視覺化比較單一決策樹與選定集成模型的邊界平滑度與差異）
6. 提供單一樣本投票預測函式：回傳各基學習器（Base Learners）的個別預測類別與機率，以及集成模型的最終預測與機率。
7. 提供群眾智慧模擬函式：使用二項分布（`scipy.stats` 或 `math.comb`）計算 `N` 個獨立且單一準確率為 `p` 的分類器進行多數決時之準確率。

### 2. 單元測試 `2026_12_22_早上/test_ensemble_models.py`

1. 使用標準函式庫 `unittest` 撰寫。
2. 覆蓋以下測試案例：
   - 三個經典資料集皆可正確載入，形狀、類別名稱與簡介完整。
   - 所有 7 個模型（1 基準 + 6 集成）皆可正常訓練與評估，指標在合理範圍內（Test Accuracy > 0.75）。
   - 單一樣本投票預測結果格式正確，包含所有基學習器預測與最終集成結果，機率加總接近 1.0。
   - PCA 2D 決策邊界網格資料形狀一致且無 NaN。
   - 群眾智慧模擬數值正確（例如 `p=0.5` 時結果接近 `0.5`，`p=0.7` 且 `N` 增加時準確率單調遞增趨近 `1.0`）。

### 3. Streamlit 應用程式 `2026_12_22_早上/app.py`

1. 嚴格遵守 `developing-with-streamlit`（Streamlit 1.67.0）規範：
   - **禁止使用已棄用的 `use_container_width`**，一律改用 `width="stretch"` 或 `width="content"`（若使用預設即滿版的 dataframe/chart 亦可省略）。
   - 使用 Material Symbols 圖示（`:material/icon_name:`），避免濫用 emoji。
   - 不注入自訂 CSS（`<style>`），維持原生簡潔設計。
   - 所有圖表（`st.altair_chart`、`st.bar_chart`、`st.line_chart`、`st.mermaid_chart` 等）與 `st.dataframe` 皆提供簡短且有意義的 keyword-only `alt=` 參數。
   - 使用 `@st.cache_data` 快取資料集載入、模型訓練評估與 2D 決策邊界運算。
   - KPI 卡片使用 `st.metric(..., border=True, height="stretch")`。
   - 優先使用 Altair（`st.altair_chart`）繪製互動圖表，保持全站圖表風格一致。
   - 使用 `st.segmented_control` 切換 4 個教學頁面（避免隱藏分頁在每次 rerun 都執行昂貴運算）：
     1. **概念導覽**：核心原理說明、集成策略 Mermaid 架構圖（`st.mermaid_chart`）、方法比較表，以及互動式「群眾智慧模擬器」（滑桿調整 `p` 與最大模型數 `N`，即時呈現多數決準確率曲線與 KPI）。
     2. **資料集探索**：切換 Iris / Wine / Breast Cancer，顯示樣本數／特徵數／類別數 KPI 卡片、類別分布長條圖（Altair）、資料預覽表格與特徵說明。
     3. **模型實驗室**：調整 `test_size`、`n_estimators`、`max_depth`、`learning_rate`，比較單一決策樹與 6 種集成模型：
        - KPI 摘要卡片（單一決策樹準確率、最佳集成模型與準確率提升幅度）
        - Train vs Test Accuracy / 5-fold CV 分數比較圖（Altair）
        - 特徵重要性長條圖（Altair）
        - 選定模型的混淆矩陣熱力圖（Altair）
        - PCA 2D 決策邊界對比圖（單一決策樹 vs 選定集成模型）
     4. **互動投票預測**：讓學生挑選一筆測試樣本或微調關鍵特徵滑桿，清楚呈現每個個別模型的投票結果與信心機率，以及集成模型最終決策。

## 驗收案例

- `TC-01`：執行 `uv run python -m unittest discover -s 2026_12_22_早上 -p "test_*.py" -v` 全部測試通過。
- `TC-02`：程式碼靜態檢查確認 `2026_12_22_早上/app.py` 不含 `use_container_width`、不含 `<style>` CSS 注入、使用 `@st.cache_data`、`st.segmented_control` 與 keyword-only `alt=`。
- `TC-03`：透過 Streamlit Agent API 啟動 `2026_12_22_早上/app.py`（`--server.headless=true --server.enableAgentApi=true`），首頁載入 `status == "ready"`，並切換全部 4 個頁面模式皆無 `exception`，且 console 輸出無 deprecation warnings 或 tracebacks。
- `TC-04`：所有交付檔案位於 `2026_12_22_早上/`，且未修改無關既有檔案。

## 驗收標準

1. `ensemble_models.py` 模組職責清晰、型別標註完整，且 `test_ensemble_models.py` 單元測試全數通過。
2. `app.py` 遵守 Streamlit 1.67.0 最佳實踐（無棄用參數、無 CSS 注入、含 `alt=` 與快取）。
3. 透過實際 Streamlit 執行環境驗證，4 個教學頁面皆能正常載入與互動且零錯誤。
4. 介面文案為繁體中文，能讓學生直觀比較單一模型與集成模型的效果與投票機制。
