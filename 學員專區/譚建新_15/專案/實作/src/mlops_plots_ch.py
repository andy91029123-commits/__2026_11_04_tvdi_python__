"""MLOps Diagnostic Visualization Module (Traditional Chinese)."""

import json
import logging
from pathlib import Path

import matplotlib.font_manager as fm
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns


def _configure_cjk_font() -> None:
    preferred = [
        "Microsoft JhengHei",
        "Noto Sans TC",
        "PingFang TC",
        "Microsoft YaHei",
        "DFKai-SB",
    ]
    available = {f.name for f in fm.fontManager.ttflist}
    chosen = [name for name in preferred if name in available]
    plt.rcParams["font.sans-serif"] = chosen + ["DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)


def generate_mlops_dashboard(
    audit_csv: str | Path = "logs/inference_audit.csv",
    metadata_json: str | Path = "models/production_metadata.json",
    features_parquet: str | Path | None = None,
    output_path: str | Path = "logs/mlops_diagnostic_dashboard.png",
) -> Path:
    sns.set_theme(style="whitegrid", palette="muted")
    _configure_cjk_font()

    fig, axes = plt.subplots(2, 2, figsize=(15.5, 11.5), dpi=160)
    fig.suptitle(
        "MLOps 模型監控診斷：分數分佈、盒鬚圖穩定度與熱力圖",
        fontsize=14,
        fontweight="bold",
        y=0.98,
    )

    meta = {}
    meta_file = Path(metadata_json)
    if meta_file.exists():
        with open(meta_file, "r", encoding="utf-8") as f:
            meta = json.load(f)
    threshold = float(meta.get("prob_threshold", 0.56))

    audit_file = Path(audit_csv)
    if audit_file.exists():
        df_audit = pd.read_csv(audit_file)
    else:
        rng = np.random.default_rng(42)
        df_audit = pd.DataFrame({
            "timestamp": pd.date_range("2026-12-01", periods=300, freq="15min", tz="UTC"),
            "prob_win": np.clip(rng.normal(0.54, 0.08, 300), 0.2, 0.9),
            "spread_points": rng.normal(1200, 250, 300),
            "regime": rng.choice(["多頭趨勢", "空頭趨勢", "盤整區間"], size=300),
        })

    # 1. 常態擬合與 KDE 分佈圖
    ax1 = axes[0, 0]
    probs = df_audit["prob_win"].dropna()
    sns.histplot(probs, kde=True, stat="density", bins=25, color="#2b5c8f", alpha=0.4, ax=ax1)
    mu, sigma = float(probs.mean()), float(probs.std())
    if sigma > 0:
        x_grid = np.linspace(max(0.0, mu - 4 * sigma), min(1.0, mu + 4 * sigma), 200)
        normal_pdf = (1.0 / (sigma * np.sqrt(2 * np.pi))) * np.exp(-0.5 * ((x_grid - mu) / sigma) ** 2)
        ax1.plot(
            x_grid,
            normal_pdf,
            color="#111111",
            linestyle=":",
            linewidth=1.8,
            label=f"常態擬合 (平均={mu:.3f}, 標準差={sigma:.3f})",
        )
    ax1.axvline(threshold, color="#b2182b", linestyle="--", linewidth=1.6, label=f"進場門檻 ({threshold:.2f})")
    ax1.set_title("1. 預測勝率分佈與常態擬合", fontsize=11, fontweight="bold")
    ax1.set_xlabel("預測勝率")
    ax1.set_ylabel("機率密度")
    ax1.legend(fontsize=8.5)

    # 2. 盒鬚圖
    ax2 = axes[0, 1]
    group_col = "regime" if "regime" in df_audit.columns else None
    if group_col is None and "timestamp" in df_audit.columns:
        df_audit["日期分組"] = pd.to_datetime(df_audit["timestamp"]).dt.strftime("%m-%d")
        group_col = "日期分組"
    if group_col:
        sns.boxplot(data=df_audit, x=group_col, y="prob_win", hue=group_col, palette="Blues", legend=False, ax=ax2)
    else:
        sns.boxplot(y=probs, color="#4c72b0", ax=ax2)
    ax2.axhline(threshold, color="#b2182b", linestyle="--", linewidth=1.4)
    ax2.set_title("2. 預測勝率穩定度（盒鬚圖）", fontsize=11, fontweight="bold")
    ax2.set_xlabel(group_col or "全體樣本")
    ax2.set_ylabel("預測勝率")

    # 3. 相關性熱力圖
    ax3 = axes[1, 0]
    if features_parquet and Path(features_parquet).exists():
        df_feat = pd.read_parquet(features_parquet).select_dtypes(include=[np.number]).iloc[:, :8]
        corr = df_feat.corr()
    else:
        num_cols = df_audit.select_dtypes(include=[np.number])
        corr = num_cols.corr() if num_cols.shape[1] >= 2 else pd.DataFrame([[1.0]], index=["prob_win"], columns=["prob_win"])
    sns.heatmap(corr, annot=True, fmt=".2f", cmap="RdBu_r", vmin=-1, vmax=1, center=0, square=True, ax=ax3)
    ax3.set_title("3. 數值特徵／稽核欄位相關性熱力圖", fontsize=11, fontweight="bold")

    # 4. 時段 × 星期熱力圖
    ax4 = axes[1, 1]
    dow_map = {"Mon": "週一", "Tue": "週二", "Wed": "週三", "Thu": "週四", "Fri": "週五", "Sat": "週六", "Sun": "週日"}
    if "timestamp" in df_audit.columns:
        ts = pd.to_datetime(df_audit["timestamp"], utc=True)
        df_audit["星期"] = ts.dt.day_name().str[:3].map(dow_map)
        df_audit["交易時段"] = pd.cut(
            ts.dt.hour,
            bins=[-1, 7, 15, 23],
            labels=["亞盤 (00-07)", "歐盤 (08-15)", "美盤 (16-23)"],
        )
        piv = df_audit.pivot_table(index="交易時段", columns="星期", values="prob_win", aggfunc="mean", observed=False)
        sns.heatmap(piv, annot=True, fmt=".2f", cmap="YlGnBu", ax=ax4)
    ax4.set_title("4. 交易時段 × 星期平均勝率熱力圖（UTC）", fontsize=11, fontweight="bold")

    plt.tight_layout(rect=[0, 0.01, 1, 0.95])
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(out, dpi=160)
    plt.close(fig)
    return out


if __name__ == "__main__":
    saved = generate_mlops_dashboard()
    print(f"已產生 MLOps 監控圖表：{saved}")