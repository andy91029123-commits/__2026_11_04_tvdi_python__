### 1. 資料夾結構

```text
實作/
├── app.py                          # Streamlit 推論與 EDA 儀表板
├── pet_adoption_mlops.ipynb        # 資料處理、訓練、評估與匯出
├── Pet_Adoption_Cleaned_Test.csv   # 資料集
├── models/
│   ├── adopted_pipeline.joblib
│   ├── long_stay_pipeline.joblib
│   └── model_metadata.json
└── .streamlit/
    └── config.toml                 # Streamlit 主題設定
```

### 2. 重現步驟

1. 安裝必要套件：`pandas`、`numpy`、`scikit-learn`、`matplotlib`、`seaborn`、`joblib`、`streamlit`、`altair`。
2. 依序執行 `pet_adoption_mlops.ipynb`，完成訓練並在 `models/` 產生模型與中繼資料。
3. 於專案目錄執行 `streamlit run app.py` 啟動應用。
