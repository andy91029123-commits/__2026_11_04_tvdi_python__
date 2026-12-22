"""特徵工程 + 建模（版本 A–E）。放在 tvdi_project 資料夾執行；不會改動原始 CSV。"""
from collections import Counter
from pathlib import Path

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import train_test_split

plt.rcParams["font.sans-serif"] = ["Microsoft JhengHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False
OUT = Path("model_output_v3")
OUT.mkdir(exist_ok=True)

df = pd.read_csv("steam_data_clean3.csv", encoding="utf-8-sig")

# 排除非遊戲：純軟體（第 1 組）+ 人工判斷的 8 款；不改原始 CSV
flag = pd.read_csv("non_game_list.csv", encoding="utf-8-sig")
MANUAL = [1812620, 798810, 388080, 954280, 235900, 779960, 877850, 652150]
drop_ids = set(flag.loc[flag["分組"].str.startswith("1_"), "AppID"]) | set(MANUAL)
before = len(df)
df = df[~df["AppID"].isin(drop_ids)].reset_index(drop=True)
print(f"排除非遊戲 {before - len(df)} 款，剩 {len(df)} 款")


def col(name):
    """欄位名稱比對（忽略大小寫、空格、底線）"""
    norm = lambda s: s.lower().replace(" ", "").replace("_", "")
    for c in df.columns:
        if norm(c) == norm(name):
            return df[c]
    raise KeyError(f"找不到欄位 {name}，現有欄位：{list(df.columns)}")


def to_list(x):
    """把清單文字拆成名稱（不用 literal_eval，避免 K'iche' 這類撇號出錯）"""
    if pd.isna(x):
        return []
    s = str(x).strip()
    is_dict = s.startswith("{")
    if s.startswith(("[", "{")):
        s = s[1:-1]
    items = s.split(",")
    if is_dict:                       # {'標籤': 票數} 只取名稱
        items = [i.rsplit(":", 1)[0] for i in items]
    items = [i.strip().strip("'\"").strip() for i in items]
    return [i for i in items if i]


genres = col("Genres").apply(to_list).apply(set)
cats = col("Categories").apply(to_list).apply(set)
tags = col("Tags").apply(to_list).apply(set)
langs = col("Supported languages").apply(to_list).apply(set)
audio = col("Full audio languages").apply(to_list)

y_raw = col("Median playtime forever")
y = np.log1p(y_raw)

# 全部版本共用同一次切分
train_idx, test_idx = train_test_split(df.index, test_size=0.2, random_state=42)


def dummies(series, names, prefix):
    return pd.DataFrame({f"{prefix}_{n}": series.apply(lambda s: int(n in s)) for n in names},
                        index=df.index)


genre_names = sorted(set().union(*genres))
cat_names = sorted(c for c in set().union(*cats) if c.lower() != "single-player")
skip = {g.lower() for g in genre_names} | {"singleplayer"}
tag_count = Counter(t for s in tags.loc[train_idx] for t in s if t.lower() not in skip)
tag_names = [t for t, _ in tag_count.most_common(30)]

num = pd.DataFrame(index=df.index)
num["原價"] = col("Initial price")
num["是否免費"] = (num["原價"] == 0).astype(int)
release = pd.to_datetime(col("Release date"), errors="coerce", format="mixed")
num["上架天數"] = (pd.Timestamp("2026-12-14") - release).dt.days
num["DLC數"] = col("DLC count")
num["成就數"] = col("Achievements")
# v3：偏態數值特徵取 log1p（「是否免費」已先用原價算好）
for c in ["原價", "DLC數", "成就數"]:
    num[c] = np.log1p(num[c])
n_lang = langs.apply(len)
abnormal = (n_lang >= 100) | (n_lang == 0)
num["語言數"] = n_lang.where(~abnormal)
num["語言數異常"] = abnormal.astype(int)
num["支援中文"] = langs.apply(lambda s: int(any("Chinese" in v for v in s)))
num["完整配音"] = audio.apply(lambda v: int(len(v) > 0))

X_all = pd.concat([num, dummies(genres, genre_names, "類型"),
                dummies(tags, tag_names, "標籤"),
                dummies(cats, cat_names, "功能")], axis=1)

reviews = col("Positive") + col("Negative")
not_extreme = y_raw <= 60000      # 1,000 小時 = 60,000 分鐘
enough_reviews = reviews >= 50
all_rows = pd.Series(True, index=df.index)
card_cols = [c for c in X_all.columns if "trading cards" in c.lower()]

versions = {
    "A 全部": (all_rows, []),
    "B 排除>1000小時": (not_extreme, []),
    "C 評價>=50": (enough_reviews, []),
    "D 無卡牌": (all_rows, card_cols),
    "E B+C": (not_extreme & enough_reviews, []),
}

results, top10 = [], {}
for name, (mask, drop) in versions.items():
    print(f"\n執行版本 {name} ...", flush=True)
    tr = [i for i in train_idx if mask[i]]
    te = [i for i in test_idx if mask[i]]
    X = X_all.drop(columns=drop)
    fill = X.loc[tr].median()                 # 中位數只用訓練集計算
    X_tr, X_te = X.loc[tr].fillna(fill), X.loc[te].fillna(fill)

    models = {
        "線性迴歸": LinearRegression(),
        "隨機森林": RandomForestRegressor(n_estimators=300, min_samples_leaf=5,
                                    random_state=42, n_jobs=-1),
    }
    for m_name, model in models.items():
        model.fit(X_tr, y.loc[tr])
        pred = model.predict(X_te)
        results.append({
            "版本": name, "模型": m_name, "訓練筆數": len(tr), "測試筆數": len(te),
            "R2_訓練": r2_score(y.loc[tr], model.predict(X_tr)),
            "R2_測試": r2_score(y.loc[te], pred),
            "MAE_log": mean_absolute_error(y.loc[te], pred),
            "MAE_分鐘": mean_absolute_error(y_raw.loc[te], np.expm1(pred)),
        })

    rf = models["隨機森林"]
    perm = permutation_importance(rf, X_te, y.loc[te], n_repeats=5,
                                random_state=42, scoring="r2")
    imp = pd.Series(perm.importances_mean, index=X.columns).sort_values(ascending=False)
    top10[name] = imp.head(10).index.tolist()

    plt.figure(figsize=(9, 7))
    imp.head(15)[::-1].plot.barh()
    plt.title(f"隨機森林重要特徵（{name}）")
    plt.xlabel("打亂該特徵後 R² 下降量")
    plt.tight_layout()
    plt.savefig(OUT / f"importance_{name[0]}.png", dpi=200)
    plt.close()

    if name.startswith("A"):
        coef = pd.Series(models["線性迴歸"].coef_, index=X.columns).sort_values()
        coef.to_csv(OUT / "linear_coef_A.csv", header=["係數"], encoding="utf-8-sig")
        joblib.dump({"model": rf, "columns": list(X.columns), "fill": fill},
                    OUT / "model_A.joblib", compress=3)
        print("\n類型的線性迴歸係數（正：遊玩時間較長）")
        print(coef[coef.index.str.startswith("類型_")].round(3).to_string())

res = pd.DataFrame(results).round(3)
res.to_csv(OUT / "results.csv", index=False, encoding="utf-8-sig")
print("\n=== 結果對照 ===")
print(res.to_string(index=False))
top = pd.DataFrame({k: pd.Series(v) for k, v in top10.items()}, index=range(10))
top.to_csv(OUT / "top10.csv", index=False, encoding="utf-8-sig")
print("\n=== 各版本前 10 重要特徵 ===")
print(top.to_string(index=False))
print(f"\n卡牌欄位：{card_cols if card_cols else '找不到，D 版等同 A 版'}")
print("完成，檔案在 model_output_v3 資料夾")