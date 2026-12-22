"""從 clean2 產生 clean3：只補 20 筆缺原價，clean2 不會被修改"""
from pathlib import Path

import pandas as pd

BASE = Path(__file__).resolve().parent
MANUAL = {"282800": "6.99", "1200580": "4.99", "460960": "2.99"}  # 2026-12-15 人工查詢

# 全部當文字讀入，避免日期、數字格式被改掉
df = pd.read_csv(BASE / "steam_data_clean2.csv", dtype=str, keep_default_na=False)

print(df["price_source"].value_counts().to_string())
missing = df["price_source"] == "缺值"
manual = missing & df["AppID"].isin(MANUAL.keys())
assumed = missing & ~df["AppID"].isin(MANUAL.keys())
if missing.sum() != 20 or manual.sum() != 3 or (df.loc[assumed, "Price"] == "").any():
    raise SystemExit(f"資料和預期不同（missing={missing.sum()}，manual={manual.sum()}），未存檔")

df.loc[manual, "Initial price"] = df.loc[manual, "AppID"].map(MANUAL)
df.loc[manual, "price_source"] = "manual"
df.loc[assumed, "Initial price"] = df.loc[assumed, "Price"]
df.loc[assumed, "price_source"] = "assumed_from_price"
df.loc[missing & (df["Discount"] == ""), "Discount"] = "0"

df.to_csv(BASE / "steam_data_clean3.csv", index=False, encoding="utf-8-sig")

print("總筆數：", len(df))
print(df["price_source"].value_counts().to_string())
print("原價仍空白：", (df["Initial price"] == "").sum())