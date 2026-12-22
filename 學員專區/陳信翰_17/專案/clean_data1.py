from pathlib import Path
import pandas as pd

folder = Path(__file__).parent
input_path = folder / "steam_data_noclean.csv"
output_path = folder / "steam_data_clean1.csv"

# 只把空字串當缺值，避免叫 "None"、"NA" 的遊戲被誤判成空白
df = pd.read_csv(input_path, encoding="utf-8-sig", low_memory=False,keep_default_na=False, na_values=[""])
print("原始：", df.shape)

# 1. 重複的 AppID、名稱空白
dup = df["AppID"].duplicated()
empty_name = df["Name"].fillna("").astype(str).str.strip() == ""
print("重複 AppID：", dup.sum())
print("名稱空白：", empty_name.sum())
df = df[~dup & ~empty_name]
print("步驟1後：", len(df))

# 2. 只留支援 Windows
df = df[df["Windows"].astype(str).str.strip().str.lower() == "true"]
print("步驟2後：", len(df), "，其中免費：", (df["Price"] == 0).sum())

# 3. 刪掉遊玩時間中位數為 0 或缺值
df = df[pd.to_numeric(df["Median playtime forever"], errors="coerce") > 0]
print("步驟3後：", len(df), "，其中免費：", (df["Price"] == 0).sum())

# 4. 刪掉 18 欄
drop_cols = [
    "About the game", "Reviews", "Header image", "Website",
    "Support url", "Support email", "Mac", "Linux",
    "Metacritic score", "Metacritic url", "User score", "Score rank",
    "Notes", "Developers", "Publishers", "Screenshots",
    "Movies", "AI disclosure",
]
df = df.drop(columns=drop_cols)

df.to_csv(output_path, index=False, encoding="utf-8-sig")
print("完成：", df.shape, "->", output_path)