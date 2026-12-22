import json
from pathlib import Path

import altair as alt
import joblib
import pandas as pd
import streamlit as st

# ==========================================
# Page Config
# ==========================================
st.set_page_config(
    page_title="收容所動物領養與長期滯留預測系統",
    page_icon=":material/pets:",
    layout="wide",
    initial_sidebar_state="expanded",
)


BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = BASE_DIR / "Pet_Adoption_Cleaned_Test.csv"
MODEL_DIR = BASE_DIR / "models"
ADOPTED_MODEL_PATH = MODEL_DIR / "adopted_pipeline.joblib"
LONG_STAY_MODEL_PATH = MODEL_DIR / "long_stay_pipeline.joblib"
METADATA_PATH = MODEL_DIR / "model_metadata.json"

WEEKDAY_MAP = {
    0: "週一 (0)",
    1: "週二 (1)",
    2: "週三 (2)",
    3: "週四 (3)",
    4: "週五 (4)",
    5: "週六 (5)",
    6: "週日 (6)",
}


# ==========================================
# Cached Loaders
# ==========================================
@st.cache_resource(max_entries=2)
def load_models():
    adopted_pipe = joblib.load(ADOPTED_MODEL_PATH)
    long_stay_pipe = joblib.load(LONG_STAY_MODEL_PATH)
    return adopted_pipe, long_stay_pipe


@st.cache_data
def load_metadata() -> dict:
    return json.loads(METADATA_PATH.read_text(encoding="utf-8"))


@st.cache_data
def load_dataset() -> pd.DataFrame:
    df = pd.read_csv(DATA_PATH)
    df["age_group"] = pd.cut(
        df["age_intake_years"],
        bins=[-0.1, 0.5, 1.0, 3.0, 7.0, 30.0],
        labels=["<=0.5歲", "0.5~1歲", "1~3歲", "3~7歲", ">7歲"],
    )
    return df


@st.cache_data
def get_feature_options(df: pd.DataFrame) -> dict:
    return {
        "animal_type": sorted(df["animal_type"].dropna().unique().tolist()),
        "intake_type": sorted(df["intake_type"].dropna().unique().tolist()),
        "sex_upon_intake": sorted(df["sex_upon_intake"].dropna().unique().tolist()),
        "intake_condition": sorted(df["intake_condition"].dropna().unique().tolist()),
        "breed": df["breed"].value_counts().index.tolist(),
        "color": df["color"].value_counts().index.tolist(),
    }


def render_prediction_badge(prob: float, threshold: float, positive_label: str, negative_label: str, high_is_good: bool):
    is_pos = prob >= threshold
    if is_pos:
        if high_is_good:
            st.success(f"預測結果：**{positive_label}**（機率 {prob:.1%}，閾值 {threshold:.1%}）", icon=":material/check_circle:")
        else:
            st.warning(f"預測結果：**{positive_label}**（機率 {prob:.1%}，閾值 {threshold:.1%}）", icon=":material/warning:")
    else:
        if high_is_good:
            st.warning(f"預測結果：**{negative_label}**（機率 {prob:.1%}，閾值 {threshold:.1%}）", icon=":material/info:")
        else:
            st.success(f"預測結果：**{negative_label}**（機率 {prob:.1%}，閾值 {threshold:.1%}）", icon=":material/check_circle:")


# ==========================================
# Load Resources
# ==========================================
if not (ADOPTED_MODEL_PATH.exists() and LONG_STAY_MODEL_PATH.exists() and METADATA_PATH.exists()):
    st.error("找不到匯出的模型檔案或中繼資料，請先執行 `pet_adoption_mlops.ipynb` 完成模型訓練與匯出。", title="模型資源缺失")
    st.stop()

adopted_model, long_stay_model = load_models()
metadata = load_metadata()
df = load_dataset()
options = get_feature_options(df)

ADOPTED_THRESHOLD = float(metadata.get("decision_thresholds", {}).get(
    "Adopted", metadata["models"]["Adopted"].get("decision_threshold", 0.5)
))
LONG_STAY_THRESHOLD = float(metadata.get("decision_thresholds", {}).get(
    "Long_Stay", metadata["models"]["Long_Stay"].get("decision_threshold", 0.5)
))

CV_INFO = metadata.get("cv_strategy", {})
CV_SELECTION = CV_INFO.get("model_selection", "GroupKFold（依 animal_id）")
CV_TUNING = CV_INFO.get("hyperparameter_tuning", "GroupKFold（依 animal_id）")
CV_THRESHOLD = CV_INFO.get("threshold_optimization", CV_TUNING)
SPLIT_STRATEGY = metadata.get("split_strategy", "GroupShuffleSplit（依 animal_id）")


def threshold_method_label(info: dict) -> str:
    if info.get("threshold_method") == "fixed_default_0.5":
        return "預設 0.5，類別接近平衡"
    return "OOF F1 最佳化（0.4–0.6）"

# ==========================================
# Sidebar & Header
# ==========================================
with st.sidebar:
    st.markdown("### :material/model_training: MLOps 專題資訊")
    st.badge("模型已載入", icon=":material/check_circle:", color="green")
    st.caption(f"資料集：`{metadata['dataset']}`")
    st.caption(f"訓練集 {metadata['n_train']:,} 筆 ・ 測試集 {metadata['n_test']:,} 筆")
    st.caption("測試集切分：`GroupShuffleSplit`（依 `animal_id`）")
    st.caption("CV 調校 / Long_Stay 閾值搜尋：`GroupKFold`（依 `animal_id`）")
    st.caption(
        f"分類閾值：Adopted `{ADOPTED_THRESHOLD:.4f}`（{threshold_method_label(metadata['models']['Adopted'])}）"
        f" ・ Long_Stay `{LONG_STAY_THRESHOLD:.4f}`（{threshold_method_label(metadata['models']['Long_Stay'])}）"
    )
    st.space("small")
    st.markdown(
        f":orange-badge[:material/favorite: Adopted · {metadata['models']['Adopted']['best_model_name']}] "
        f":orange-badge[:material/schedule: Long_Stay · {metadata['models']['Long_Stay']['best_model_name']}]"
    )
    with st.expander("特徵與洩漏欄位", icon=":material/list_alt:"):
        st.markdown("**入所已知特徵（9 項）**")
        st.markdown("\n".join(f"- `{feat}`" for feat in metadata["features"]))
        st.markdown("**已排除洩漏欄位**")
        st.markdown("\n".join(f"- `{feat}`" for feat in metadata["excluded_features"]))
    st.space("small")
    st.caption(f"模型建立：{metadata['created_at'][:10]}")

st.title("收容所動物領養與長期滯留預測系統", icon=":material/pets:")
st.caption("以動物入所當下的 9 項已知特徵，即時預測是否會被領養 (`Adopted`) 與是否會長期滯留 (`Long_Stay`)。")
with st.container(horizontal=True):
    st.badge("雙模型推論", icon=":material/model_training:", color="primary")
    st.badge("GroupShuffleSplit", icon=":material/splitscreen:", color="gray")
    st.badge("GroupKFold 調校", icon=":material/splitscreen:", color="gray")
    st.badge("防止資料洩漏", icon=":material/verified_user:", color="green")

view = st.segmented_control(
    "選擇功能模組",
    options=["即時入所預測", "模型評估與 MLOps 摘要", "收容所數據探索 (EDA)"],
    default="即時入所預測",
    key="main_nav",
    label_visibility="collapsed",
)
if view is None:
    view = "即時入所預測"

# ==========================================
# View 1: Real-time & Batch Inference
# ==========================================
if view == "即時入所預測":
    st.subheader("單筆入所動物即時雙模型預測", icon=":material/online_prediction:")
    st.caption("輸入動物入所時的觀察值，取得領養與長期滯留的即時機率。")

    with st.form("single_prediction_form", border=True):
        col1, col2, col3 = st.columns(3)
        with col1:
            animal_type = st.selectbox("動物類型", options["animal_type"], key="f_animal_type")
            intake_type = st.selectbox("入所類型", options["intake_type"], key="f_intake_type")
            sex_upon_intake = st.selectbox("入所性別與絕育狀態", options["sex_upon_intake"], key="f_sex")
        with col2:
            intake_condition = st.selectbox("入所健康狀況", options["intake_condition"], key="f_condition")
            breed = st.selectbox("品種 (依常見度排序)", options["breed"], key="f_breed")
            color = st.selectbox("毛色 (依常見度排序)", options["color"], key="f_color")
        with col3:
            age_years = st.number_input("入所年齡 (歲)", min_value=0.0, max_value=25.0, value=1.0, step=0.1, key="f_age")
            intake_month = st.slider("入所月份", min_value=1, max_value=12, value=6, key="f_month")
            intake_weekday = st.selectbox(
                "入所星期",
                options=list(WEEKDAY_MAP.keys()),
                format_func=lambda x: WEEKDAY_MAP[x],
                key="f_weekday",
            )

        submitted = st.form_submit_button("執行雙模型預測", type="primary", icon=":material/play_arrow:", width="stretch")

    if submitted:
        input_df = pd.DataFrame([{
            "age_intake_years": float(age_years),
            "intake_month": int(intake_month),
            "intake_weekday": int(intake_weekday),
            "animal_type": animal_type,
            "intake_type": intake_type,
            "sex_upon_intake": sex_upon_intake,
            "intake_condition": intake_condition,
            "breed": breed,
            "color": color,
        }])

        adopted_prob = float(adopted_model.predict_proba(input_df)[0, 1])
        long_stay_prob = float(long_stay_model.predict_proba(input_df)[0, 1])

        res_col1, res_col2 = st.columns(2)
        with res_col1:
            with st.container(border=True, height="stretch"):
                st.metric("被領養機率 (Adopted)", f"{adopted_prob:.1%}", icon=":material/favorite:")
                st.caption(f"使用模型：{metadata['models']['Adopted']['best_model_name']}")
                st.caption(f"分類閾值（{threshold_method_label(metadata['models']['Adopted'])}）：`{ADOPTED_THRESHOLD:.4f}`")
                st.progress(adopted_prob)
                render_prediction_badge(adopted_prob, ADOPTED_THRESHOLD, "高機率被領養", "領養機率偏低", high_is_good=True)

        with res_col2:
            with st.container(border=True, height="stretch"):
                st.metric("長期滯留風險 (Long_Stay)", f"{long_stay_prob:.1%}", icon=":material/schedule:")
                st.caption(f"使用模型：{metadata['models']['Long_Stay']['best_model_name']}")
                st.caption(f"分類閾值（{threshold_method_label(metadata['models']['Long_Stay'])}）：`{LONG_STAY_THRESHOLD:.4f}`")
                st.progress(long_stay_prob)
                render_prediction_badge(long_stay_prob, LONG_STAY_THRESHOLD, "高長期滯留風險", "一般滯留風險", high_is_good=False)

        with st.container(border=True):
            st.subheader("收容所資源配置建議", icon=":material/volunteer_activism:")
            if adopted_prob >= ADOPTED_THRESHOLD and long_stay_prob < LONG_STAY_THRESHOLD:
                st.info("此動物具備良好領養潛力且滯留風險低，建議安排常規曝光與線上領養刊登。", title="一般推廣組", icon=":material/campaign:")
            elif adopted_prob < ADOPTED_THRESHOLD and long_stay_prob >= LONG_STAY_THRESHOLD:
                st.warning("此動物領養機率較低且有長期滯留風險，建議優先評估醫療照護、行為訓練或媒合中途寄養家庭。", title="重點關懷與介入組", icon=":material/health_and_safety:")
            elif adopted_prob >= ADOPTED_THRESHOLD and long_stay_prob >= LONG_STAY_THRESHOLD:
                st.info("此動物雖有領養機會但可能需較長等待時間，建議提前強化社群推廣或提供特定族群媒合。", title="積極媒合組", icon=":material/handshake:")
            else:
                st.info("領養機率與長期滯留風險皆偏低（可能為其他出所途徑如原主領回或野生動物野放），請依入所類型進行標準作業。", title="標準作業組", icon=":material/assignment:")

    st.subheader("批次 CSV 離線推論", icon=":material/upload_file:")
    with st.container(border=True):
        st.caption("上傳包含 9 個入所特徵欄位的 CSV 檔案，系統將批次產出領養與長期滯留預測結果（Adopted 採用預設分類閾值 0.5；Long_Stay 採用 OOF F1 最佳化分類閾值）。")
        st.caption("必要欄位：" + "、".join(f"`{col}`" for col in metadata["features"]))
        uploaded_file = st.file_uploader("選擇 CSV 檔案", type=["csv"], key="batch_csv")
        if uploaded_file is not None:
            batch_df = pd.read_csv(uploaded_file)
            required_cols = metadata["features"]
            missing_cols = [c for c in required_cols if c not in batch_df.columns]
            if missing_cols:
                st.error(f"上傳的 CSV 缺少必要特徵欄位：{missing_cols}", title="欄位驗證失敗")
            else:
                X_batch = batch_df[required_cols]
                out_df = batch_df.copy()
                out_df["Pred_Adopted_Prob"] = adopted_model.predict_proba(X_batch)[:, 1].round(4)
                out_df["Pred_Adopted"] = (out_df["Pred_Adopted_Prob"] >= ADOPTED_THRESHOLD).astype(int)
                out_df["Pred_Long_Stay_Prob"] = long_stay_model.predict_proba(X_batch)[:, 1].round(4)
                out_df["Pred_Long_Stay"] = (out_df["Pred_Long_Stay_Prob"] >= LONG_STAY_THRESHOLD).astype(int)

                st.success(
                    f"已完成 {len(out_df):,} 筆資料推論。採用閾值：Adopted `{ADOPTED_THRESHOLD:.4f}`、Long_Stay `{LONG_STAY_THRESHOLD:.4f}`。",
                    icon=":material/task_alt:",
                )
                st.dataframe(
                    out_df.head(50),
                    hide_index=True,
                    width="stretch",
                    column_config={
                        "Pred_Adopted_Prob": st.column_config.ProgressColumn(
                            "領養機率", min_value=0.0, max_value=1.0, format="%.2f"
                        ),
                        "Pred_Long_Stay_Prob": st.column_config.ProgressColumn(
                            "滯留機率", min_value=0.0, max_value=1.0, format="%.2f"
                        ),
                    },
                    alt="批次推論結果預覽（前 50 筆）",
                )
                st.download_button(
                    "下載完整推論結果 (CSV)",
                    data=out_df.to_csv(index=False).encode("utf-8-sig"),
                    file_name="pet_adoption_predictions.csv",
                    mime="text/csv",
                    icon=":material/download:",
                )

# ==========================================
# View 2: Model Evaluation & MLOps Summary
# ==========================================
elif view == "模型評估與 MLOps 摘要":
    st.subheader("模型評估與 MLOps 摘要", icon=":material/leaderboard:")
    st.caption(
        "以群組切分的獨立測試集，指標採用各目標設定之分類閾值計算：`Adopted` 因原始資料正樣本率約 54%、"
        "無明顯類別不平衡問題，直接採用預設閾值 `0.5`；`Long_Stay` 以訓練集 Out-of-Fold 機率在 `[0.4, 0.6]` "
        "區間內最大化 F1 決定分類閾值。ROC-AUC 與 PR-AUC 不受閾值影響。模型選擇、超參數調校與 `Long_Stay` "
        "閾值搜尋皆使用依 `animal_id` 的 `GroupKFold`，與最終測試集評估維持一致的群組隔離。"
    )

    adopted_info = metadata["models"]["Adopted"]
    long_stay_info = metadata["models"]["Long_Stay"]

    m_col1, m_col2 = st.columns(2)
    with m_col1:
        with st.container(border=True, height="stretch"):
            st.subheader("Adopted｜是否被領養", icon=":material/favorite:")
            st.badge(adopted_info["best_model_name"], icon=":material/model_training:", color="primary")
            st.caption("測試集表現")
            r1 = st.columns(3)
            r1[0].metric("ROC-AUC", f"{adopted_info['test_metrics']['ROC_AUC']:.4f}")
            r1[1].metric("PR-AUC", f"{adopted_info['test_metrics']['PR_AUC']:.4f}")
            r1[2].metric("F1-Score", f"{adopted_info['test_metrics']['F1']:.4f}")
            r2 = st.columns(3)
            r2[0].metric("Accuracy", f"{adopted_info['test_metrics']['Accuracy']:.4f}")
            r2[1].metric("Precision", f"{adopted_info['test_metrics']['Precision']:.4f}")
            r2[2].metric("Recall", f"{adopted_info['test_metrics']['Recall']:.4f}")
            threshold_caption = (
                f"分類閾值（{threshold_method_label(adopted_info)}）: "
                f"`{adopted_info.get('decision_threshold', ADOPTED_THRESHOLD):.4f}`"
            )
            if adopted_info.get("threshold_method") == "fixed_default_0.5":
                threshold_caption += " | 原始資料正樣本率約 54%，無明顯類別不平衡問題，故採預設 0.5"
            else:
                default_f1 = adopted_info.get("test_metrics_default_threshold", {}).get("F1")
                if default_f1 is not None:
                    threshold_caption += f" | 預設 0.5 之 F1: `{default_f1:.4f}`"
            st.caption(threshold_caption)
            st.caption(f"CV ROC-AUC（{adopted_info.get('tuning_cv', CV_TUNING)}）: `{adopted_info['cv_best_roc_auc']:.4f}`")
            st.caption("最佳參數")
            st.dataframe(
                pd.DataFrame(
                    [{"參數": key, "值": str(value)} for key, value in adopted_info["best_params"].items()]
                ),
                hide_index=True,
                width="stretch",
            )

    with m_col2:
        with st.container(border=True, height="stretch"):
            st.subheader("Long_Stay｜是否長期滯留", icon=":material/schedule:")
            st.badge(long_stay_info["best_model_name"], icon=":material/model_training:", color="primary")
            st.caption("測試集表現")
            r1 = st.columns(3)
            r1[0].metric("ROC-AUC", f"{long_stay_info['test_metrics']['ROC_AUC']:.4f}")
            r1[1].metric("PR-AUC", f"{long_stay_info['test_metrics']['PR_AUC']:.4f}")
            r1[2].metric("F1-Score", f"{long_stay_info['test_metrics']['F1']:.4f}")
            r2 = st.columns(3)
            r2[0].metric("Accuracy", f"{long_stay_info['test_metrics']['Accuracy']:.4f}")
            r2[1].metric("Precision", f"{long_stay_info['test_metrics']['Precision']:.4f}")
            r2[2].metric("Recall", f"{long_stay_info['test_metrics']['Recall']:.4f}")
            default_f1 = long_stay_info.get("test_metrics_default_threshold", {}).get("F1")
            threshold_caption = (
                f"分類閾值（{threshold_method_label(long_stay_info)}）: "
                f"`{long_stay_info.get('decision_threshold', LONG_STAY_THRESHOLD):.4f}`"
            )
            if default_f1 is not None:
                threshold_caption += f" | 預設 0.5 之 F1: `{default_f1:.4f}`"
            st.caption(threshold_caption)
            st.caption(f"CV ROC-AUC（{long_stay_info.get('tuning_cv', CV_TUNING)}）: `{long_stay_info['cv_best_roc_auc']:.4f}`")
            st.caption("最佳參數")
            st.dataframe(
                pd.DataFrame(
                    [{"參數": key, "值": str(value)} for key, value in long_stay_info["best_params"].items()]
                ),
                hide_index=True,
                width="stretch",
            )

    with st.container(border=True):
        st.subheader("群組隔離與交叉驗證策略", icon=":material/splitscreen:")
        cv_rows = [
            {
                "階段": "測試集切分",
                "策略": SPLIT_STRATEGY,
                "說明": "同一 animal_id 只會出現在訓練集或測試集其中一邊",
            },
            {
                "階段": "模型家族選擇",
                "策略": CV_SELECTION,
                "說明": "僅使用訓練集 CV ROC-AUC，不以測試集挑模型",
            },
            {
                "階段": "超參數調校",
                "策略": CV_TUNING,
                "說明": "RandomizedSearchCV 使用 GroupKFold，訓練/驗證群組不重疊",
            },
            {
                "階段": "分類閾值設定",
                "策略": CV_THRESHOLD,
                "說明": "Adopted 採預設 0.5（正樣本率約 54%，無明顯類別不平衡）；Long_Stay 以訓練集 OOF 機率在 [0.4, 0.6] 內最大化 F1，再套用至測試集",
            },
        ]
        st.dataframe(
            pd.DataFrame(cv_rows),
            hide_index=True,
            width="stretch",
            alt="群組隔離與交叉驗證策略",
        )

    # Metrics comparison chart
    metric_rows = []
    for target_name, info in metadata["models"].items():
        for metric_name, val in info["test_metrics"].items():
            metric_rows.append({
                "目標變數": f"{target_name} ({info['best_model_name']})",
                "評估指標": metric_name,
                "分數": val,
            })
    metrics_df = pd.DataFrame(metric_rows)

    with st.container(border=True):
        st.subheader("雙模型測試集指標對比", icon=":material/bar_chart:")
        chart = (
            alt.Chart(metrics_df)
            .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
            .encode(
                x=alt.X(
                    "評估指標:N",
                    title=None,
                    sort=["ROC_AUC", "PR_AUC", "F1", "Accuracy", "Precision", "Recall"],
                    axis=alt.Axis(labelAngle=0),
                ),
                y=alt.Y("分數:Q", title="分數", scale=alt.Scale(domain=[0, 1]), axis=alt.Axis(format=".0%")),
                color=alt.Color(
                    "目標變數:N",
                    title=None,
                    scale=alt.Scale(range=["#B25E2E", "#6F8B84"]),
                    legend=alt.Legend(orient="top"),
                ),
                xOffset="目標變數:N",
                tooltip=["目標變數", "評估指標", alt.Tooltip("分數:Q", format=".4f")],
            )
            .properties(height=340)
        )
        st.altair_chart(chart, width="stretch", alt="Adopted 與 Long_Stay 最佳模型測試集評估指標對比圖")

# ==========================================
# View 3: EDA Dashboard
# ==========================================
else:
    st.subheader("收容所入所資料探索", icon=":material/query_stats:")
    st.caption("依動物類型篩選資料，檢視領養率、長期滯留率與年齡分佈。")

    selected_types = st.pills(
        "篩選動物類型",
        options=options["animal_type"],
        default=options["animal_type"],
        selection_mode="multi",
        key="eda_animal_filter",
    )

    filtered_df = df[df["animal_type"].isin(selected_types)] if selected_types else df

    with st.grid(4):
        st.metric("篩選後紀錄", f"{len(filtered_df):,}", icon=":material/database:", border=True, height="stretch")
        st.metric("整體領養率", f"{filtered_df['Adopted'].mean():.1%}", icon=":material/favorite:", border=True, height="stretch")
        st.metric("整體長期滯留率", f"{filtered_df['Long_Stay'].mean():.1%}", icon=":material/schedule:", border=True, height="stretch")
        st.metric("平均入所年齡", f"{filtered_df['age_intake_years'].mean():.2f} 歲", icon=":material/cake:", border=True, height="stretch")

    c1, c2 = st.columns(2)
    with c1:
        with st.container(border=True):
            st.markdown("**各入所類型之領養率與長期滯留率**")
            intake_summary = (
                filtered_df.groupby("intake_type", observed=False)[["Adopted", "Long_Stay"]]
                .mean()
                .reset_index()
                .melt(id_vars="intake_type", var_name="指標", value_name="比例")
            )
            intake_chart = (
                alt.Chart(intake_summary)
                .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
                .encode(
                    x=alt.X("intake_type:N", title="入所類型", sort="-y"),
                    y=alt.Y("比例:Q", title="比例", axis=alt.Axis(format=".0%")),
                    color=alt.Color(
                        "指標:N",
                        title=None,
                        scale=alt.Scale(range=["#B25E2E", "#6F8B84"]),
                        legend=alt.Legend(orient="top"),
                    ),
                    xOffset="指標:N",
                    tooltip=["intake_type", "指標", alt.Tooltip("比例:Q", format=".1%")],
                )
                .properties(height=320)
            )
            st.altair_chart(intake_chart, width="stretch", alt="各入所類型之領養率與長期滯留率長條圖")

    with c2:
        with st.container(border=True):
            st.markdown("**各年齡區間之領養率與長期滯留率**")
            age_summary = (
                filtered_df.groupby("age_group", observed=False)[["Adopted", "Long_Stay"]]
                .mean()
                .reset_index()
                .melt(id_vars="age_group", var_name="指標", value_name="比例")
            )
            age_chart = (
                alt.Chart(age_summary)
                .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
                .encode(
                    x=alt.X(
                        "age_group:N",
                        title="入所年齡區間",
                        sort=["<=0.5歲", "0.5~1歲", "1~3歲", "3~7歲", ">7歲"],
                        axis=alt.Axis(labelAngle=0),
                    ),
                    y=alt.Y("比例:Q", title="比例", axis=alt.Axis(format=".0%")),
                    color=alt.Color(
                        "指標:N",
                        title=None,
                        scale=alt.Scale(range=["#B25E2E", "#6F8B84"]),
                        legend=alt.Legend(orient="top"),
                    ),
                    xOffset="指標:N",
                    tooltip=["age_group", "指標", alt.Tooltip("比例:Q", format=".1%")],
                )
                .properties(height=320)
            )
            st.altair_chart(age_chart, width="stretch", alt="各入所年齡區間之領養率與長期滯留率長條圖")

    with st.container(border=True):
        st.subheader("資料樣本預覽", icon=":material/table_chart:")
        st.caption("顯示篩選後前 100 筆紀錄。")
        st.dataframe(
            filtered_df[metadata["features"] + ["Adopted", "Long_Stay"]].head(100),
            hide_index=True,
            width="stretch",
            alt="篩選後收容所資料集前 100 筆預覽",
        )
