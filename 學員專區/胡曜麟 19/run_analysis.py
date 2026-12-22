
import pandas as pd
from pathlib import Path

# 1. 找到專題資料夾中的 CSV
project_folder = Path(__file__).parent
file_path = project_folder / "data" / "gold_oil_fx_monthly_2000_2025.csv"

# 2. 讀取資料
df = pd.read_csv(file_path, parse_dates=["date"])

# 3. 顯示基本資料
print("===== 黃金、原油與匯率專題 =====")

print("\n【資料前五筆】")
print(df.head())

print("\n【資料基本資訊】")
print(df.info())

print("\n【資料統計摘要】")
print(df.describe())

# 4. 檢查資料筆數與缺漏
print("\n【資料品質檢查】")
print("總資料筆數：", len(df))
print("缺漏值數量：", df.isnull().sum().sum())
print("重複資料筆數：", df.duplicated().sum())

print("\n===== 程式執行完成 =====")
