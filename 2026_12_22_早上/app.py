"""集成學習互動教學應用（Streamlit 1.67.0，繁體中文）。

以四個教學頁面介紹集成學習概念、探索經典資料集、比較七種模型，
並讓學生親手觀察單一樣本的投票決策過程。
執行：uv run streamlit run 2026_12_22_早上/app.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

from ensemble_models import (
    DATASET_DISPLAY_NAMES,
    DATASET_KEYS,
    MODEL_DESCRIPTIONS,
    MODEL_NAMES,
    BoundaryData,
    DatasetBundle,
    EvaluationResult,
    compute_pca_2d_decision_boundary,
    crowd_wisdom_accuracy,
    crowd_wisdom_curve,
    evaluate_all_models,
    evaluate_model,
    load_dataset,
    predict_single_sample,
    results_to_dataframe,
)

st.set_page_config(
    page_title="集成學習互動教學", page_icon=":material/groups:", layout="wide",
)

PAGE_OPTIONS: list[str] = ["概念導覽", "資料集探索", "模型實驗室", "互動投票預測"]
ENSEMBLE_MODELS: list[str] = [name for name in MODEL_NAMES if name != "Decision Tree"]


@st.cache_data(show_spinner="載入資料集中…")
def _load_dataset_cached(dataset_key: str) -> DatasetBundle:
    """快取資料集載入。"""
    return load_dataset(dataset_key)


@st.cache_data(show_spinner="訓練與評估全部模型中…")
def _evaluate_all_cached(
    dataset_key: str, test_size: float, n_estimators: int,
    max_depth: int | None, learning_rate: float, random_state: int = 42,
) -> dict[str, EvaluationResult]:
    """快取全部七個模型的訓練評估。"""
    bundle = load_dataset(dataset_key)
    return evaluate_all_models(
        bundle.features, bundle.target, test_size=test_size,
        n_estimators=n_estimators, max_depth=max_depth,
        learning_rate=learning_rate, random_state=random_state,
    )


@st.cache_data(show_spinner="訓練單一模型中…")
def _evaluate_single_cached(
    dataset_key: str, model_name: str, test_size: float, n_estimators: int,
    max_depth: int | None, learning_rate: float, random_state: int = 42,
) -> EvaluationResult:
    """快取單一模型的訓練評估（互動投票預測用）。"""
    bundle = load_dataset(dataset_key)
    return evaluate_model(
        model_name, bundle.features, bundle.target, test_size=test_size,
        n_estimators=n_estimators, max_depth=max_depth,
        learning_rate=learning_rate, random_state=random_state,
    )


@st.cache_data(show_spinner="計算 PCA 決策邊界中…")
def _boundary_cached(
    dataset_key: str, model_a_name: str, model_b_name: str, test_size: float,
    n_estimators: int, max_depth: int | None, learning_rate: float,
    random_state: int = 42, grid_resolution: int = 40,
) -> BoundaryData:
    """快取 PCA 二維決策邊界運算。"""
    bundle = load_dataset(dataset_key)
    return compute_pca_2d_decision_boundary(
        bundle.features, bundle.target, model_a_name=model_a_name,
        model_b_name=model_b_name, test_size=test_size,
        n_estimators=n_estimators, max_depth=max_depth,
        learning_rate=learning_rate, random_state=random_state,
        grid_resolution=grid_resolution, class_names=bundle.class_names,
    )


def _class_distribution_chart(bundle: DatasetBundle) -> alt.Chart:
    """類別分布長條圖（Altair）。"""
    counts = pd.Series(bundle.target).value_counts().sort_values(ascending=False)
    frame = pd.DataFrame({
        "類別": [bundle.class_names[int(index)] for index in counts.index],
        "樣本數": list(counts.values),
    })
    return (
        alt.Chart(frame)
        .mark_bar()
        .encode(
            x=alt.X("類別:N", sort="-y", title="類別"),
            y=alt.Y("樣本數:Q", title="樣本數"),
            color=alt.Color("類別:N", title="類別"),
            tooltip=["類別", "樣本數"],
        )
        .properties(height=320)
    )


def _comparison_chart(results: dict[str, EvaluationResult]) -> alt.Chart:
    """Train / Test / 5-fold CV 分數比較圖（Altair）。"""
    rows: list[dict[str, Any]] = []
    for result in results.values():
        rows.append({"模型": result.model_name, "指標": "Train Accuracy", "分數": result.train_accuracy})
        rows.append({"模型": result.model_name, "指標": "Test Accuracy", "分數": result.test_accuracy})
        rows.append({"模型": result.model_name, "指標": "CV Mean（5-fold）", "分數": result.cv_mean})
    frame = pd.DataFrame(rows)
    return (
        alt.Chart(frame)
        .mark_bar()
        .encode(
            x=alt.X("模型:N", sort=list(results.keys()), title="模型"),
            y=alt.Y("分數:Q", title="準確率", scale=alt.Scale(domain=[0, 1])),
            color=alt.Color("指標:N", title="指標"),
            tooltip=["模型", "指標", alt.Tooltip("分數:Q", format=".4f")],
        )
        .properties(height=360)
    )


def _feature_importance_chart(importances: dict[str, float]) -> alt.Chart:
    """特徵重要性水平長條圖（Altair）。"""
    frame = pd.DataFrame(
        sorted(importances.items(), key=lambda pair: pair[1], reverse=True),
        columns=["特徵", "重要性"],
    )
    return (
        alt.Chart(frame)
        .mark_bar()
        .encode(
            y=alt.Y("特徵:N", sort="-x", title="特徵"),
            x=alt.X("重要性:Q", title="特徵重要性"),
            color=alt.Color("特徵:N", legend=None),
            tooltip=["特徵", alt.Tooltip("重要性:Q", format=".4f")],
        )
        .properties(height=max(280, 28 * len(frame)))
    )


def _confusion_matrix_chart(result: EvaluationResult) -> alt.Chart:
    """混淆矩陣熱力圖（Altair）。"""
    rows: list[dict[str, Any]] = []
    for actual_index, actual_name in enumerate(result.class_names):
        for predicted_index, predicted_name in enumerate(result.class_names):
            rows.append({
                "實際類別": actual_name, "預測類別": predicted_name,
                "數量": int(result.confusion_matrix[actual_index, predicted_index]),
            })
    frame = pd.DataFrame(rows)
    base = (
        alt.Chart(frame)
        .encode(
            x=alt.X("預測類別:N", title="預測類別"),
            y=alt.Y("實際類別:N", title="實際類別"),
            tooltip=["實際類別", "預測類別", "數量"],
        )
    )
    heatmap = base.mark_rect().encode(color=alt.Color("數量:Q", title="數量", scale=alt.Scale(scheme="blues")))
    labels = base.mark_text(fontSize=13, fontWeight="bold").encode(text=alt.Text("數量:Q"))
    return (heatmap + labels).properties(height=340)


def _boundary_chart(data: BoundaryData, which: str) -> alt.Chart:
    """PCA 2D 決策邊界圖：背景為指定模型預測，前景為訓練／測試點。"""
    is_a = which == "a"
    model_label = data.model_a_name if is_a else data.model_b_name
    column = "pred_a" if is_a else "pred_b"
    grid = data.grid.copy()
    grid["預測類別"] = grid[column].astype(int).astype(str)
    background = (
        alt.Chart(grid)
        .mark_rect(opacity=0.45)
        .encode(
            x=alt.X("pc1:Q", title="主成分 1（PC1）"),
            y=alt.Y("pc2:Q", title="主成分 2（PC2）"),
            color=alt.Color("預測類別:N", title=f"{model_label} 預測類別"),
            tooltip=["pc1", "pc2", "預測類別"],
        )
        .properties(height=420)
    )
    points = pd.concat([data.train_points, data.test_points], ignore_index=True)
    foreground = (
        alt.Chart(points)
        .mark_point(filled=True, size=45, stroke="white", strokeWidth=0.6)
        .encode(
            x=alt.X("pc1:Q", title="主成分 1（PC1）"),
            y=alt.Y("pc2:Q", title="主成分 2（PC2）"),
            color=alt.Color("class_name:N", title="實際類別"),
            shape=alt.Shape("split:N", title="資料來源"),
            tooltip=["pc1", "pc2", "class_name", "split"],
        )
        .properties(height=420)
    )
    return alt.layer(background, foreground)


def _crowd_curve_chart(curve: pd.DataFrame) -> alt.Chart:
    """群眾智慧多數決準確率曲線（Altair）。"""
    return (
        alt.Chart(curve)
        .mark_line(point=True, strokeWidth=2.5)
        .encode(
            x=alt.X("n:Q", title="分類器數量 N"),
            y=alt.Y("accuracy:Q", title="多數決準確率", scale=alt.Scale(domain=[0, 1])),
            tooltip=["n", alt.Tooltip("accuracy:Q", format=".4f")],
        )
        .properties(height=340)
    )


def _show_concepts() -> None:
    """概念導覽：原理、架構圖、方法比較與群眾智慧模擬器。"""
    st.header("概念導覽", icon=":material/school:")
    st.markdown(
        "集成學習（Ensemble Learning）的核心不是「模型越多越好」，而是："
        "**先讓每個模型比亂猜好一點，再製造多樣性，最後用合理的合併規則"
        "讓錯誤互相抵銷。**單一模型像是「一位專家」，集成則像「召開小組討論」："
        "先訓練很多個基礎學習器，再把大家的預測合起來做決定。"
    )
    left, right = st.columns(2, gap="large")
    with left:
        st.subheader("三種主要策略", icon=":material/account_tree:")
        st.markdown(
            "- **Bagging / Random Forest（裝袋）**：平行地從 Bootstrap 抽樣訓練多棵樹，"
            "平均之後降低**變異**。\n"
            "- **Boosting（提升）**：序列式地讓後面的模型修正前一個模型的錯誤，"
            "逐步降低**偏差**。\n"
            "- **Voting / Stacking（合併）**：把不同種類的模型放在一起，"
            "取長補短；Stacking 還會訓練 Meta-learner 學習合併方式。"
        )
    with right:
        st.subheader("群眾智慧與 Condorcet 定理", icon=":material/groups:")
        st.markdown(
            "若每個分類器獨立且準確率 $p > 0.5$，分類器數量 $N$ 增加時，"
            "多數決的準確率會趨近 1；若 $p < 0.5$ 則會趨近 0。"
            "關鍵前提是**多樣性與獨立性**：大家一起錯時，投票救不了。"
        )
    st.subheader("集成學習架構圖", icon=":material/hub:")
    st.mermaid_chart(
        """flowchart TD
            A[訓練資料] --> B[基礎學習器 1]
            A --> C[基礎學習器 2]
            A --> D[基礎學習器 N]
            B --> E[合併策略：Bagging / Boosting / Voting / Stacking]
            C --> E
            D --> E
            E --> F[最終預測]""",
        alt="集成學習架構圖：訓練資料產生多個基礎學習器，經合併策略形成最終預測",
    )
    st.subheader("方法比較表", icon=":material/table_chart:")
    comparison = pd.DataFrame([
        {"方法": "Decision Tree", "策略": "基準", "訓練方式": "單棵樹", "主要改善": "—", "優點": "規則直觀、易解釋", "缺點": "容易過擬合"},
        {"方法": "Bagging", "策略": "平行抽樣＋平均", "訓練方式": "Bootstrap 多棵樹", "主要改善": "變異", "優點": "穩定、平行快", "缺點": "無法降低偏差"},
        {"方法": "Random Forest", "策略": "抽樣＋特徵隨機", "訓練方式": "多棵樹", "主要改善": "變異", "優點": "表現穩定", "缺點": "難解釋、模型較大"},
        {"方法": "AdaBoost", "策略": "序列提升", "訓練方式": "弱學習器接力修正", "主要改善": "偏差", "優點": "從弱學習器也能變強", "缺點": "對雜訊敏感"},
        {"方法": "Gradient Boosting", "策略": "序列提升", "訓練方式": "梯度下降建樹", "主要改善": "偏差", "優點": "表現通常較強", "缺點": "訓練慢、參數敏感"},
        {"方法": "Voting (Soft)", "策略": "異質模型機率平均", "訓練方式": "平行", "主要改善": "兩者兼顧", "優點": "實作簡單", "缺點": "需機率輸出"},
        {"方法": "Stacking", "策略": "異質模型＋Meta-learner", "訓練方式": "平行＋交叉驗證", "主要改善": "兩者兼顧", "優點": "合併規則可學習", "缺點": "訓練慢、易過擬合"},
    ])
    st.dataframe(comparison, alt="七種模型的方法比較表", hide_index=True, width="stretch")
    st.subheader("互動式群眾智慧模擬器", icon=":material/sim_card:")
    p, max_n = st.columns(2)
    with p:
        accuracy_p = st.slider("單一分類器準確率 p", min_value=0.51, max_value=0.95,
                               value=0.70, step=0.01, key="crowd_p")
    with max_n:
        max_n_value = st.slider("最大分類器數量 N（僅奇數）", min_value=5, max_value=101,
                                value=31, step=2, key="crowd_max_n")
    curve = crowd_wisdom_curve(accuracy_p, max_n_value, step=2)
    final_accuracy = float(crowd_wisdom_accuracy(accuracy_p, max_n_value))
    kpi1, kpi2, kpi3 = st.columns(3)
    with kpi1:
        st.metric("單一分類器準確率", f"{accuracy_p:.0%}", border=True, height="stretch",
                  icon=":material/person:")
    with kpi2:
        st.metric(f"N={max_n_value} 多數決準確率", f"{final_accuracy:.2%}", border=True,
                  height="stretch", delta=f"+{final_accuracy - accuracy_p:.2%}", icon=":material/groups:")
    with kpi3:
        st.metric("投票收益", f"{final_accuracy - accuracy_p:.2%}", border=True, height="stretch",
                  icon=":material/trending_up:")
    st.altair_chart(_crowd_curve_chart(curve), width="stretch",
                    alt="不同分類器數量 N 下的多數決準確率曲線")
    st.caption("多數決正確機率 = $\\sum_{k > N/2} \\binom{N}{k} p^k (1-p)^{N-k}$，"
               "以二項分布計算；曲線只取奇數 N，避免平票情況。")


def _show_dataset_explorer() -> None:
    """資料集探索：切換資料集、KPI、分布、預覽與特徵說明。"""
    st.header("資料集探索", icon=":material/database:")
    dataset_key = st.selectbox(
        "選擇資料集", options=DATASET_KEYS,
        format_func=lambda key: DATASET_DISPLAY_NAMES[key], key="explore_dataset",
    )
    bundle = _load_dataset_cached(dataset_key)
    st.markdown(bundle.description)
    kpi1, kpi2, kpi3, kpi4 = st.columns(4)
    with kpi1:
        st.metric("樣本數", f"{bundle.n_samples:,}", border=True, height="stretch", icon=":material/table_rows:")
    with kpi2:
        st.metric("特徵數", bundle.n_features, border=True, height="stretch", icon=":material/featured_play_list:")
    with kpi3:
        st.metric("類別數", bundle.n_classes, border=True, height="stretch", icon=":material/category:")
    with kpi4:
        st.metric("類別名稱", "、".join(bundle.class_names), border=True, height="stretch", icon=":material/label:")
    chart_col, preview_col = st.columns(2, gap="large")
    with chart_col:
        st.subheader("類別分布", icon=":material/bar_chart:")
        st.altair_chart(_class_distribution_chart(bundle), width="stretch",
                        alt=f"{bundle.display_name}的類別分布長條圖")
    with preview_col:
        st.subheader("資料預覽（前 10 筆）", icon=":material/table_chart:")
        preview = bundle.features.copy()
        preview["目標"] = bundle.target
        preview["類別"] = [bundle.class_names[int(value)] for value in bundle.target]
        st.dataframe(preview.head(10), alt=f"{bundle.display_name}資料預覽前 10 筆", width="stretch")
    st.subheader("特徵說明", icon=":material/list_alt:")
    descriptions = pd.DataFrame(
        [{"特徵": name, "說明": description}
         for name, description in bundle.feature_descriptions.items()])
    st.dataframe(descriptions, alt=f"{bundle.display_name}特徵說明表", hide_index=True, width="stretch")
    st.subheader("特徵統計摘要", icon=":material/query_stats:")
    st.dataframe(bundle.features.describe().T, alt=f"{bundle.display_name}特徵描述統計", width="stretch")


def _depth_selectbox(key: str, label: str) -> int | None:
    """提供「不限深度」與固定深度的樹深度選擇。"""
    return st.selectbox(
        label, options=[None, 2, 3, 4, 5, 8, 10], index=3, key=key,
        format_func=lambda value: "不限（None）" if value is None else f"{value} 層",
    )


def _show_model_lab() -> None:
    """模型實驗室：調整超參數，比較七種模型的評估與視覺化。"""
    st.header("模型實驗室", icon=":material/science:")
    dataset_key = st.selectbox(
        "選擇資料集", options=DATASET_KEYS,
        format_func=lambda key: DATASET_DISPLAY_NAMES[key], key="lab_dataset",
    )
    controls = st.columns(4)
    with controls[0]:
        test_size = st.slider("測試集比例 test_size", min_value=0.1, max_value=0.4,
                              value=0.2, step=0.05, key="lab_test_size")
    with controls[1]:
        n_estimators = st.slider("基礎學習器數量 n_estimators", min_value=10,
                                 max_value=200, value=100, step=10, key="lab_n_estimators")
    with controls[2]:
        max_depth = _depth_selectbox("lab_max_depth", "最大樹深度 max_depth")
    with controls[3]:
        learning_rate = st.slider("學習率 learning_rate", min_value=0.01, max_value=0.5,
                                  value=0.1, step=0.01, key="lab_learning_rate")
    results = _evaluate_all_cached(
        dataset_key, test_size, n_estimators, max_depth, learning_rate)
    tree_result = results["Decision Tree"]
    best_name = max(ENSEMBLE_MODELS, key=lambda name: results[name].test_accuracy)
    best_result = results[best_name]
    kpi1, kpi2, kpi3 = st.columns(3)
    with kpi1:
        st.metric("單一決策樹 Test Accuracy", f"{tree_result.test_accuracy:.2%}",
                  border=True, height="stretch", icon=":material/account_tree:")
    with kpi2:
        st.metric("最佳集成模型", best_name, border=True, height="stretch",
                  delta=f"{best_result.test_accuracy:.2%}", icon=":material/emoji_events:")
    with kpi3:
        st.metric("準確率提升幅度", f"{best_result.test_accuracy - tree_result.test_accuracy:+.2%}",
                  border=True, height="stretch", icon=":material/trending_up:")
    st.subheader("Train vs Test / 5-fold CV 分數比較", icon=":material/bar_chart:")
    st.altair_chart(_comparison_chart(results), width="stretch",
                    alt="七種模型的 Train、Test 與 5-fold CV 準確率比較圖")
    st.subheader("全部模型評估結果", icon=":material/table_chart:")
    st.dataframe(results_to_dataframe(results), alt="七種模型評估指標總表",
                 hide_index=True, width="stretch")
    selected = st.selectbox("選定模型（用於下方視覺化）", options=MODEL_NAMES,
                            index=MODEL_NAMES.index("Random Forest"), key="lab_selected_model")
    selected_result = results[selected]
    importance_col, confusion_col = st.columns(2, gap="large")
    with importance_col:
        st.subheader("特徵重要性", icon=":material/leaderboard:")
        if selected_result.feature_importances:
            st.altair_chart(_feature_importance_chart(selected_result.feature_importances),
                            width="stretch", alt=f"{selected}的特徵重要性長條圖")
        else:
            st.info(f"{selected} 為異質合併模型，不提供單一特徵重要性；"
                    "請改選樹模型（Decision Tree、Bagging、Random Forest 等）查看。",
                    icon=":material/info:")
    with confusion_col:
        st.subheader("混淆矩陣", icon=":material/grid_on:")
        st.altair_chart(_confusion_matrix_chart(selected_result), width="stretch",
                        alt=f"{selected}的混淆矩陣熱力圖")
    st.subheader("PCA 2D 決策邊界對比", icon=":material/blur_circular:")
    ensemble_for_boundary = selected if selected != "Decision Tree" else "Random Forest"
    boundary = _boundary_cached(
        dataset_key, "Decision Tree", ensemble_for_boundary, test_size,
        n_estimators, max_depth, learning_rate, grid_resolution=40)
    st.caption(
        f"PC1 解釋變異 {boundary.explained_variance_ratio[0]:.1%}、"
        f"PC2 解釋變異 {boundary.explained_variance_ratio[1]:.1%}；"
        "左圖為單一決策樹，右圖為選定集成模型，比較邊界平滑度與差異。")
    tree_col, ensemble_col = st.columns(2, gap="large")
    with tree_col:
        st.markdown(f"**單一決策樹（{boundary.model_a_name}）**")
        st.altair_chart(_boundary_chart(boundary, "a"), width="stretch",
                        alt="PCA 二維投影上單一決策樹的決策邊界與資料點")
    with ensemble_col:
        st.markdown(f"**集成模型（{boundary.model_b_name}）**")
        st.altair_chart(_boundary_chart(boundary, "b"), width="stretch",
                        alt=f"PCA 二維投影上{boundary.model_b_name}的決策邊界與資料點")


def _show_voting() -> None:
    """互動投票預測：挑選測試樣本或微調特徵，觀察各基礎學習器的投票。"""
    st.header("互動投票預測", icon=":material/how_to_vote:")
    dataset_key = st.selectbox(
        "選擇資料集", options=DATASET_KEYS,
        format_func=lambda key: DATASET_DISPLAY_NAMES[key], key="vote_dataset",
    )
    bundle = _load_dataset_cached(dataset_key)
    controls = st.columns(3)
    with controls[0]:
        model_name = st.selectbox("集成模型", options=ENSEMBLE_MODELS, index=0, key="vote_model")
        st.caption(MODEL_DESCRIPTIONS.get(model_name, ""))
    with controls[1]:
        n_estimators = st.slider("基礎學習器數量 n_estimators", min_value=10,
                                 max_value=100, value=50, step=10, key="vote_n_estimators")
    with controls[2]:
        max_depth = _depth_selectbox("vote_max_depth", "最大樹深度 max_depth")
    learning_rate = st.slider("學習率 learning_rate", min_value=0.01, max_value=0.5,
                              value=0.1, step=0.01, key="vote_learning_rate")
    result = _evaluate_single_cached(
        dataset_key, model_name, 0.2, n_estimators, max_depth, learning_rate)
    test_frame = pd.DataFrame(result.X_test, columns=bundle.feature_names)
    test_frame["實際類別"] = [bundle.class_names[int(value)] for value in result.y_test]
    sample_index = st.selectbox(
        "挑選一筆測試樣本",
        options=list(range(len(test_frame))),
        format_func=lambda index: f"測試樣本 #{index}（實際：{test_frame.iloc[index]['實際類別']}）",
        key="vote_sample_index",
    )
    sample_values = [float(value) for value in test_frame.iloc[sample_index, :len(bundle.feature_names)]]
    st.markdown("**微調關鍵特徵（前四項）**：移動滑桿即可即時看到投票結果變化。")
    for feature_index, feature in enumerate(bundle.feature_names[:4]):
        values = bundle.features[feature].astype(float)
        sample_values[feature_index] = st.slider(
            feature, min_value=float(values.min()), max_value=float(values.max()),
            value=float(sample_values[feature_index]), step=float(max(0.01, (values.max() - values.min()) / 100)),
            key=f"vote_feature_{dataset_key}_{feature_index}_{sample_index}",
        )
    prediction = predict_single_sample(
        result.fitted_model, np.array(sample_values), class_names=bundle.class_names)
    actual_class = test_frame.iloc[sample_index]["實際類別"]
    kpi1, kpi2, kpi3 = st.columns(3)
    with kpi1:
        st.metric("集成模型最終預測", prediction.final_predicted_class_name, border=True,
                  height="stretch", icon=":material/psychology:", delta=f"實際：{actual_class}")
    with kpi2:
        st.metric("最終預測信心（最高機率）",
                  f"{float(np.max(prediction.final_probabilities)):.1%}",
                  border=True, height="stretch", icon=":material/percent:")
    with kpi3:
        st.metric("基礎學習器數量", len(prediction.base_learners), border=True,
                  height="stretch", icon=":material/groups:")
    chart_col, table_col = st.columns(2, gap="large")
    vote_rows: list[dict[str, Any]] = []
    for learner in prediction.base_learners:
        vote_rows.append({
            "基礎學習器": learner.name, "預測類別": learner.predicted_class_name,
            "信心機率": float(np.max(learner.probabilities)),
        })
    with chart_col:
        st.subheader("各基礎學習器投票", icon=":material/poll:")
        vote_chart = (
            alt.Chart(pd.DataFrame(vote_rows))
            .mark_bar()
            .encode(
                y=alt.Y("基礎學習器:N", sort="-x", title="基礎學習器"),
                x=alt.X("信心機率:Q", title="信心機率（最高類別機率）"),
                color=alt.Color("預測類別:N", title="預測類別"),
                tooltip=["基礎學習器", "預測類別", alt.Tooltip("信心機率:Q", format=".3f")],
            )
            .properties(height=max(280, 22 * len(vote_rows)))
        )
        st.altair_chart(vote_chart, width="stretch", alt=f"{model_name}各基礎學習器的投票與信心機率")
        final_frame = pd.DataFrame({
            "類別": bundle.class_names, "最終機率": prediction.final_probabilities,
        })
        final_chart = (
            alt.Chart(final_frame)
            .mark_bar()
            .encode(
                x=alt.X("類別:N", title="類別"), y=alt.Y("最終機率:Q", title="機率"),
                color=alt.Color("類別:N", legend=None),
                tooltip=["類別", alt.Tooltip("最終機率:Q", format=".4f")],
            )
            .properties(height=280)
        )
        st.altair_chart(final_chart, width="stretch", alt=f"{model_name}對此樣本的最終類別機率")
    with table_col:
        st.subheader("基礎學習器預測明細", icon=":material/table_chart:")
        detail_rows: list[dict[str, Any]] = []
        for learner in prediction.base_learners:
            row: dict[str, Any] = {
                "基礎學習器": learner.name, "預測類別": learner.predicted_class_name,
            }
            for class_index, class_label in enumerate(bundle.class_names):
                row[f"P({class_label})"] = round(float(learner.probabilities[class_index]), 4)
            detail_rows.append(row)
        st.dataframe(pd.DataFrame(detail_rows), alt=f"{model_name}各基礎學習器的預測類別與機率明細",
                     width="stretch", height="content")
        st.info(f"最終決策：**{prediction.final_predicted_class_name}**"
                f"（機率 {float(np.max(prediction.final_probabilities)):.1%}）"
                f"；實際類別為 **{actual_class}**。",
                icon=":material/check_circle:")


def main() -> None:
    """應用程式主程式：標題與頁面切換。"""
    st.title("集成學習互動教學", icon=":material/groups:")
    st.caption("從群眾智慧到 Bagging、Boosting、Voting 與 Stacking——"
               "親手比較單一模型與集成模型，觀察投票如何形成決策。")
    page = st.segmented_control(
        "教學頁面", options=PAGE_OPTIONS, default="概念導覽", key="main_page",
    )
    if isinstance(page, (list, tuple)):
        page = page[0] if page else "概念導覽"
    if page == "資料集探索":
        _show_dataset_explorer()
    elif page == "模型實驗室":
        _show_model_lab()
    elif page == "互動投票預測":
        _show_voting()
    else:
        _show_concepts()


if __name__ == "__main__":
    main()
