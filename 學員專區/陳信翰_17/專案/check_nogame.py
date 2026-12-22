"""只挑出疑似非遊戲的清單，不修改、不刪除 steam_data_clean3.csv"""
import pandas as pd

df = pd.read_csv("steam_data_clean3.csv", encoding="utf-8-sig")

SOFTWARE = {"Utilities", "Photo Editing", "Video Production", "Audio Production",
            "Web Publishing", "Software Training", "Game Development",
            "Animation & Modeling", "Design & Illustration", "Accounting", "Movie"}
GAME = {"Action", "Adventure", "Racing", "RPG", "Simulation", "Sports",
        "Strategy", "Massively Multiplayer"}


def to_set(x):
    if pd.isna(x):
        return set()
    items = str(x).strip().strip("[]").split(",")
    return {i.strip().strip("'\"") for i in items} - {""}


def classify(g):
    if g & SOFTWARE:
        return "2_軟體與遊戲混合" if g & GAME else "1_軟體(建議排除)"
    if "Education" in g and g <= {"Education", "Indie", "Casual"}:
        return "3_只有Education"
    return "0_遊戲"


genres = df["Genres"].apply(to_set)
df["分組"] = genres.apply(classify)

print("=== 各組款數 ===")
print(df["分組"].value_counts().sort_index().to_string())

flagged = df[df["分組"] != "0_遊戲"]
cols = [c for c in ["分組", "AppID", "Name", "Genres", "Median playtime forever"] if c in df.columns]
flagged[cols].sort_values(["分組", "Median playtime forever"], ascending=[True, False]) \
    .to_csv("non_game_list.csv", index=False, encoding="utf-8-sig")

for name, part in flagged.groupby("分組"):
    print(f"\n=== {name}：隨機抽 10 款 ===")
    show = [c for c in ["Name", "Genres"] if c in part.columns]
    print(part[show].sample(min(10, len(part)), random_state=42).to_string(index=False))

print("\n完整名單：non_game_list.csv")