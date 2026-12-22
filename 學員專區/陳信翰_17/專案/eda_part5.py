"""EDA 第 5 部分：類型、分類、標籤。只讀 steam_data_clean3.csv，圖存到 eda_output/"""
import ast
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

BASE = Path(__file__).resolve().parent
OUT = BASE / "eda_output"
OUT.mkdir(exist_ok=True)
TARGET = "Median playtime forever"
MIN_GAMES = 100  # 按時數排名時，項目至少要有的遊戲數
FLAGS = {"文字類": {"Visual Novel", "Text-Based", "Interactive Fiction", "Dating Sim"},"放置點擊類": {"Idler", "Clicker"}}

df = pd.read_csv(BASE / "steam_data_clean3.csv")


def to_set(value):
    """把 ['A', 'B'] 或 A,B 轉成不重複的集合"""
    if pd.isna(value):
        return set()
    text = str(value).strip()
    try:
        items = ast.literal_eval(text) if text.startswith("[") else text.split(",")
    except (ValueError, SyntaxError):
        items = text.strip("[]").split(",")
    return {str(i).strip() for i in items if str(i).strip()}


def analyze(column, skip=frozenset(), empty_label=None):
    items = df[column].apply(to_set)
    if empty_label:
        items = items.apply(lambda s: s or {empty_label})
    long = pd.DataFrame({"item": items.apply(list), "y": df[TARGET]}).explode("item")
    long = long.dropna(subset=["item"])
    long = long[~long["item"].isin(skip)]
    table = long.groupby("item")["y"].agg(games="size", median="median")

    print(f"\n===== {column}：出現次數前 20 =====")
    print(table.sort_values("games", ascending=False).head(20).to_string())
    ranked = table[table["games"] >= MIN_GAMES].sort_values("median", ascending=False).head(20)
    print(f"\n===== {column}：時數中位數前 20（至少 {MIN_GAMES} 款） =====")
    print(ranked.to_string())

    plt.figure(figsize=(8, 6))
    plt.barh([f"{i} (n={n})" for i, n in zip(ranked.index, ranked["games"])], ranked["median"])
    plt.gca().invert_yaxis()
    plt.xlabel("Median of median playtime (minutes)")
    plt.title(column)
    plt.tight_layout()
    plt.savefig(OUT / f"bar_{column}.png", dpi=120)
    plt.close()


analyze("Genres", empty_label="Unknown")
analyze("Categories", skip={"Single-player"})
analyze("Tags")

# 標籤有無比較：缺 Tags 的遊戲無法判斷，不納入
tags = df["Tags"].apply(to_set)
has_tags = tags.apply(bool)
print(f"\n缺 Tags 不納入比較：{(~has_tags).sum()} 筆")
for label, wanted in FLAGS.items():
    flag = tags[has_tags].apply(lambda s: "有" if s & wanted else "無")
    y = df.loc[has_tags, TARGET]
    table = y.groupby(flag).agg(games="size", median="median",
                                over_1000h=lambda s: (s > 60000).sum())
    table["over_1000h_%"] = (table["over_1000h"] / table["games"] * 100).round(3)
    print(f"\n===== {label}標籤 =====")
    print(table.to_string())

print(f"\n完成，圖表在：{OUT}")