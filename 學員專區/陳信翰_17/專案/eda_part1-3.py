"""EDA 第 1~3 部分：只讀 steam_data_clean3.csv，不修改原檔。圖存到 eda_output/"""
import ast
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent
OUT = BASE / "eda_output"
OUT.mkdir(exist_ok=True)
TODAY = pd.Timestamp("2026-12-14")
TARGET = "Median playtime forever"
PCTS = [.01, .05, .25, .5, .75, .95, .99]

df = pd.read_csv(BASE / "steam_data_clean3.csv")

need = ["AppID", "Name", "Release date", "Price", "Discount", "Initial price",
        "price_source", "Achievements", "DLC count", "Supported languages",
        "Full audio languages", TARGET]
missing_cols = [c for c in need if c not in df.columns]
if missing_cols:
    print("找不到欄位：", missing_cols)
    print("實際欄位：", list(df.columns))
    sys.exit(1)


def title(text):
    print(f"\n{'=' * 20} {text} {'=' * 20}")


def count_items(value):
    """計算清單文字的項目數，支援 ['A', 'B'] 和 A,B 兩種寫法"""
    if pd.isna(value):
        return 0
    text = str(value).strip()
    try:
        items = ast.literal_eval(text) if text.startswith("[") else text.split(",")
    except (ValueError, SyntaxError):
        items = text.strip("[]").split(",")
    return len([i for i in items if str(i).strip()])


def save_hist(series, name, label):
    plt.figure(figsize=(7, 4))
    plt.hist(series.dropna(), bins=50)
    plt.title(label)
    plt.xlabel(label)
    plt.ylabel("Games")
    plt.tight_layout()
    plt.savefig(OUT / f"{name}.png", dpi=120)
    plt.close()


# ---------- 1. 總覽 ----------
title("1. 總覽")
print(f"列數：{len(df)}　欄數：{df.shape[1]}")
print(pd.DataFrame({"型態": df.dtypes.astype(str),
                    "缺值數": df.isna().sum(),
                    "缺值%": (df.isna().mean() * 100).round(2)}).to_string())
print("重複 AppID 筆數：", df["AppID"].duplicated().sum())

# ---------- 2. 目標分布 ----------
title("2. 目標分布（分鐘）")
y = pd.to_numeric(df[TARGET], errors="coerce")
print(y.describe(percentiles=PCTS).round(2).to_string())
print("偏度（原始）：", round(y.skew(), 2))
print("偏度（log1p）：", round(np.log1p(y).skew(), 2))
save_hist(y, "target_raw", "Median playtime (minutes)")
save_hist(np.log1p(y), "target_log", "log1p(Median playtime)")

# ---------- 3. 數值欄位（衍生欄位只存在記憶體） ----------
title("3. 數值欄位")
released = pd.to_datetime(df["Release date"], errors="coerce", format="mixed")
print("無法解析的發售日期筆數：", released.isna().sum())

num = pd.DataFrame({
    "initial_price": pd.to_numeric(df["Initial price"], errors="coerce"),
    "achievements": pd.to_numeric(df["Achievements"], errors="coerce"),
    "dlc_count": pd.to_numeric(df["DLC count"], errors="coerce"),
    "num_languages": df["Supported languages"].apply(count_items),
    "num_audio_languages": df["Full audio languages"].apply(count_items),
    "days_since_release": (TODAY - released).dt.days,
})
print(num.describe(percentiles=PCTS).round(2).T.to_string())

for col in num.columns:
    save_hist(num[col], col, col)
    table = df[["AppID", "Name"]].assign(**{col: num[col]}).dropna(subset=[col])
    print(f"\n--- {col}：最大 10 筆 ---")
    print(table.nlargest(10, col).to_string(index=False))
    print(f"--- {col}：最小 10 筆 ---")
    print(table.nsmallest(10, col).to_string(index=False))

title("缺原價的遊戲")
cols = ["AppID", "Name", "Price", "Discount", "Initial price", "price_source"]
print(df.loc[num["initial_price"].isna(), cols].to_string(index=False))

print(f"\n完成，圖表在：{OUT}")