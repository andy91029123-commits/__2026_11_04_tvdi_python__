# 子任務規格：集成學習教學文件與範例筆記本

## 目標

為機器學習初學者建立容易理解、結構清晰的「集成學習（Ensemble Learning）」繁體中文教學 Markdown 文件與可完整執行的 Jupyter Notebook 範例筆記本，搭配經典資料集與視覺化圖表，幫助學生建立直覺與實作能力。

## 範圍

### 包含

- `2026_12_22_早上/ensemble_learning_guide.md`：面向學生的繁體中文集成學習完整教學文件。
- `2026_12_22_早上/ensemble_learning_tutorial.ipynb`：可完整執行的繁體中文教學 Jupyter Notebook（nbformat v4）。
- 使用 scikit-learn 內建經典資料集（離線即可執行）：**Iris（鳶尾花）**、**Wine（葡萄酒分類）**、**Breast Cancer（威斯康辛乳癌診斷）**。

### 不包含

- Streamlit 互動網頁介面（由另一子任務負責）。
- 需要連網下載或額外安裝大型套件的外部資料集。
- 修改與本次需求無關的既有目錄或課堂練習檔案。

## 需求

### 1. 教學文件 `2026_12_22_早上/ensemble_learning_guide.md`

1. 使用繁體中文，語氣親切、循序漸進，適合學生自學與課堂導讀。
2. 必須涵蓋以下章節內容：
   - **核心概念與生活化比喻**：以「三個臭皮匠勝過一個諸葛亮」／群眾智慧切入，並用直覺方式介紹 Condorcet 陪審團定理。
   - **偏差與變異權衡（Bias-Variance Tradeoff）**：說明為什麼單一模型容易欠擬合或過擬合，以及集成學習如何降低誤差。
   - **三大主流策略詳解與 Mermaid 流程圖**：
     - **Bagging（裝袋法）與 Random Forest（隨機森林）**：Bootstrap 抽樣、特徵隨機性、降低 Variance。
     - **Boosting（提升法）：AdaBoost 與 Gradient Boosting**：序列學習、錯誤加權／殘差擬合、降低 Bias。
     - **Voting（投票法：Hard vs Soft）與 Stacking（堆疊法）**：結合異質模型與 Meta-learner 概念。
   - **方法比較表**：以 Markdown 表格比較各方法的訓練方式、對偏差/變異影響、抗過擬合能力、適用情境與優缺點。
   - **經典範例資料集介紹**：介紹 Iris、Wine、Breast Cancer 三個 scikit-learn 內建資料集（樣本數、特徵數、類別數、教學亮點）。
   - **常見迷思與學生自我測驗**：提供 4 題繁體中文選擇題，並附上解答與解析。
   - **延伸實作使用指南**：說明如何執行 Notebook 以及啟動 Streamlit 互動實驗室（`uv run streamlit run 2026_12_22_早上/app.py`）。

### 2. 教學筆記本 `2026_12_22_早上/ensemble_learning_tutorial.ipynb`

1. 採用合法的 nbformat v4 JSON 格式，交錯排列清晰的繁體中文 Markdown 說明 Cell 與可執行 Python 程式碼 Cell。
2. 必須包含以下實驗步驟：
   - **Step 1：載入經典資料集與資料探索**（以 Wine 與 Breast Cancer 為主，顯示資料形狀、類別分布與前幾筆資料）。
   - **Step 2：單一決策樹基準模型與過擬合觀察**（比較不同 `max_depth` 下 Train vs Test Accuracy）。
   - **Step 3：群眾智慧數學模擬**（以二項分布計算並繪製單一模型準確率 `p` 與投票人數 `N` 的多數決準確率曲線）。
   - **Step 4：Bagging 與 Random Forest 實作與表現對比**。
   - **Step 5：AdaBoost 與 Gradient Boosting 實作與表現對比**。
   - **Step 6：VotingClassifier（Hard vs Soft）與 StackingClassifier 實作**。
   - **Step 7：總結比較表與視覺化**（包含 5-fold 交叉驗證分數比較圖、特徵重要性長條圖、混淆矩陣視覺化）。
3. 圖表標籤需避免中文字型缺字亂碼（優先使用 `mplfonts` 設定中文字型，或於圖表座標/圖例採用清楚英文搭配繁體中文 Markdown 說明）。

## 驗收案例

- `TC-01`：`2026_12_22_早上/ensemble_learning_guide.md` 存在且可讀，包含核心概念、Bias-Variance、三大策略 Mermaid 流程圖、方法比較表、三個經典資料集介紹、4 題自我測驗含解答、以及延伸實作指南。
- `TC-02`：`2026_12_22_早上/ensemble_learning_tutorial.ipynb` 存在且符合 nbformat v4 結構，包含 Step 1 至 Step 7 完整的 Markdown 與程式碼 Cell。
- `TC-03`：執行 `uv run jupyter nbconvert --to notebook --execute --inplace 2026_12_22_早上/ensemble_learning_tutorial.ipynb` 可零錯誤完成，所有程式碼 Cell 皆產生輸出。
- `TC-04`：所有交付檔案位於 `2026_12_22_早上/`，且未修改無關既有檔案。

## 驗收標準

1. `ensemble_learning_guide.md` 內容完整、繁體中文清晰易懂、無語法錯誤（含 Mermaid 圖表與 Markdown 表格）。
2. `ensemble_learning_tutorial.ipynb` 透過 `uv run jupyter nbconvert --to notebook --execute --inplace 2026_12_22_早上/ensemble_learning_tutorial.ipynb` 可零錯誤完整執行並保留執行結果。
3. 所有資料集皆使用 scikit-learn 內建資料，無需網路即可重現。
4. 說明文件與筆記本皆能幫助學生清楚理解單一模型與 Bagging、Boosting、Voting、Stacking 的差異。
