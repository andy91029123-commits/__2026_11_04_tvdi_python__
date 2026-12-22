# 實作計畫 (PLAN.md)：機器學習優化算法講義與實作

## 階段一：環境確認與架構規劃
- [x] **P1.1** 確認 `2026_12_17_上午` 目錄與 `uv` 環境可用套件（`numpy`, `matplotlib`, `scikit-learn`, `jupyter`/`nbconvert`）
- [x] **P1.2** 依 `SPEC.md` 規劃講義章節與 Notebook 五大實驗的對應結構

## 階段二：撰寫教學講義 (`優化算法說明.md`)
- [x] **P2.1** 撰寫標頭、學習目標與第 1 章（為什麼需要優化算法、凸與非凸優化直覺）
- [x] **P2.2** 撰寫第 2 章（梯度下降法家族：BGD、SGD、Mini-batch GD 與比較表）
- [x] **P2.3** 撰寫第 3 章（學習率影響、病態曲率問題與 Momentum / NAG）
- [x] **P2.4** 撰寫第 4 章（自適應優化器：AdaGrad、RMSProp、Adam、AdamW 與公式比較表）
- [x] **P2.5** 撰寫第 5～6 章（學習率排程、常見陷阱與優化器選用檢查清單）

## 階段三：建立並執行實作 Notebook (`optimization_algorithms.ipynb`)
- [x] **P3.1** 建立 Notebook 結構與環境設定（含繁體中文字體與 `random_state`）
- [x] **P3.2** 實作實驗一：梯度下降直覺與學習率（過小、適中、過大）視覺化
- [x] **P3.3** 實作實驗二：BGD vs SGD vs Mini-batch GD 等高線軌跡與 Loss 曲線比較
- [x] **P3.4** 實作實驗三：純 NumPy 實作 SGD、Momentum、RMSProp、Adam 於病態峽谷函數之軌跡對比
- [x] **P3.5** 實作實驗四：學習率排程（Step Decay vs Cosine Annealing）視覺化與效果比較
- [x] **P3.6** 實作實驗五：特徵縮放對梯度下降收斂的影響及 `scikit-learn` 實戰範例
- [x] **P3.7** 使用 `uv run jupyter nbconvert --to notebook --execute --inplace` 執行整個 Notebook 並確認無錯誤且保留所有輸出與圖表

## 階段四：驗收與定稿
- [x] **P4.1** Supervisor 檢查講義與 Notebook 品質並進行評分（第 1 次驗收評分：97 / 100，通過驗收）
- [x] **P4.2** 依驗收結果更新 `PLAN.md` 與 `TASKS.md` 狀態
