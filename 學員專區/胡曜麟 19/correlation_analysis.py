
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path

# 1. 讀取專題資料
project_folder = Path(__file__).parent

file_path = (
    project_folder
    / "data"
    / "gold_oil_fx_monthly_2000_2025.csv"
)

df = pd.read_csv(file_path, parse_dates=["date"])

# 2. 指定要分析的三個欄位
columns = [
    "gold_usd_per_troy_oz",
    "wti_usd_per_barrel",
    "twd_per_usd"
]

# 設定顯示名稱
labels = [
    "Gold",
    "WTI Oil",
    "TWD / USD"
]

# 3. 計算價格水準相關係數
price_corr = df[columns].corr(method="pearson")

print("===== 價格水準相關性 =====")
print(price_corr.round(3))

# 4. 計算每月變動率
monthly_change = df[columns].pct_change().dropna()

# 5. 計算每月變動率相關係數
change_corr = monthly_change.corr(method="pearson")

print("\n===== 每月變動率相關性 =====")
print(change_corr.round(3))

# 6. 儲存相關係數結果
output_folder = project_folder / "outputs"
output_folder.mkdir(exist_ok=True)

price_corr.to_csv(
    output_folder / "price_level_correlation.csv",
    encoding="utf-8-sig"
)

change_corr.to_csv(
    output_folder / "monthly_change_correlation.csv",
    encoding="utf-8-sig"
)

# 7. 繪製每月變動率相關性熱圖
plt.rcParams["font.sans-serif"] = [
    "Microsoft JhengHei",
    "SimHei",
    "Arial"
]
plt.rcParams["axes.unicode_minus"] = False

plt.figure(figsize=(9, 7))

sns.heatmap(
    change_corr,
    annot=True,
    cmap="RdBu_r",
    vmin=-1,
    vmax=1,
    center=0,
    fmt=".2f",
    xticklabels=labels,
    yticklabels=labels
)

plt.title("Monthly Percentage Change Correlation")
plt.tight_layout()

plt.savefig(
    output_folder / "correlation_heatmap.png",
    dpi=300,
    bbox_inches="tight"
)

plt.show()

print("\n===== 相關性分析完成 =====")
print("每月變動率分析筆數：", len(monthly_change))
print("分析結果已儲存至 outputs 資料夾")
