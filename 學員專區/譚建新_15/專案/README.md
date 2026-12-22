## 專案說明

專案運用機械學習結合黃金外匯、判斷適合的進場訊號、透過MT5完成下單、維持嚴格的風空機制。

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

### youtube影片說明位置

https://youtu.be/mXRNKx4XOQg

