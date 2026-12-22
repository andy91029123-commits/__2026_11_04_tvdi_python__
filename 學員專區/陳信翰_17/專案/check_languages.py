import ast
import pandas as pd

df = pd.read_csv("steam_data_clean3.csv", encoding="utf-8-sig")

def to_list(x):
    if pd.isna(x):
        return []
    try:
        return ast.literal_eval(x)          # 格式如 ['English', 'French']
    except (ValueError, SyntaxError):
        return [s.strip() for s in str(x).split(",") if s.strip()]

langs = df["Supported languages"].apply(to_list)
df["lang_count"] = langs.apply(lambda v: len(set(v)))

print("=== 基本統計 ===")
print(df["lang_count"].describe().round(2))

print("\n=== 區間分布 ===")
bins = [-1, 0, 1, 5, 10, 20, 30, 50, 80, 102, float("inf")]
labels = ["0", "1", "2-5", "6-10", "11-20", "21-30", "31-50", "51-80", "81-102", "103以上"]
table = pd.cut(df["lang_count"], bins=bins, labels=labels).value_counts(sort=False)
print(pd.DataFrame({"款數": table, "比例%": (table / len(df) * 100).round(2)}))

high = df[df["lang_count"] > 50]
print(f"\n=== 超過 50 種：{len(high)} 款 ===")
print(high["lang_count"].value_counts().sort_index())

cols = [c for c in ["AppID", "Name", "lang_count"] if c in df.columns]
print("\n=== 抽樣 10 款供核對 ===")
print(high[cols].sample(min(10, len(high)), random_state=42).to_string(index=False))