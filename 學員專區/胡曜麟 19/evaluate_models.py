
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path

# =====================================
# 1. 設定資料路徑
# =====================================

project_folder = Path(__file__).parent

input_path = (
    project_folder
    / "outputs"
    / "model_predictions.csv"
)

output_folder = project_folder / "outputs"
output_folder.mkdir(exist_ok=True)

# =====================================
# 2. 讀取模型預測結果
# =====================================

df = pd.read_csv(input_path, parse_dates=["date"])

# =====================================
# 3. 計算各模型預測誤差
# =====================================

models = {
    "Baseline": "baseline_prediction",
    "Linear Regression": "linear_prediction",
    "Random Forest": "random_forest_prediction"
}

for model_name, column in models.items():

    # 預測誤差
    df[f"{model_name}_error"] = (
        df["actual_gold_price"] - df[column]
    )

    # 絕對誤差
    df[f"{model_name}_absolute_error"] = (
        df[f"{model_name}_error"].abs()
    )

    # 百分比誤差
    df[f"{model_name}_percentage_error"] = (
        df[f"{model_name}_absolute_error"]
        / df["actual_gold_price"]
        * 100
    )

# =====================================
# 4. 計算黃金實際漲跌方向
# =====================================

# baseline_prediction 代表上個月已知的黃金價格
previous_price = df["baseline_prediction"]

actual_change = (
    df["actual_gold_price"] - previous_price
)

linear_change = (
    df["linear_prediction"] - previous_price
)

forest_change = (
    df["random_forest_prediction"] - previous_price
)

# 比較模型預測方向是否與實際方向一致
df["linear_direction_correct"] = (
    np.sign(actual_change) == np.sign(linear_change)
)

df["forest_direction_correct"] = (
    np.sign(actual_change) == np.sign(forest_change)
)

# =====================================
# 5. 顯示整體誤差比較
# =====================================

print("===== 整體預測誤差分析 =====")

for model_name in models:

    mae = df[f"{model_name}_absolute_error"].mean()

    mape = df[f"{model_name}_percentage_error"].mean()

    print(f"\n{model_name}")
    print(f"平均絕對誤差 MAE：{mae:.3f}")
    print(f"平均百分比誤差：{mape:.2f}%")

print("\n===== 漲跌方向判斷 =====")

print(
    "Linear Regression：",
    f"{df['linear_direction_correct'].mean() * 100:.2f}%"
)

print(
    "Random Forest：",
    f"{df['forest_direction_correct'].mean() * 100:.2f}%"
)

# =====================================
# 6. 找出預測誤差最大的月份
# =====================================

print("\n===== Linear Regression 誤差最大的月份 =====")

worst_months = df.nlargest(
    10,
    "Linear Regression_absolute_error"
)

print(
    worst_months[
        [
            "date",
            "actual_gold_price",
            "linear_prediction",
            "Linear Regression_absolute_error"
        ]
    ].to_string(index=False)
)

# =====================================
# 7. 按照年份統計預測誤差
# =====================================

df["year"] = df["date"].dt.year

yearly_summary = df.groupby("year").agg(
    linear_MAE=(
        "Linear Regression_absolute_error",
        "mean"
    ),
    forest_MAE=(
        "Random Forest_absolute_error",
        "mean"
    ),
    baseline_MAE=(
        "Baseline_absolute_error",
        "mean"
    ),
    sample_count=(
        "actual_gold_price",
        "count"
    )
).reset_index()

print("\n===== 每年預測誤差 =====")
print(yearly_summary.round(2).to_string(index=False))

# =====================================
# 8. 儲存詳細分析結果
# =====================================

df.to_csv(
    output_folder / "evaluation_details.csv",
    index=False,
    encoding="utf-8-sig"
)

yearly_summary.to_csv(
    output_folder / "yearly_error_summary.csv",
    index=False,
    encoding="utf-8-sig"
)

# =====================================
# 9. 繪製每月預測誤差
# =====================================

plt.figure(figsize=(14, 6))

plt.plot(
    df["date"],
    df["Linear Regression_absolute_error"],
    label="Linear Regression"
)

plt.plot(
    df["date"],
    df["Random Forest_absolute_error"],
    label="Random Forest"
)

plt.plot(
    df["date"],
    df["Baseline_absolute_error"],
    label="Baseline",
    alpha=0.7
)

plt.title("Monthly Prediction Absolute Error")
plt.xlabel("Date")
plt.ylabel("Absolute Error (USD / Troy Ounce)")
plt.legend()
plt.grid(alpha=0.3)
plt.tight_layout()

plt.savefig(
    output_folder / "prediction_error_trend.png",
    dpi=300,
    bbox_inches="tight"
)

plt.show()

# =====================================
# 10. 繪製每年平均誤差
# =====================================

plt.figure(figsize=(12, 6))

plt.plot(
    yearly_summary["year"],
    yearly_summary["linear_MAE"],
    marker="o",
    label="Linear Regression"
)

plt.plot(
    yearly_summary["year"],
    yearly_summary["forest_MAE"],
    marker="o",
    label="Random Forest"
)

plt.plot(
    yearly_summary["year"],
    yearly_summary["baseline_MAE"],
    marker="o",
    label="Baseline"
)

plt.title("Yearly Average Prediction Error")
plt.xlabel("Year")
plt.ylabel("MAE (USD / Troy Ounce)")
plt.legend()
plt.grid(alpha=0.3)
plt.tight_layout()

plt.savefig(
    output_folder / "yearly_error_comparison.png",
    dpi=300,
    bbox_inches="tight"
)

plt.show()

print("\n===== 模型誤差分析完成 =====")
print("詳細結果已儲存至 outputs 資料夾")
