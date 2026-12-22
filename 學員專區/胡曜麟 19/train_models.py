
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path
import joblib

from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score


# =====================================
# 1. 設定資料路徑
# =====================================

project_folder = Path(__file__).parent

data_path = (
    project_folder
    / "outputs"
    / "prepared_ml_dataset.csv"
)

output_folder = project_folder / "outputs"
model_folder = project_folder / "models"

output_folder.mkdir(exist_ok=True)
model_folder.mkdir(exist_ok=True)


# =====================================
# 2. 讀取機器學習資料
# =====================================

df = pd.read_csv(data_path, parse_dates=["date", "target_date"])

features = [
    "gold_price",
    "wti_price",
    "exchange_rate",
    "gold_return",
    "wti_return",
    "fx_return"
]

target = "target_gold_price"

X = df[features]
y = df[target]


# =====================================
# 3. 按照時間順序切分資料
# =====================================

split_index = int(len(df) * 0.8)

X_train = X.iloc[:split_index]
X_test = X.iloc[split_index:]

y_train = y.iloc[:split_index]
y_test = y.iloc[split_index:]

test_dates = df["target_date"].iloc[split_index:]

print("===== 資料切分結果 =====")
print("總資料筆數：", len(df))
print("訓練資料：", len(X_train))
print("測試資料：", len(X_test))
print("訓練目標最後月份：", df["target_date"].iloc[split_index - 1])
print("測試目標第一月份：", test_dates.iloc[0])


# =====================================
# 4. 建立 Linear Regression 模型
# =====================================

linear_model = Pipeline([
    ("scaler", StandardScaler()),
    ("model", LinearRegression())
])

linear_model.fit(X_train, y_train)

linear_pred = linear_model.predict(X_test)


# =====================================
# 5. 建立 Random Forest 模型
# =====================================

forest_model = RandomForestRegressor(
    n_estimators=300,
    min_samples_leaf=2,
    random_state=42
)

forest_model.fit(X_train, y_train)

forest_pred = forest_model.predict(X_test)


# =====================================
# 6. 建立簡單預測基準
# =====================================

# 假設下一個月黃金價格與當月相同
baseline_pred = X_test["gold_price"].to_numpy()


# =====================================
# 7. 評估模型
# =====================================

def evaluate_model(name, actual, predicted):

    mae = mean_absolute_error(actual, predicted)

    rmse = mean_squared_error(
        actual,
        predicted
    ) ** 0.5

    r2 = r2_score(actual, predicted)

    return {
        "Model": name,
        "MAE": mae,
        "RMSE": rmse,
        "R2": r2
    }


results = []

results.append(
    evaluate_model("Baseline", y_test, baseline_pred)
)

results.append(
    evaluate_model("Linear Regression", y_test, linear_pred)
)

results.append(
    evaluate_model("Random Forest", y_test, forest_pred)
)

results_df = pd.DataFrame(results)


# =====================================
# 8. 顯示評估結果
# =====================================

print("\n===== 模型評估結果 =====")
print(results_df.round(3).to_string(index=False))


# =====================================
# 9. 儲存模型評估結果
# =====================================

results_df.to_csv(
    output_folder / "model_comparison.csv",
    index=False,
    encoding="utf-8-sig"
)


# =====================================
# 10. 儲存每個月份的預測結果
# =====================================

predictions_df = pd.DataFrame({
    "date": test_dates,
    "actual_gold_price": y_test.to_numpy(),
    "baseline_prediction": baseline_pred,
    "linear_prediction": linear_pred,
    "random_forest_prediction": forest_pred
})

predictions_df.to_csv(
    output_folder / "model_predictions.csv",
    index=False,
    encoding="utf-8-sig"
)


# =====================================
# 11. 繪製實際價格與預測價格
# =====================================

plt.figure(figsize=(14, 7))

plt.plot(
    test_dates,
    y_test,
    label="Actual Gold Price",
    linewidth=2
)

plt.plot(
    test_dates,
    linear_pred,
    label="Linear Regression"
)

plt.plot(
    test_dates,
    forest_pred,
    label="Random Forest"
)

plt.plot(
    test_dates,
    baseline_pred,
    label="Baseline",
    linestyle="--"
)

plt.title("Actual vs Predicted Gold Prices")
plt.xlabel("Date")
plt.ylabel("Gold Price (USD / Troy Ounce)")
plt.legend()
plt.grid(alpha=0.3)
plt.tight_layout()

plt.savefig(
    output_folder / "model_predictions.png",
    dpi=300,
    bbox_inches="tight"
)

plt.show()


# =====================================
# 12. 儲存訓練完成的模型
# =====================================

joblib.dump(
    linear_model,
    model_folder / "linear_regression.pkl"
)

joblib.dump(
    forest_model,
    model_folder / "random_forest.pkl"
)


# =====================================
# 13. 顯示完成訊息
# =====================================

print("\n===== 模型訓練完成 =====")
print("模型已儲存至 models 資料夾")
print("預測結果已儲存至 outputs 資料夾")
