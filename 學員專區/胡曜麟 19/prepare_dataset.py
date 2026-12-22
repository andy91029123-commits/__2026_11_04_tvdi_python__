
import pandas as pd
from pathlib import Path

# 1. 找到專題資料夾
project_folder = Path(__file__).parent

file_path = (
    project_folder
    / "data"
    / "gold_oil_fx_monthly_2000_2025.csv"
)

# 2. 讀取原始資料
df = pd.read_csv(file_path, parse_dates=["date"])

# 3. 確認日期順序
df = df.sort_values("date").reset_index(drop=True)

# 4. 建立每月漲跌幅
df["gold_return"] = df["gold_usd_per_troy_oz"].pct_change(fill_method=None)
df["wti_return"] = df["wti_usd_per_barrel"].pct_change(fill_method=None)
df["fx_return"] = df["twd_per_usd"].pct_change(fill_method=None)

# 5. 建立下一個月的黃金價格
df["target_gold_price"] = df["gold_usd_per_troy_oz"].shift(-1)

# 6. 建立下一個月的日期
df["target_date"] = df["date"].shift(-1)

# 7. 選擇模型需要的欄位
features = [
    "gold_usd_per_troy_oz",
    "wti_usd_per_barrel",
    "twd_per_usd",
    "gold_return",
    "wti_return",
    "fx_return"
]

target = [
    "target_gold_price"
]

# 8. 建立機器學習資料集
ml_data = df[
    ["date"] + features + ["target_date"] + target
].dropna().copy()

# 9. 整理欄位名稱
ml_data = ml_data.rename(columns={
    "gold_usd_per_troy_oz": "gold_price",
    "wti_usd_per_barrel": "wti_price",
    "twd_per_usd": "exchange_rate"
})

# 10. 儲存資料集
output_folder = project_folder / "outputs"
output_folder.mkdir(exist_ok=True)

output_path = output_folder / "prepared_ml_dataset.csv"

ml_data.to_csv(
    output_path,
    index=False,
    encoding="utf-8-sig"
)

# 11. 顯示檢查結果
print("===== 機器學習資料集建立完成 =====")

print("\n【資料前五筆】")
print(ml_data.head())

print("\n【資料筆數】")
print("總筆數：", len(ml_data))

print("\n【欄位名稱】")
print(ml_data.columns.tolist())

print("\n【缺漏值檢查】")
print(ml_data.isnull().sum())

print("\n【資料日期範圍】")
print("輸入資料起點：", ml_data["date"].min())
print("預測目標終點：", ml_data["target_date"].max())

print("\n資料已儲存至：", output_path)
