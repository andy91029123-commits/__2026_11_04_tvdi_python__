# -*- coding: utf-8 -*-
"""
繁體中文報告圖表產生工具（完整修正版）

用途：
1. 讀取專題目前已存在的原始資料與 outputs CSV。
2. 產生五張繁體中文 PNG 圖表。
3. 不重新訓練模型、不修改原始 CSV、不覆蓋原本英文 PNG。

使用方式：
將本檔放在 Gold_Oil_ML_Project 專題根目錄（與 README.md 同一層），
在已啟動專題 .venv 的終端機執行：
python make_report_charts_zh_complete.py
"""

from pathlib import Path
import sys

import pandas as pd
import matplotlib
matplotlib.use("Agg")  # 只輸出 PNG，不開啟圖表視窗
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib import font_manager


ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
OUTPUT_DIR = ROOT / "outputs"


def configure_chinese_font():
    """設定 Windows 常見繁體中文字型。"""
    candidates = [
        "Microsoft JhengHei",  # 微軟正黑體
        "Microsoft YaHei",
        "Noto Sans CJK TC",
        "Noto Sans TC",
        "SimHei",
        "Arial",
    ]
    installed = {font.name for font in font_manager.fontManager.ttflist}
    selected = next((name for name in candidates if name in installed), None)

    if selected:
        plt.rcParams["font.family"] = selected
        print(f"圖表中文字型：{selected}")
    else:
        print(
            "警告：Matplotlib 未找到常見中文字型。"
            "若產生的中文顯示方框，請確認 Windows 已安裝「微軟正黑體」。"
        )

    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["figure.dpi"] = 120
    plt.rcParams["savefig.dpi"] = 300


def read_csv(path: Path, **kwargs) -> pd.DataFrame:
    """讀取 UTF-8 CSV，必要時退回 Big5/CP950。"""
    if not path.exists():
        raise FileNotFoundError(f"找不到必要資料檔：{path}")

    try:
        return pd.read_csv(path, encoding="utf-8-sig", **kwargs)
    except UnicodeDecodeError:
        return pd.read_csv(path, encoding="cp950", **kwargs)


def save_figure(fig, filename: str):
    """儲存圖表至 outputs，使用新的 _zh 檔名，不覆蓋原英文圖。"""
    path = OUTPUT_DIR / filename
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"[完成] {filename}")


def chart_price_trends():
    """使用原始 2000–2025 月資料繪製歷史價格趨勢。"""
    source = DATA_DIR / "gold_oil_fx_monthly_2000_2025.csv"
    df = read_csv(source)

    required = [
        "date",
        "gold_usd_per_troy_oz",
        "wti_usd_per_barrel",
        "twd_per_usd",
    ]
    missing = [col for col in required if col not in df.columns]
    if missing:
        raise ValueError(f"{source.name} 缺少欄位：{missing}")

    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    for col in required[1:]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=required).sort_values("date")

    if df.empty:
        raise ValueError("原始資料沒有可供繪圖的有效紀錄。")

    fig, axes = plt.subplots(3, 1, figsize=(12, 9), sharex=True)
    series = [
        ("gold_usd_per_troy_oz", "黃金價格", "美元／金衡盎司"),
        ("wti_usd_per_barrel", "WTI 原油價格", "美元／桶"),
        ("twd_per_usd", "美元兌新台幣匯率", "新台幣／美元"),
    ]

    for ax, (column, title, unit) in zip(axes, series):
        ax.plot(df["date"], df[column], linewidth=1.5)
        ax.set_title(title)
        ax.set_ylabel(unit)
        ax.grid(True, alpha=0.3)

    axes[-1].set_xlabel("日期")
    axes[-1].xaxis.set_major_locator(mdates.YearLocator(5))
    axes[-1].xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    fig.suptitle("黃金、WTI 原油與新台幣匯率歷史趨勢（2000–2025）", fontsize=16)
    save_figure(fig, "gold_oil_fx_trend_zh.png")



def chart_correlations():
    """沿用原英文版的單張相關性熱力圖，只將文字改為繁體中文。"""

    monthly_path = OUTPUT_DIR / "monthly_change_correlation.csv"

    # 直接使用原本英文熱力圖採用的資料
    monthly = read_csv(monthly_path, index_col=0)

    source_columns = [
        "gold_usd_per_troy_oz",
        "wti_usd_per_barrel",
        "twd_per_usd",
    ]

    labels = ["黃金", "WTI 原油", "美元／新台幣"]

    missing = [
        col for col in source_columns
        if col not in monthly.index or col not in monthly.columns
    ]

    if missing:
        raise ValueError(f"相關性資料缺少欄位：{missing}")

    matrix = monthly.loc[
        source_columns, source_columns
    ].apply(pd.to_numeric, errors="coerce")

    # 保留原本單張 3×3 熱力圖設計
    fig, ax = plt.subplots(figsize=(8, 6))

    image = ax.imshow(
        matrix.values,
        vmin=-1,
        vmax=1,
        cmap="coolwarm"
    )

    ax.set_xticks(range(3))
    ax.set_yticks(range(3))

    ax.set_xticklabels(labels)
    ax.set_yticklabels(labels)

    ax.set_title(
        "每月變動率相關性",
        fontsize=14,
        pad=12
    )

    # 顯示原始相關係數
    for row in range(3):
        for col in range(3):
            value = matrix.iloc[row, col]

            if pd.notna(value):
                ax.text(
                    col,
                    row,
                    f"{value:.2f}",
                    ha="center",
                    va="center",
                    fontsize=12
                )

    # 色階條獨立放在右側
    colorbar = fig.colorbar(
        image,
        ax=ax,
        fraction=0.046,
        pad=0.04
    )

    colorbar.set_label("皮爾森相關係數（-1 至 1）")

    fig.suptitle(
        "黃金、WTI 原油與新台幣匯率相關性分析",
        fontsize=16,
        fontweight="bold"
    )

    save_figure(fig, "correlation_heatmap_zh.png")


def chart_model_comparison():
    """讀取 model_comparison.csv，繪製 MAE、RMSE、R² 比較。"""
    df = read_csv(OUTPUT_DIR / "model_comparison.csv")

    required = ["Model", "MAE", "RMSE", "R2"]
    missing = [col for col in required if col not in df.columns]
    if missing:
        raise ValueError(f"model_comparison.csv 缺少欄位：{missing}")

    names = {
        "Baseline": "基準模型",
        "Linear Regression": "線性迴歸",
        "Random Forest": "隨機森林",
    }
    df["模型"] = df["Model"].map(names).fillna(df["Model"])
    for col in ["MAE", "RMSE", "R2"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=["MAE", "RMSE", "R2"])

    if df.empty:
        raise ValueError("model_comparison.csv 沒有有效評估數值。")

    metrics = [
        ("MAE", "平均絕對誤差（MAE）", "數值越低越好"),
        ("RMSE", "均方根誤差（RMSE）", "數值越低越好"),
        ("R2", "決定係數（R²）", "越接近 1 通常越好"),
    ]

    fig, axes = plt.subplots(1, 3, figsize=(14, 5))
    for ax, (column, title, note) in zip(axes, metrics):
        bars = ax.bar(df["模型"], df[column])
        ax.set_title(title)
        ax.set_ylabel("評估數值")
        ax.tick_params(axis="x", rotation=18)
        ax.grid(axis="y", alpha=0.25)

        values = df[column].tolist()
        spread = max(values) - min(values) if len(values) > 1 else abs(values[0])
        offset = max(spread * 0.025, 0.01)

        for bar, value in zip(bars, values):
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                bar.get_height() + offset,
                f"{value:.3f}",
                ha="center",
                va="bottom",
                fontsize=8,
            )
        ax.text(0.5, -0.25, note, ha="center", va="top",
                transform=ax.transAxes, fontsize=9)

    fig.suptitle("機器學習模型效能比較", fontsize=16)
    save_figure(fig, "model_comparison_zh.png")


def chart_yearly_errors():
    """讀取年度 MAE 摘要，繪製三種模型的年度預測誤差。"""
    df = read_csv(OUTPUT_DIR / "yearly_error_summary.csv")

    required = ["year", "linear_MAE", "forest_MAE", "baseline_MAE", "sample_count"]
    missing = [col for col in required if col not in df.columns]
    if missing:
        raise ValueError(f"yearly_error_summary.csv 缺少欄位：{missing}")

    for col in required:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=required).sort_values("year")

    if df.empty:
        raise ValueError("yearly_error_summary.csv 沒有有效資料。")

    fig, ax = plt.subplots(figsize=(11, 6))
    ax.plot(df["year"], df["linear_MAE"], marker="o", label="線性迴歸")
    ax.plot(df["year"], df["forest_MAE"], marker="o", label="隨機森林")
    ax.plot(df["year"], df["baseline_MAE"], marker="o", label="基準模型")
    ax.set_title("年度平均絕對誤差比較")
    ax.set_xlabel("年度")
    ax.set_ylabel("平均絕對誤差（美元／金衡盎司）")
    ax.set_xticks(df["year"].astype(int))
    ax.grid(True, alpha=0.3)
    ax.legend()

    count_text = "；".join(
        f"{int(row.year)} 年：{int(row.sample_count)} 筆"
        for row in df.itertuples(index=False)
    )
    fig.text(0.5, 0.01, f"年度評估筆數：{count_text}", ha="center", fontsize=9)
    save_figure(fig, "yearly_error_comparison_zh.png")


def chart_predictions():
    """讀取 model_predictions.csv，呈現實際價格與三種模型預測。"""
    df = read_csv(OUTPUT_DIR / "model_predictions.csv")

    required = [
        "date",
        "actual_gold_price",
        "baseline_prediction",
        "linear_prediction",
        "random_forest_prediction",
    ]
    missing = [col for col in required if col not in df.columns]
    if missing:
        raise ValueError(f"model_predictions.csv 缺少欄位：{missing}")

    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    for col in required[1:]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=required).sort_values("date")

    if df.empty:
        raise ValueError("model_predictions.csv 沒有有效預測資料。")

    fig, ax = plt.subplots(figsize=(12, 6))
    ax.plot(df["date"], df["actual_gold_price"], label="實際黃金價格", linewidth=2)
    ax.plot(df["date"], df["linear_prediction"], label="線性迴歸預測")
    ax.plot(df["date"], df["random_forest_prediction"], label="隨機森林預測")
    ax.plot(df["date"], df["baseline_prediction"], label="基準模型預測", linestyle="--")
    ax.set_title("實際黃金價格與模型預測結果比較")
    ax.set_xlabel("目標月份")
    ax.set_ylabel("黃金價格（美元／金衡盎司）")
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.grid(True, alpha=0.3)
    ax.legend()
    save_figure(fig, "model_predictions_zh.png")


def main():
    if not DATA_DIR.exists():
        raise FileNotFoundError(f"找不到 data 資料夾：{DATA_DIR}")
    if not OUTPUT_DIR.exists():
        raise FileNotFoundError(f"找不到 outputs 資料夾：{OUTPUT_DIR}")

    configure_chinese_font()
    print("開始使用現有資料產生繁體中文圖表。")
    print("不會重新訓練模型、不會修改 CSV，也不會覆蓋原英文 PNG。\n")

    chart_price_trends()
    chart_correlations()
    chart_model_comparison()
    chart_yearly_errors()
    chart_predictions()

    print("\n全部完成：已產生 5 張繁體中文 PNG 圖片。")
    print(f"輸出位置：{OUTPUT_DIR}")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"\n執行失敗：{exc}", file=sys.stderr)
        sys.exit(1)
