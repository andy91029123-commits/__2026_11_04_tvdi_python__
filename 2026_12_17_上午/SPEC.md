# 規格書 (SPEC.md)：機器學習優化算法（Optimization Algorithms）

## 1. 專案概述
- **目標目錄**：`2026_12_17_上午/`
- **產出檔案**：
  1. `2026_12_17_上午/優化算法說明.md`（完整教學講義）
  2. `2026_12_17_上午/optimization_algorithms.ipynb`（可執行的 Python 教學實作 Notebook）
- **目標受眾**：Python 機器學習初學者～進階者
- **撰寫風格**：繁體中文教學口吻，結構清晰，搭配比較表格、ASCII 流程／示意圖、核心心法提示、數學直覺與常見陷阱。
- **執行環境**：使用專案 `uv` 虛擬環境（`uv run`），搭配 `numpy`、`matplotlib`、`scikit-learn`（僅使用本機內建資料集或合成資料，無須聯網下載）。

---

## 2. 功能與內容規格

### 2.1 講義規格：`優化算法說明.md`
需包含以下章節與內容：
1. **標頭與學習目標**
   - 適用對象、搭配套件、撰寫日期（2026-12-17）。
   - 條列式學習目標（6～8 項）。
2. **第 1 章：為什麼機器學習需要優化算法？**
   - 損失函數（Loss Function）與參數更新的核心概念：尋找使損失最小化的模型參數 $\theta^*$。
   - 解析解（Closed-form Solution，如 Normal Equation）vs 數值優化（Iterative Optimization）的差異與適用時機。
   - 凸優化（Convex）與非凸優化（Non-convex：局部極小值 Local Minima、鞍點 Saddle Point、高原 Plateau）直覺。
3. **第 2 章：梯度下降法家族（Gradient Descent Family）**
   - 梯度（Gradient）的幾何意義：函數上升最快的方向，因此沿負梯度方向 $-\nabla L(\theta)$ 更新。
   - **Batch Gradient Descent (BGD)**：每次使用全部資料計算梯度。
   - **Stochastic Gradient Descent (SGD)**：每次隨機取 1 筆資料更新。
   - **Mini-batch Gradient Descent**：折衷方案（如 batch size = 32, 64, 128），兼顧向量化效率與收斂穩定度。
   - 三者優缺點與收斂特性比較表。
4. **第 3 章：學習率（Learning Rate）與動量（Momentum）**
   - 學習率 $\eta$ 的影響：過小（收斂緩慢）、適中、過大（震盪或發散）。
   - 病態曲率（Ravine / Ill-conditioned）問題：為何純 SGD 在峽谷地形會左右震盪。
   - **Momentum（動量法）** 與 **Nesterov Accelerated Gradient (NAG)**：引入速度項 $v_t$ 抑制震盪並加速通過平坦區。
5. **第 4 章：自適應學習率優化器（Adaptive Learning Rate Optimizers）**
   - **AdaGrad**：累積梯度平方，適合稀疏特徵，但學習率會單調遞減至趨近於零。
   - **RMSProp**：使用指數移動平均（EMA）改善 AdaGrad 學習率過早衰減問題。
   - **Adam (Adaptive Moment Estimation)**：結合 Momentum（一階動量 $m_t$）與 RMSProp（二階動量 $v_t$）並加入偏差修正（Bias Correction），目前深度學習預設首選。
   - **AdamW**：修正 Adam 與 L2 正則化耦合問題（Decoupled Weight Decay）。
   - 各優化器核心公式與特性總整理比較表。
6. **第 5 章：學習率排程（Learning Rate Schedulers）與實務技巧**
   - Step Decay、Exponential Decay、Cosine Annealing、Warmup 概念。
   - 實務選擇心法與常見陷阱（未做特徵縮放導致梯度不平衡、學習率未配合 Batch Size 調整、梯度爆炸/消失與 Gradient Clipping）。
7. **第 6 章：總結與優化器選用檢查清單**
   - 實務選型決策樹／檢查表。

### 2.2 實作檔規格：`optimization_algorithms.ipynb`
- **資料來源**：使用 `numpy` 數學測試函數（如二次碗型函數、病態橢圓峽谷函數、Rosenbrock 函數或雙峰非凸函數）及 `scikit-learn` 內建資料集（如 `make_regression` / `load_diabetes` / `load_breast_cancer`），完全無須聯網。
- **結構與儲存格要求**：
  - 每個主要實驗前均有清晰的 **Markdown 說明儲存格**（實驗目的、數學背景、觀察重點）。
  - 程式碼註解與 `print` 輸出皆使用繁體中文。
  - **必須實際執行所有儲存格**（保留執行後的輸出與圖表），且不得有任何 Error / Exception。
- **必備實作單元**：
  1. **環境設定與中文字體處理**：匯入 `numpy`、`matplotlib`、`scikit-learn`，固定隨機種子 `np.random.seed(42)`，設定 matplotlib 繁體中文字體（如 `Arial Unicode MS` / `PingFang TC` / `Heiti TC`）與 `axes.unicode_minus = False`。
  2. **實驗一：梯度下降直覺與學習率影響**：以 1D/2D 二次函數示範 $\eta$ 過小、適中、過大（發散/震盪）的更新軌跡與收斂曲線視覺化。
  3. **實驗二：BGD vs SGD vs Mini-batch GD 比較**：以線性迴歸（MSE Loss）為例，比較三種梯度下降變體在參數軌跡（等高線圖）與 Loss 下降速度／震盪程度的差異。
  4. **實驗三：優化器大比拚（SGD vs Momentum vs RMSProp vs Adam）**：使用純 NumPy 實作上述四種優化器，在病態曲率峽谷函數（如 $f(x, y) = 0.1 x^2 + 2 y^2$ 或 Rosenbrock 函數）上進行最佳化，繪製 2D 等高線軌跡比較圖與 Loss 收斂曲線（對數座標）。
  5. **實驗四：學習率排程（LR Scheduler）示範**：比較固定學習率與 Step Decay / Cosine Annealing 的學習率變化曲線及對收斂穩定度的影響。
  6. **實驗五：實戰應用 — 特徵縮放（Feature Scaling）對梯度下降的影響**：使用 `scikit-learn` 內建資料集（或合成不同尺度特徵），比較未縮放 vs `StandardScaler` 縮放後梯度下降的收斂速度與穩定性，並展示與 `SGDRegressor` / `SGDClassifier` 整合的實務流程。

---

## 3. 驗收標準
1. `2026_12_17_上午/優化算法說明.md` 內容完整、邏輯連貫、繁體中文通順，無錯別字或未完成佔位符。
2. `2026_12_17_上午/optimization_algorithms.ipynb` 可透過 `uv run jupyter nbconvert --to notebook --execute --inplace 2026_12_17_上午/optimization_algorithms.ipynb` 完整執行無錯誤，所有儲存格皆有執行結果與圖表輸出。
3. 講義與實作內容相互呼應，且完全無網路依賴。
