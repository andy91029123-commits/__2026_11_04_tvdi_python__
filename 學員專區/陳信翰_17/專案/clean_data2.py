from pathlib import Path
import pandas as pd

folder = Path(__file__).parent
input_path = folder / "steam_data_clean1.csv"
output_path = folder / "steam_data_clean2.csv"

df = pd.read_csv(input_path, encoding="utf-8-sig", low_memory=False,keep_default_na=False, na_values=[""])
print("讀入：", df.shape)

# 1. 刪 8 欄
df = df.drop(columns=[
    "Median playtime two weeks", "Average playtime two weeks",
    "Uses AI", "Last updated", "Discount percent",
    "Required age", "Content descriptors", "Windows",
])

# 2. 原價：有原始值就保留，缺值才回推
price = pd.to_numeric(df["Price"], errors="coerce")
discount = pd.to_numeric(df["Discount"], errors="coerce")
original = pd.to_numeric(df["Initial price"], errors="coerce")

valid = (discount >= 0) & (discount < 100)
estimated = (price / (1 - discount.where(valid) / 100)).round(2)

df["Initial price"] = original.fillna(estimated)

df["price_source"] = "缺值"
df.loc[estimated.notna(), "price_source"] = "回推"
df.loc[original.notna(), "price_source"] = "原始"

# 3. 只留 Categories 有 Single-player
single = df["Categories"].fillna("").apply(
    lambda s: "Single-player" in [x.strip() for x in str(s).split(",")]
)
df = df[single]

print("單人篩選後：", len(df), "，其中免費：", (pd.to_numeric(df["Price"], errors="coerce") == 0).sum())
print("原價來源：")
print(df["price_source"].value_counts())

df.to_csv(output_path, index=False, encoding="utf-8-sig")
print("完成：", df.shape, "->", output_path)