
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path

# 1. 讀取專題資料
project_folder = Path(__file__).parent
file_path = project_folder / "data" / "gold_oil_fx_monthly_2000_2025.csv"

df = pd.read_csv(file_path, parse_dates=["date"])

# 2. 設定中文字型
plt.rcParams["font.sans-serif"] = [
    "Microsoft JhengHei",
    "SimHei",
    "Arial"
]
plt.rcParams["axes.unicode_minus"] = False

# 3. 建立三張上下排列的圖表
fig, axes = plt.subplots(3, 1, figsize=(14, 12), sharex=True)

# 黃金價格
axes[0].plot(
    df["date"],
    df["gold_usd_per_troy_oz"],
    label="Gold",
    color="gold"
)
axes[0].set_title("Gold Price (2000-2025)")
axes[0].set_ylabel("USD / Troy Ounce")
axes[0].legend()
axes[0].grid(True, alpha=0.3)

# WTI 原油價格
axes[1].plot(
    df["date"],
    df["wti_usd_per_barrel"],
    label="WTI Crude Oil",
    color="steelblue"
)
axes[1].set_title("WTI Crude Oil Price (2000-2025)")
axes[1].set_ylabel("USD / Barrel")
axes[1].legend()
axes[1].grid(True, alpha=0.3)

# 新台幣兌美元匯率
axes[2].plot(
    df["date"],
    df["twd_per_usd"],
    label="TWD / USD",
    color="seagreen"
)
axes[2].set_title("USD / TWD Exchange Rate (2000-2025)")
axes[2].set_ylabel("TWD / USD")
axes[2].set_xlabel("Year")
axes[2].legend()
axes[2].grid(True, alpha=0.3)

# 4. 調整圖表版面
plt.tight_layout()

# 5. 儲存圖表
output_folder = project_folder / "outputs"
output_folder.mkdir(exist_ok=True)

plt.savefig(
    output_folder / "gold_oil_fx_trend.png",
    dpi=300,
    bbox_inches="tight"
)

# 6. 顯示圖表
plt.show()

print("三種資料的價格走勢圖已完成！")
print("圖表已儲存至 outputs 資料夾。")
