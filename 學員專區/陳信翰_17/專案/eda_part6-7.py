"""EDA 第 6~7 部分：相關性熱力圖、資料可靠度。只讀 steam_data_clean3.csv"""
import ast
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

plt.rcParams["font.sans-serif"] = ["Microsoft JhengHei"]  # Windows 中文字型
plt.rcParams["axes.unicode_minus"] = False

BASE = Path(__file__).resolve().parent
OUT = BASE / "eda_output"
OUT.mkdir(exist_ok=True)
TARGET = "Median playtime forever"
MAX_AUDIO = 30
MULTI = {"Multi-player", "PvP", "Online PvP", "LAN PvP", "Co-op", "Online Co-op",
        "LAN Co-op", "Shared/Split Screen", "Shared/Split Screen PvP",
        "Shared/Split Screen Co-op", "MMO", "Cross-Platform Multiplayer"}

df = pd.read_csv(BASE / "steam_data_clean3.csv")


def to_list(value):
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
n_lang = langs.apply(len)
n_audio = df["Full audio languages"].apply(lambda v: len(to_list(v)))
released = pd.to_datetime(df["Release date"], errors="coerce", format="mixed")

# ---------- 6. Spearman 相關 ----------
data = pd.DataFrame({
    "原價": df["Initial price"],
    "成就數": df["Achievements"],
    "DLC數": df["DLC count"],
    "文字語言數": n_lang,
    "配音語言數": n_audio,
    "上市天數": (pd.Timestamp("2026-12-14") - released).dt.days,
    "是否免費": (df["Initial price"] == 0).astype(int),
    "交換卡牌": cats.apply(lambda s: int("Steam Trading Cards" in s)),
    "多人模式": cats.apply(lambda s: int(bool(s & MULTI))),
    "支援中文": langs.apply(lambda x: int(any("Chinese" in i for i in x))),
    # 超過 30 種視為不確定（空值），計算時兩兩略過
    "完整配音": pd.Series(np.where(n_audio > MAX_AUDIO, np.nan, n_audio > 0), index=df.index),
    "遊玩時間中位數": df[TARGET],
})
corr = data.corr(method="spearman")
print("\n===== 6. 與遊玩時間中位數的 Spearman 相關 =====")
target_corr = corr["遊玩時間中位數"].drop("遊玩時間中位數")
print(target_corr.sort_values(key=abs, ascending=False).round(3).to_string())

pairs = corr.where(np.triu(np.ones(corr.shape, dtype=bool), k=1)).stack()
print("\n特徵之間 |相關| >= 0.7 的組合：")
high = pairs[(pairs.abs() >= 0.7)].drop("遊玩時間中位數", level=1, errors="ignore")
print(high.round(3).to_string() if len(high) else "無")

fig, ax = plt.subplots(figsize=(11, 9))
image = ax.imshow(corr, cmap="coolwarm", vmin=-1, vmax=1)
ax.set_xticks(range(len(corr)), corr.columns, rotation=45, ha="right")
ax.set_yticks(range(len(corr)), corr.index)
for i in range(len(corr)):
    for j in range(len(corr)):
        value = corr.iat[i, j]
        ax.text(j, i, f"{value:.2f}", ha="center", va="center", fontsize=9,
                color="white" if abs(value) > 0.6 else "black")
fig.colorbar(image)
ax.set_title("各特徵與遊玩時間中位數的 Spearman 相關係數熱力圖")
fig.tight_layout()
fig.savefig(OUT / "heatmap_spearman.png", dpi=200)
plt.close(fig)

# ---------- 7. 資料可靠度 ----------
y = df[TARGET]
info = pd.DataFrame({
    "評價數組別": pd.cut(df["Positive"] + df["Negative"], [-1, 0, 9, 49, 499, np.inf],
                    labels=["0", "1-9", "10-49", "50-499", "500以上"]),
    "y": y,
    "same": df["Average playtime forever"] == y,
    "over": y > 60000,
})
table = info.groupby("評價數組別", observed=False).agg(
    games=("y", "size"),
    q25=("y", lambda s: s.quantile(.25)),
    median=("y", "median"),
    q75=("y", lambda s: s.quantile(.75)),
    same_pct=("same", "mean"),
    over_1000h=("over", "sum"),
    over_pct=("over", "mean"),
)
table["same_pct"] = (table["same_pct"] * 100).round(2)
table["over_pct"] = (table["over_pct"] * 100).round(3)
print("\n===== 7. 依評價數分組（same_pct：平均＝中位數的比例%） =====")
print(table.to_string())

print(f"\n平均＝中位數：{info['same'].sum()} 筆（{info['same'].mean() * 100:.2f}%）")
for label, mask in [("平均＝中位數", info["same"]), ("平均≠中位數", ~info["same"])]:
    print(f"{label}：時數中位數 {y[mask].median():.1f}，超過1000小時 {info.loc[mask, 'over'].sum()} 筆")
print("支援文字語言超過 30 種的筆數：", (n_lang > 30).sum())
print(f"\n完成，熱力圖：{OUT / 'heatmap_spearman.png'}")