# XAUUSDm MLOps + Supervised Learning + MT5 Auto-Trading

## 專案架構
- `config.yaml`: 統一管理 Exness `XAUUSDm` 參數、1H/15M 結構規則、Triple-Barrier 標籤與風控限制。
- `src/mt5_connector.py`: 封裝 Windows MT5 連線、已收盤 K 線讀取、合約規格查詢與持倉/掛單狀態檢查。
- `src/features.py`: 嚴格防洩漏雙週期特徵工程（1H 方向偏見、15M 掃流動性 → MSS → 回踩 iFVG 不破、結構止損 + 動態 1.8R~2.0R 受 1H 結構限制止盈）。
- `src/labeling.py`: Triple-Barrier 事件標籤（下一根 M15 開盤進場、同根雙觸保守判負、單持倉不重疊模擬）。
- `src/train.py`: Purged Walk-Forward 驗證、LightGBM 訓練、MLflow 實驗追蹤與生產模型/特徵分佈基準輸出。
- `src/executor.py`: 模擬盤每根 M15 收盤推論、Data Drift 監控、一次一單硬性鎖定、單筆淨值風險手數換算與帶 TP/SL 自動下單。

## Windows 快速啟動步驟
1. 開啟 Exness MT5 終端機並登入模擬帳號，確認市場報價清單已顯示 `XAUUSDm`，且工具列「演算法交易 (Algo Trading)」已啟用。
2. 建立虛擬環境並安裝套件：
   ```powershell
   uv venv
   .venv\Scripts\activate
   uv pip install MetaTrader5 numpy pandas lightgbm scikit-learn mlflow pyyaml joblib pyarrow
   ```
3. 執行訓練管線產生生產模型：
   ```powershell
   python -m src.train
   ```
4. 啟動模擬盤自動推論與下單（最多3單）：
   ```powershell
   python -m src.executor
   ```
