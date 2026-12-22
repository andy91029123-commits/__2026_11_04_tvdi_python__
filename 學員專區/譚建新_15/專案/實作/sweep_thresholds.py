# 針對現有 外樣本 預測機率批次測試多個 機率門檻，輸出 交易、精確度、期望值 與累計 R 值。
from __future__ import annotations

import importlib
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.metrics import precision_score


PROB_CANDIDATES = [
    "oof_prob",
    "oof_pred_prob",
    "oof_proba",
    "pred_prob",
    "prob",
    "y_pred_prob",
    "y_prob",
]

LABEL_CANDIDATES = ["label", "y_true", "target", "label_int"]
R_CANDIDATES = ["realized_r", "r_multiple", "pnl_r", "return_r"]


def find_oof_dataframe() -> pd.DataFrame | None:
    """嘗試直接從磁碟尋找已產出的 OOF 預測機率資料表。"""
    search_dirs = [Path("data"), Path("logs"), Path("models"), Path("outputs"), Path(".")]
    files: list[Path] = []
    for d in search_dirs:
        if d.exists():
            for ext in ("*.parquet", "*.csv"):
                files.extend(d.glob(ext))

    # 優先挑檔名含 oof / pred / prob 的檔案
    ranked = sorted(
        {p.resolve(): p for p in files}.values(),
        key=lambda p: (
            0 if any(k in p.stem.lower() for k in ("oof", "pred", "prob")) else 1,
            -p.stat().st_mtime,
        ),
    )

    for path in ranked:
        try:
            df = pd.read_parquet(path) if path.suffix == ".parquet" else pd.read_csv(path)
        except Exception:
            continue

        prob_col = next((c for c in PROB_CANDIDATES if c in df.columns), None)
        label_col = next((c for c in LABEL_CANDIDATES if c in df.columns), None)
        r_col = next((c for c in R_CANDIDATES if c in df.columns), None)

        if prob_col and label_col and r_col:
            sub = df[[prob_col, label_col, r_col]].dropna().copy()
            sub.columns = ["oof_prob", "label", "realized_r"]
            print(f"[INFO] 讀取現成 OOF 機率檔: {path} ({len(sub)} 筆)")
            return sub

    return None


def compute_oof_from_pipeline() -> pd.DataFrame:
    """若沒有現成 OOF 檔，嘗試呼叫專案模組重算 Walk-Forward OOF 機率。"""
    train_mod = importlib.import_module("src.train")

    # 嘗試常見的設定檔載入方式
    cfg = None
    for fn_name in ("load_config", "get_config"):
        if hasattr(train_mod, fn_name):
            try:
                cfg = getattr(train_mod, fn_name)()
                break
            except Exception:
                pass

    if cfg is None and Path("config.yaml").exists():
        import yaml

        with open("config.yaml", "r", encoding="utf-8") as f:
            cfg = yaml.safe_load(f)

    # 嘗試直接呼叫專案中可能存在的 OOF 產生函式
    for fn_name in ("generate_oof_predictions", "run_walk_forward_oof", "evaluate_oof"):
        if hasattr(train_mod, fn_name):
            res = getattr(train_mod, fn_name)(cfg) if cfg is not None else getattr(train_mod, fn_name)()
            if isinstance(res, pd.DataFrame):
                prob_col = next((c for c in PROB_CANDIDATES if c in res.columns), None)
                label_col = next((c for c in LABEL_CANDIDATES if c in res.columns), None)
                r_col = next((c for c in R_CANDIDATES if c in res.columns), None)
                if prob_col and label_col and r_col:
                    out = res[[prob_col, label_col, r_col]].dropna().copy()
                    out.columns = ["oof_prob", "label", "realized_r"]
                    return out

    raise RuntimeError(
        "找不到現成的 OOF 機率檔，且 src.train 未提供可直接呼叫的 OOF 函式。"
        "請確認 OOF 預測機率欄位名稱，或將 OOF 預測結果存成含 oof_prob / label / realized_r 的 parquet/csv。"
    )


def sweep_thresholds(
    df: pd.DataFrame,
    thresholds: list[float],
) -> pd.DataFrame:
    """針對多個 prob_threshold 批次計算 Trades、Precision、Expectancy 與累計 R 值。"""
    probs = df["oof_prob"].to_numpy(dtype=float)
    labels = df["label"].to_numpy(dtype=int)
    realized_r = df["realized_r"].to_numpy(dtype=float)

    rows: list[dict] = []
    for th in thresholds:
        mask = probs >= th
        trades = int(mask.sum())

        if trades == 0:
            rows.append(
                {
                    "threshold": round(float(th), 3),
                    "trades": 0,
                    "trade_ratio_%": 0.0,
                    "precision_%": np.nan,
                    "expectancy_R": np.nan,
                    "total_R": 0.0,
                }
            )
            continue

        y_true_sub = labels[mask]
        y_pred_sub = np.ones(trades, dtype=int)
        r_sub = realized_r[mask]

        prec = float(precision_score(y_true_sub, y_pred_sub, zero_division=0)) * 100.0
        exp_r = float(np.mean(r_sub))
        tot_r = float(np.sum(r_sub))

        rows.append(
            {
                "threshold": round(float(th), 3),
                "trades": trades,
                "trade_ratio_%": round(trades / len(df) * 100.0, 2),
                "precision_%": round(prec, 2),
                "expectancy_R": round(exp_r, 4),
                "total_R": round(tot_r, 4),
            }
        )

    return pd.DataFrame(rows)


def main() -> None:
    df = find_oof_dataframe()
    if df is None:
        df = compute_oof_from_pipeline()

    thresholds = [0.40, 0.45, 0.48, 0.50, 0.52, 0.54, 0.56, 0.58, 0.60, 0.62]
    report = sweep_thresholds(df, thresholds)

    print("\n=== OOF Probability Threshold Sweep ===")
    print(report.to_string(index=False))

    # 額外標示「有至少 5 筆出手且 total_R 最高」的門檻供參考
    valid = report.dropna(subset=["total_R"]).copy()
    if not valid.empty:
        best_total = valid.sort_values(by=["total_R", "expectancy_R"], ascending=[False, False]).iloc[0]
        print(
            f"\n最高累計 R 值門檻: threshold={best_total['threshold']} | "
            f"Trades={int(best_total['trades'])} | "
            f"Precision={best_total['precision_%']}% | "
            f"Expectancy={best_total['expectancy_R']}R | "
            f"Total R={best_total['total_R']}R"
        )


if __name__ == "__main__":
    main()