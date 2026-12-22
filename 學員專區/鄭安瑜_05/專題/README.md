 ## 專題名稱：收容所動物領養與長期滯留分析預測 

- #### 影片說明：[youtube](https://youtu.be/UyWV3KKg_0k)

- #### 預測介面：[Steamlit](https://pet-adoption-long-stay.streamlit.app/)

- #### 使用資料：Pet_Adoption_Cleaned_Test.csv

- #### 資料來源：[奧斯汀動物中心的官方資料](https://data.austintexas.gov/Health-and-Community-Services/Austin-Animal-Center-Intakes-10-01-2013-to-05-05-2/wter-evkm/about_data)

 
---

## 1. 摘要

本專題以收容所動物「入所當下」的特徵，建立 `Adopted`（是否被領養）與 `Long_Stay`（是否長期滯留）雙目標分類模型。

| 項目 | 內容 |
|---|---|
| 資料筆數 | 154,111 筆 × 13 欄位 |
| 不重複動物 | 138,601 隻（含重複入所紀錄） |
| 使用特徵 | 9 項入所已知特徵 |
| 排除欄位 | `animal_id`、`Days_in_Shelter` |
| 最終模型 | `Adopted`：RandomForest；`Long_Stay`：RandomForest |
| 模型選擇 / 調校 | 訓練集 `GroupKFold(n_splits=3, group=animal_id)` CV ROC-AUC |
| 測試集表現 | `Adopted` ROC-AUC 0.7726、F1 0.7398；`Long_Stay` ROC-AUC 0.7938、F1 0.5239 |
| 分類閾值 | `Adopted`：0.5（預設，原始資料類別接近平衡）；`Long_Stay`：0.5359（GroupKFold OOF F1 最佳化，`[0.4, 0.6]` 區間） |
| 部署形式 | 模型 `.joblib` + `model_metadata.json` + Streamlit App |
| 執行環境 | Python 3.12、Scikit-learn 1.9.1、Pandas 3.1.2、Streamlit |

---
 
## 2.資料切分與前處理

使用 `GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=42)`，以 `animal_id` 為群組：

| 集合 | 筆數 | 不重複動物 |
|---|---|---|
| 訓練集 | 123,349 | 110,880 |
| 測試集 | 30,762 | 27,721 |

程式以 `assert` 驗證訓練集與測試集的 `animal_id` 交集為空，確保無跨集洩漏。

正樣本率：

| 目標 | 訓練集 | 測試集 |
|---|---|---|
| `Adopted` | 0.5416 | 0.5430 |
| `Long_Stay` | 0.2154 | 0.2129 |

兩邊比例接近，切分具代表性。

---

## 3. 基準模型測試集表現

對兩個目標分別訓練兩個基準模型，皆使用 `class_weight='balanced'` 處理不平衡：

1. `DecisionTreeClassifier`
2. `RandomForestClassifier`

| Target | Model | ROC-AUC | PR-AUC | F1 | Accuracy | Precision | Recall |
|---|---|---:|---:|---:|---:|---:|---:|
| Adopted | DecisionTree | 0.7485 | 0.7493 | 0.7334 | 0.6911 | 0.6902 | 0.7825 |
| Adopted | RandomForest | **0.7660** | **0.7724** | **0.7399** | **0.7032** | **0.7058** | 0.7774 |
| Long_Stay | DecisionTree | 0.7683 | 0.4823 | 0.5016 | 0.7117 | 0.3969 | 0.6812 |
| Long_Stay | RandomForest | **0.7895** | **0.5337** | **0.5180** | **0.7296** | **0.4174** | 0.6826 |


---

## 4. 超參數調校

對每個目標以**訓練集** `GroupKFold(n_splits=3, group=animal_id)` 的 CV ROC-AUC 選出最佳模型家族（皆為 RandomForest），再以相同切分進行 `RandomizedSearchCV`（`n_iter=8`、scoring=`roc_auc`）。模型選擇與調校皆不使用測試集，避免測試資訊洩漏。

### 4.1 調校結果

| Target | 模型 | CV Best ROC-AUC | 最佳參數 | 測試集 ROC-AUC | PR-AUC | F1@0.5 | Accuracy@0.5 |
|---|---|---:|---|---:|---:|---:|---:|
| Adopted | RandomForest | 0.7747 | `n_estimators=200`、`max_depth=22`、`min_samples_leaf=5` | 0.7726 | 0.7842 | 0.7398 | 0.7055 |
| Long_Stay | RandomForest | 0.7919 | `n_estimators=200`、`max_depth=22`、`min_samples_leaf=5` | 0.7938 | 0.5475 | 0.5221 | 0.7379 |

### 4.2 分類閾值設定

`Adopted` 原始資料正樣本率約 54%，類別接近平衡、無明顯類別不平衡問題，因此直接採用預設分類閾值 **0.5**，不另行調整。`Long_Stay` 因類別相對不平衡，以訓練集 `GroupKFold(n_splits=3, group=animal_id)` 的 Out-of-Fold (OOF) 預測機率繪製 Precision-Recall 曲線，在 **`[0.4, 0.6]`** 區間內選擇 F1-Score 最大的機率作為分類閾值。此處沿用與 `RandomizedSearchCV` 完全相同的 CV 切分，確保群組隔離一致；閾值僅使用訓練集決定，再套用至測試集。

| Target | 採用閾值 | 閾值策略 | OOF F1 | 預設 0.5 F1 | 採用閾值 F1 | 預設 Recall | 採用閾值 Recall | 預設 Precision | 採用閾值 Precision |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| Adopted | 0.5 | 固定預設 0.5（類別接近平衡） | 0.7366 | 0.7398 | 0.7398 | 0.7710 | 0.7710 | 0.7111 | 0.7111 |
| Long_Stay | 0.5359 | OOF F1 最佳化（`[0.4, 0.6]`） | 0.5274 | 0.5221 | **0.5239** | **0.6725** | 0.6235 | 0.4267 | **0.4517** |

- **`Adopted`**：正樣本率約 54%，無明顯類別不平衡問題，採用預設閾值 0.5；測試集 F1 為 0.7398、Recall 0.7710、Precision 0.7111。
- **`Long_Stay`**：OOF 最佳閾值為 0.5359，Precision 由 0.4267 提升至 0.4517，Accuracy 由 0.7379 提升至 0.7587，但 Recall 由 0.6725 降至 0.6235，F1 僅微幅提升（0.5221 → 0.5239）。
- ROC-AUC 與 PR-AUC 不受分類閾值影響，可用來比較模型的整體排序能力。

---

## 5. 最終模型評估

### 5.1 最終測試集指標

| 目標 | 最終模型 | 分類閾值 | ROC-AUC | PR-AUC | F1 | Accuracy | Precision | Recall |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `Adopted` | RandomForest | 0.5 | 0.7726 | 0.7842 | 0.7398 | 0.7055 | 0.7111 | 0.7710 |
| `Long_Stay` | RandomForest | 0.5359 | 0.7938 | 0.5475 | 0.5239 | 0.7587 | 0.4517 | 0.6235 |

> F1、Accuracy、Precision、Recall 皆以各目標設定之分類閾值計算（`Adopted` 為預設 0.5，`Long_Stay` 為 OOF F1 最佳化閾值）；ROC-AUC 與 PR-AUC 不受閾值影響。

### 5.2 分類報告

**Adopted（閾值 = 0.5）**

| Class | Precision | Recall | F1-Score | Support |
|---|---:|---:|---:|---:|
| 0（未領養） | 0.6976 | 0.6278 | 0.6608 | 14,058 |
| 1（已領養） | 0.7111 | 0.7710 | 0.7398 | 16,704 |
| Accuracy |  |  | 0.7055 | 30,762 |
| Macro Avg | 0.7043 | 0.6994 | 0.7003 | 30,762 |

**Long_Stay（閾值 = 0.5359）**

| Class | Precision | Recall | F1-Score | Support |
|---|---:|---:|---:|---:|
| 0（非長期滯留） | 0.8865 | 0.7952 | 0.8384 | 24,212 |
| 1（長期滯留） | 0.4517 | 0.6235 | 0.5239 | 6,550 |
| Accuracy |  |  | 0.7587 | 30,762 |
| Macro Avg | 0.6691 | 0.7094 | 0.6811 | 30,762 |

### 5.3 混淆矩陣

**Adopted**

| 實際 \ 預測 | 0 | 1 |
|---|---|---|
| 0 | 8,825（TN） | 5,233（FP） |
| 1 | 3,826（FN） | 12,878（TP） |

**Long_Stay**

| 實際 \ 預測 | 0 | 1 |
|---|---|---|
| 0 | 19,254（TN） | 4,958（FP） |
| 1 | 2,466（FN） | 4,084（TP） |

### 5.4 解讀

- **`Adopted`**：原始資料正樣本率約 54%、類別接近平衡，採用預設閾值 0.5 下 Precision 0.7111、Recall 0.7710、F1 0.7398，整體表現均衡，無須額外調整閾值。
- **`Long_Stay`**：最佳閾值 0.5359 下 Recall 0.6235、Precision 0.4517，可找出約 62.4% 的長期滯留動物；名單中約四成五為真正的長期滯留，其餘為偽陽性，適合「優先關懷」而非直接資源排他。
- 分類閾值可依業務成本調整：若更重視「不漏接」，可再降低閾值提升 Recall；若人力有限、需控制名單長度，則可提高閾值提升 Precision。


## 6. Streamlit 應用

`app.py` 提供三個功能模組：

1. **即時入所預測**：輸入 9 項特徵，同時輸出領養機率與長期滯留機率，並依組合提供資源配置建議。
2. **模型評估與 MLOps 摘要**：顯示兩個模型的測試指標、GroupKFold CV 分數、最佳參數、指標對比圖與「群組隔離與交叉驗證策略」表格。
3. **收容所數據探索（EDA）**：可依動物類型篩選，檢視入所類型、年齡區間與目標比例，並預覽資料。

其他設計：

- 以 `st.cache_resource` 快取模型、`st.cache_data` 快取資料與中繼資料，降低重複載入成本。
- 支援批次 CSV 上傳，輸出領養/滯留機率與預測標籤，並可下載結果。
- 若模型或中繼資料缺失，會顯示明確錯誤並停止執行。

---

## 7. 結論

### 7.1 限制

1. **CV 折數有限**：`GroupKFold` 僅使用 3 折，對少數類別與罕見品種的估計變異仍偏大，可增加折數或採用重複群組 CV 降低變異。
2. **模型檔案較大**：最佳參數為 `max_depth=22`、`n_estimators=200`，使每個 pipeline 約 46–49 MB，模型版控、傳輸與部署成本較高。
3. **類別不平衡**：`Long_Stay` 正樣本僅約 21.5%，最佳閾值下 Precision 僅約 0.4517，實務上需搭配成本敏感學習或人工複核。
4. **特徵資訊有限**：僅使用入所當下 9 項特徵，未納入醫療紀錄、行為評估、照片、認養文案、季節性與地區等資訊。


### 7.2 未來改善方向

1. 增加 `GroupKFold` 折數（例如 5 折）或重複群組 CV，降低 CV 分數變異。
2. 對 `Long_Stay` 進行機率校準（Platt Scaling / Isotonic Regression），並依偽陽性 / 偽陰性的實際業務成本設計成本敏感閾值。
3. 擴充特徵來源，例如醫療歷史、行為評分、認養網站曝光與地區領養趨勢。
4. 評估模型壓縮（降低樹深 / 樹數、量化或更高效壓縮格式），在可接受的效能損失下縮小模型檔案。

---


