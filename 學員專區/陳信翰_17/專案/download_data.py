from pathlib import Path
from datasets import load_dataset

# 存在和這支程式同一個資料夾
output_path = Path(__file__).parent / "steam_data_noclean.csv"

# 下載完整資料集（全部列、全部欄，不做任何清理）
dataset = load_dataset("FronkonGames/steam-games-dataset", split="train")
df = dataset.to_pandas()

# utf-8-sig：讓 Excel 打開時中文不亂碼
df.to_csv(output_path, index=False, encoding="utf-8-sig")

print("存檔位置：", output_path)
print("列數、欄數：", df.shape)
print("欄位名稱：", df.columns.tolist())