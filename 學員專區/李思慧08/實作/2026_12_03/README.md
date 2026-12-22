# 英鎊期貨｜第一版五模型工作台

[開啟第一版](https://4tdrxewqjtm5cglvqfbhdg.streamlit.app/model_config) · [兩版比較](../README.md) · [切換至 V2.0](https://gbp-futures-ml-v2.streamlit.app/model_config)

## 操作步驟

1. 在「資料總覽」核對開發期 3,893 筆、保留測試期 952 筆。
2. 在「特徵與模型設定」選擇 `Y_次日振幅(點)`，勾選 `range_ma20`、`range_pts`、`regime_post_2011`。
3. 按「開始訓練」可單跑選定模型。完整比較請按「一鍵比較五種模型」，等到畫面顯示「五種模型比較完成」。
4. 進入「評估結果」的「五種模型比較」，按「下載五種模型比較結果 CSV」保存結果。重新整理或中斷連線前請先下載。

重現本次比較時，請從新連線開始，使用三個預設特徵、依來源資料集切分、五折時間序列驗證及 `random_state=42`。Random Forest 使用 300 棵樹、最大深度 8。兩種 Boosting 使用 200 輪、學習率 0.05、最大深度 4。樹模型的最小葉節點樣本數為 5，Ridge 的 α 為 1。

## 2026-12-17 線上重訓

五個模型全部完成，第二次完整計時約 **68 秒**，包含網頁回應。第一版未提供 DA、神經網路或免訓練展示。

> 原始樣本曾使用次日資訊篩選資料，可能造成前視偏誤。以下結果僅供歷史樣本比較，不能據此推估未來交易績效。

| 模型 | 五折 MAE | 測試 MAE | 測試 RMSE | 測試 R² |
|---|---:|---:|---:|---:|
| Gradient Boosting | 45.200 | 35.037 | 51.62 | 0.2839 |
| HistGradientBoosting | 45.483 | 35.227 | 52.13 | 0.2697 |
| Ridge | 40.690 | 35.247 | 52.57 | 0.2571 |
| Linear Regression | 40.688 | 35.248 | 52.58 | 0.2570 |
| Random Forest | 44.652 | 35.588 | 53.27 | 0.2372 |
| MA20 基準 | — | 36.489 | 55.19 | 0.1813 |

Gradient Boosting 的測試 MAE 為 35.037 點，相較近 20 日平均振幅基準改善 3.98%。開發期五折 MAE 最低的是 Linear Regression。第一版排名表未列出基準的五折 MAE，表中以「—」表示。

## 在本機執行

請保留資料夾內的 CSV 和子目錄。建議使用 Python 3.12 的獨立虛擬環境，在本目錄執行下列指令。套件版本參照 V2.0，以便跨版本比對。

```bash
python -m pip install numpy==2.3.5 pandas==2.2.3 scikit-learn==1.10.0 streamlit==1.68.0
python -m streamlit run streamlit_app.py --server.address localhost
```

Streamlit 部署入口為 `2026_12_03/streamlit_app.py`。
