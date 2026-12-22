"""EDA 第 4 部分：分組比較。只讀 steam_data_clean3.csv，圖存到 eda_output/"""
import ast
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent
OUT = BASE / "eda_output"
OUT.mkdir(exist_ok=True)
TARGET = "Median playtime forever"
MAX_AUDIO = 30  # 配音語言超過此數視為「不確定」
MULTI = {"Multi-player", "PvP", "Online PvP", "LAN PvP", "Co-op", "Online Co-op",
         "LAN Co-op", "Shared/Split Screen", "Shared/Split Screen PvP",
         "Shared/Split Screen Co-op", "MMO", "Cross-Platform Multiplayer"}

df = pd.read_csv(BASE / "steam_data_clean3.csv")


def to_list(value):
    """把 ['A', 'B'] 或 A,B 轉成清單"""
    if pd.isna(value):
        return []
    text = str(value).strip()
    try:
        items = ast.literal_eval(text) if text.startswith("[") else text.split(",")
    except (ValueError, SyntaxError):
        items = text.strip("[]").split(",")
    return [str(i).strip() for i in items if str(i).strip()]


cats = df["Categories"].apply(to_list).apply(set)
langs = df["Supported languages"].apply(to_list)
audio_n = df["Full audio languages"].apply(lambda v: len(to_list(v)))


def yes_no(mask):
    return pd.Series(np.where(mask, "Yes", "No"), index=df.index)


audio = pd.Series(np.select([audio_n == 0, audio_n <= MAX_AUDIO], ["No", "Yes"], "Uncertain"),
                  index=df.index)

# 名稱: (中文標題, 分組結果)
groups = {
    "free": ("免費（原價 = 0）", yes_no(df["Initial price"] == 0)),
    "trading_cards": ("有交換卡牌", yes_no(cats.apply(lambda s: "Steam Trading Cards" in s))),
    "multiplayer": ("有多人模式", yes_no(cats.apply(lambda s: bool(s & MULTI)))),
    "chinese": ("支援中文", yes_no(langs.apply(lambda x: any("Chinese" in i for i in x)))),
    "english": ("支援英文", yes_no(langs.apply(lambda x: any("English" in i for i in x)))),
    "full_audio": ("有完整配音", audio),
}

y = df[TARGET]
for name, (label, group) in groups.items():
    table = y.groupby(group).agg(
        games="size",
        q25=lambda s: s.quantile(.25),
        median="median",
        q75=lambda s: s.quantile(.75),
    )
    table["pct"] = (table["games"] / len(df) * 100).round(2)
    print(f"\n===== {label} =====（時數單位：分鐘）")
    print(table.round(1).to_string())

    # 盒鬚圖不畫「不確定」組
    keys = [k for k in ["No", "Yes"] if k in table.index]
    plt.figure(figsize=(6, 4))
    plt.boxplot([np.log1p(y[group == k]) for k in keys])
    plt.xticks(range(1, len(keys) + 1), [f"{k} (n={(group == k).sum()})" for k in keys])
    plt.title(name)
    plt.ylabel("log1p(Median playtime)")
    plt.tight_layout()
    plt.savefig(OUT / f"box_{name}.png", dpi=120)
    plt.close()

print("\n配音不確定（超過 30 種）筆數：", (audio == "Uncertain").sum())
print("中位時數超過 60,000 分鐘（1,000 小時）筆數：", (y > 60000).sum())
print(f"完成，圖表在：{OUT}")