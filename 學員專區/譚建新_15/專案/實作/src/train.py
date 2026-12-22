from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

# 確保無論從哪個工作目錄執行，都能正確匯入專案根目錄下的 src 套件
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import joblib
import lightgbm as lgb
import mlflow
import numpy as np
import pandas as pd
import yaml
from sklearn.metrics import average_precision_score, precision_score, roc_auc_score

from src.features import FEATURE_COLUMNS, build_aligned_dataset
from src.labeling_copy import apply_triple_barrier_labels
from src.mt5_connector import MT5Client

# 設定終端機日誌格式，方便追蹤每一步的進度與數據統計
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


def purged_walk_forward_splits(
    events: pd.DataFrame,
    n_splits: int = 4,
    embargo_bars: int = 20,
):
    """產生具備 Purging 與 Embargo 的 Walk-Forward 訓練／驗證索引切分。

    交易事件（Triple Barrier）通常會往後看多根 K 線直到觸及 TP、SL 或時間屏障，
    若直接做一般時序切分，訓練尾端的事件可能跨越或洩漏驗證集資訊，
    因此需剔除出場時間會碰到驗證起點的樣本，並加上 embargo_bars 隔離區。
    """
    n = len(events)
    # 將候選事件切成 (n_splits + 1) 塊；第 1 ~ n_splits 塊依序作為驗證集
    fold_size = n // (n_splits + 1)
    for k in range(1, n_splits + 1):
        val_start = k * fold_size
        val_end = min(n, (k + 1) * fold_size)
        if val_end - val_start < 5:
            continue

        # 取得本折驗證集第一筆事件所在的 K 棒索引，作為防洩漏基準線
        val_start_bar = events.iloc[val_start]["bar_idx"]

        # Purging + Embargo：
        # 1) exit_idx < val_start_bar：確保訓練樣本在驗證開始前就已完整結束
        # 2) bar_idx < val_start_bar - embargo_bars：在進場 bar 留出緩衝區，降低序列自相關洩漏
        train_mask = (events["exit_idx"] < val_start_bar) & (events["bar_idx"] < val_start_bar - embargo_bars)
        val_mask = (events.index >= val_start) & (events.index < val_end)

        train_idx = events.index[train_mask].to_numpy()
        val_idx = events.index[val_mask].to_numpy()

        # 確保訓練集與驗證集都有足夠樣本才納入該折驗證
        if len(train_idx) >= 15 and len(val_idx) >= 5:
            yield train_idx, val_idx


def main() -> None:
    # Step 1: 讀取設定檔 config.yaml
    with open("config.yaml", "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    # Step 2: 連線 MT5 抓取已收盤歷史 K 線，並在 finally 確保安全關閉連線
    client = MT5Client(symbol=cfg["broker"]["symbol"], magic=cfg["broker"]["magic_number"])
    client.connect()
    try:
        df_h1 = client.fetch_closed_bars(cfg["timeframes"]["htf"], cfg["timeframes"]["history_bars_h1"])
        df_m15 = client.fetch_closed_bars(cfg["timeframes"]["ltf"], cfg["timeframes"]["history_bars_m15"])
    finally:
        client.shutdown()

    logger.info("Fetched bars | H1=%d | M15=%d", len(df_h1), len(df_m15))

    # Step 3: 將抓到的原始 K 線存成 Parquet，方便後續重現或檢查資料
    data_dir = Path(cfg["mlops"]["data_dir"])
    data_dir.mkdir(parents=True, exist_ok=True)
    df_h1.to_parquet(data_dir / "xauusdm_h1_raw.parquet", index=False)
    df_m15.to_parquet(data_dir / "xauusdm_m15_raw.parquet", index=False)

    # Step 4: 對齊高低時間框架、計算特徵，並套用三關卡標籤（Triple Barrier）
    aligned = build_aligned_dataset(df_m15, df_h1, cfg)
    labeled = apply_triple_barrier_labels(
        aligned,
        vertical_barrier_bars=cfg["labeling"]["vertical_barrier_bars"],
        one_position_only=cfg["risk"]["one_position_only"],
    )
    # 記錄連續的 K 棒索引，供 Walk-Forward 切分時比對 bar_idx 與 exit_idx
    labeled["bar_idx"] = np.arange(len(labeled))

    # 過濾掉沒有標籤或特徵缺值的列，只保留乾淨的候選進場事件
    events = labeled.dropna(subset=["label"] + FEATURE_COLUMNS).reset_index(drop=True)
    logger.info(
        "Total clean candidate events: %d | Positive rate: %.2f%%",
        len(events),
        events["label"].mean() * 100 if len(events) > 0 else 0.0,
    )

    events.to_parquet(data_dir / "train_events.parquet", index=False)
    logger.info(
        "Sample events:\n%s",
        events[["close_time", "label", "realized_r"] + FEATURE_COLUMNS[:3]].tail(5),
    )

    # 若有效候選事件太少，代表歷史長度或訊號條件太嚴格，直接中斷避免無效訓練
    min_required = cfg["labeling"].get("min_events_required", 40)
    if len(events) < min_required:
        raise ValueError(
            f"Insufficient candidate events ({len(events)} < {min_required}) for walk-forward training. "
            "Increase history_bars or widen sweep_lookback/ifvg_max_age in config.yaml."
        )

    # Step 5: 設定 MLflow 實驗與 LightGBM 二元分類超參數
    mlflow.set_experiment(cfg["mlops"]["experiment_name"])

    params = {
        "objective": "binary",
        "metric": "binary_logloss",
        "boosting_type": "gbdt",
        "learning_rate": 0.03,
        "num_leaves": 15,
        "max_depth": 4,
        "min_child_samples": 10,
        "subsample": 0.8,
        "colsample_bytree": 0.8,
        "reg_alpha": 1.0,
        "reg_lambda": 1.0,
        "random_state": 42,
        "verbose": -1,
    }

    with mlflow.start_run(run_name="lgbm_walk_forward"):
        # 記錄模型超參數與基本實驗資訊到 MLflow
        mlflow.log_params(params)
        mlflow.log_param("symbol", cfg["broker"]["symbol"])
        mlflow.log_param("total_events", len(events))

        # Step 6: 執行 Walk-Forward 交叉驗證，收集各折驗證集的 Out-of-Fold（OOF）預測機率
        oof_preds = np.full(len(events), np.nan)
        for fold, (tr_idx, va_idx) in enumerate(
            purged_walk_forward_splits(
                events,
                n_splits=cfg["labeling"]["n_splits"],
                embargo_bars=cfg["labeling"]["embargo_bars"],
            )
        ):
            X_tr, y_tr = events.loc[tr_idx, FEATURE_COLUMNS], events.loc[tr_idx, "label"].astype(int)
            X_va, y_va = events.loc[va_idx, FEATURE_COLUMNS], events.loc[va_idx, "label"].astype(int)

            model = lgb.LGBMClassifier(**params, n_estimators=250)
            model.fit(X_tr, y_tr)
            # 儲存驗證集預測為正類（label=1）的機率
            oof_preds[va_idx] = model.predict_proba(X_va)[:, 1]

        # ▼▼▼ 補存 OOF 預測機率結果 ▼▼▼
        oof_df = events.copy()
        oof_df["oof_prob"] = oof_preds
        oof_path = data_dir / "oof_predictions.parquet"
        oof_df.to_parquet(oof_path, index=False)
        logger.info("Saved OOF predictions to %s", oof_path)
        # ▲▲▲ 補存 OOF 預測機率結果 ▲▲▲

        # Step 7: 彙整所有有效 OOF 預測結果，評估模型鑑別力與實際進場門檻績效
        valid_mask = ~np.isnan(oof_preds)
        if valid_mask.sum() > 0 and len(np.unique(events.loc[valid_mask, "label"].astype(int))) > 1:
            y_true = events.loc[valid_mask, "label"].astype(int).to_numpy()
            y_prob = oof_preds[valid_mask]
            realized_r = events.loc[valid_mask, "realized_r"].to_numpy()

            roc_auc = float(roc_auc_score(y_true, y_prob))
            pr_auc = float(average_precision_score(y_true, y_prob))
            thresh = cfg["mlops"]["prob_threshold"]

            # 篩選出預測機率大於等於進場門檻的交易，計算實際命中率與平均 R 倍數期望值
            taken = y_prob >= thresh
            prec_at_thresh = (
                float(precision_score(y_true[taken], np.ones(taken.sum()), zero_division=0))
                if taken.sum() > 0
                else 0.0
            )
            exp_r = float(np.mean(realized_r[taken])) if taken.sum() > 0 else 0.0
        else:
            roc_auc, pr_auc, prec_at_thresh, exp_r = 0.5, 0.0, 0.0, 0.0
            taken = np.zeros(1, dtype=bool)
            thresh = cfg["mlops"]["prob_threshold"]

        # 將驗證指標寫入 MLflow，方便在 MLflow UI 比對不同實驗版本
        mlflow.log_metrics(
            {
                "oof_roc_auc": roc_auc,
                "oof_pr_auc": pr_auc,
                "oof_precision_at_thresh": prec_at_thresh,
                "oof_trades_taken": int(taken.sum()),
                "oof_expectancy_r": exp_r,
            }
        )
        logger.info(
            "OOF ROC-AUC=%.4f | PR-AUC=%.4f | Trades=%d | Precision@%.2f=%.2f%% | Expectancy=%.3fR",
            roc_auc,
            pr_auc,
            int(taken.sum()),
            thresh,
            prec_at_thresh * 100,
            exp_r,
        )

        # Step 8: 使用全部乾淨候選事件訓練最終上線模型，並儲存模型與中繼資料
        final_model = lgb.LGBMClassifier(**params, n_estimators=250)
        final_model.fit(events[FEATURE_COLUMNS], events["label"].astype(int))

        model_dir = Path(cfg["mlops"]["model_dir"])
        model_dir.mkdir(parents=True, exist_ok=True)
        model_path = model_dir / "production_model.joblib"
        joblib.dump(final_model, model_path)

        # 計算各特徵的均值與標準差作為訓練基準，供即時推論階段監控資料偏移
        feature_stats = {
            col: {
                "mean": float(events[col].mean()),
                "std": float(events[col].std(ddof=0) or 1.0),
            }
            for col in FEATURE_COLUMNS
        }
        metadata = {
            "symbol": cfg["broker"]["symbol"],
            "feature_columns": FEATURE_COLUMNS,
            "prob_threshold": thresh,
            "oof_roc_auc": roc_auc,
            "oof_expectancy_r": exp_r,
            "train_end_time": str(events["close_time"].max()),
            "feature_stats": feature_stats,
        }
        meta_path = model_dir / "production_metadata.json"
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(metadata, f, indent=2)

        # 將模型檔與中繼資料檔一併上傳為 MLflow Artifacts
        mlflow.log_artifact(str(model_path))
        mlflow.log_artifact(str(meta_path))
        logger.info("Saved production model & metadata to %s", model_dir)


if __name__ == "__main__":
    main()
# ```[cite: 1]

# ### 接下來的執行順序

# 1. 先跑一次 `python -m src.train`，產生 `data/oof_predictions.parquet`[cite: 1]。
# 2. 接著執行 `python sweep_thresholds.py`，就能直接拿到各門檻的 `trades`、`precision_%`、`expectancy_R` 與 `total_R` 對照表。

# <ElicitationsGroup message="產生 oof_predictions.parquet 並跑完 sweep_thresholds.py 後，接下來可以這樣繼續：">
#   <Elicitation label="貼出 sweep_thresholds 結果一起判讀門檻" query="我已經跑完 sweep_thresholds.py 拿到各門檻的 Trades、Precision、Expectancy 與 Total R，幫我判讀哪個門檻最適合並指出潛在風險。"/>
#   <Elicitation label="列出高機率交易明細檢查分佈" query="如何在 data/oof_predictions.parquet 中篩出 oof_prob">= 門檻的交易，檢視時間、方向、realized_r 與連損情況？"/>
#   <Elicitation label="微調 LightGBM 正則化再推升 OOF AUC" query="在目前 205 筆候選事件與 OOF ROC-AUC 0.5526 下，src/train.py 中 LightGBM 哪些正則化與樹深度參數適合調整？"/>
# </ElicitationsGroup>