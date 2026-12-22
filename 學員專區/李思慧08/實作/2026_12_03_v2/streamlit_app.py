"""英鎊期貨 ML 建模工作台 V2.0 Streamlit 多頁面主程式入口。"""

from __future__ import annotations

import importlib
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st

import ml_pipeline

# Streamlit 更新主程式後，常駐程序可能仍保留更新前的單一 CSV 版本。
# 僅在介面過舊時重新載入，避免一般互動重建模型類別。
if not all(hasattr(ml_pipeline, name) for name in (
    "BASELINE_VERSION", "TRAIN_DATASET_PATH", "SourceFileInfo", "get_source_files_summary",
)):
    importlib.reload(ml_pipeline)

from ml_pipeline import (
    BASELINE_VERSION,
    DATE_COL,
    FEATURE_CANDIDATES,
    SUPPORTED_MODELS,
    TARGET_COL_DEFAULT,
    TEST_DATASET_PATH,
    TRAIN_DATASET_PATH,
    SourceFileInfo,
    get_feature_candidates,
    get_source_files_summary,
    load_modeling_data,
)

st.set_page_config(
    page_title="英鎊期貨 ML 建模工作台 V2.0",
    page_icon=":material/analytics:",
    layout="wide",
)


@st.cache_data(show_spinner=False)
def get_dataset(
    train_path_str: str,
    test_path_str: str,
    baseline_version: str = BASELINE_VERSION,
) -> pd.DataFrame:
    """載入並快取合併後的訓練集與測試集建模資料。"""
    _ = baseline_version
    return load_modeling_data(Path(train_path_str), Path(test_path_str))


@st.cache_data(show_spinner=False)
def get_source_summaries(
    train_path_str: str,
    test_path_str: str,
    baseline_version: str = BASELINE_VERSION,
) -> list[SourceFileInfo]:
    """載入並快取兩份來源 CSV 的檔案維度與日期區間摘要。"""
    _ = baseline_version
    return get_source_files_summary(Path(train_path_str), Path(test_path_str))


def _init_session_state(df: pd.DataFrame) -> None:
    """集中初始化跨頁面共享的 Session State 鍵值，並隔離舊基準版本結果。"""
    if st.session_state.get("baseline_version") != BASELINE_VERSION:
        st.session_state["baseline_version"] = BASELINE_VERSION
        st.session_state["latest_result"] = None
        st.session_state["experiment_history"] = []
        st.session_state["run_counter"] = 0
        st.session_state.pop("show_formula_ts", None)
        st.session_state.pop("show_baseline_ts", None)
        st.session_state["comparison_results"] = {}
        st.session_state["comparison_errors"] = {}
        st.session_state["comparison_config"] = None
        st.session_state["comparison_run_id"] = 0
        st.session_state["comparison_timestamp"] = ""
        st.session_state["comparison_is_complete"] = False
        st.session_state["selected_comparison_model"] = None
        st.session_state["single_eval_source"] = "手動單一訓練"

    default_features = [c for c in FEATURE_CANDIDATES if c in df.columns]
    date_min = pd.to_datetime(df[DATE_COL]).min().date() if DATE_COL in df.columns else date(2003, 1, 1)
    date_max = pd.to_datetime(df[DATE_COL]).max().date() if DATE_COL in df.columns else date(2023, 12, 31)
    default_split = date(2020, 1, 1)
    if not (date_min < default_split <= date_max):
        default_split = date_max

    target_default = (
        TARGET_COL_DEFAULT if TARGET_COL_DEFAULT in df.columns else str(df.columns[-1])
    )
    defaults: dict[str, object] = {
        "target_col": target_default,
        "selected_features": default_features,
        "split_mode": "依來源資料集：開發期(≤2019) 訓練，保留測試期(≥2020) 測試",
        "custom_split_date": default_split,
        "cv_folds": 5,
        "model_name": SUPPORTED_MODELS[0],
        "rf_n_estimators": 300,
        "rf_max_depth": 8,
        "rf_min_samples_leaf": 5,
        "gb_n_estimators": 200,
        "gb_learning_rate": 0.05,
        "gb_max_depth": 4,
        "ridge_alpha": 1.0,
        "random_state": 42,
        "latest_result": None,
        "experiment_history": [],
        "run_counter": 0,
        "comparison_results": {},
        "comparison_errors": {},
        "comparison_config": None,
        "comparison_run_id": 0,
        "comparison_timestamp": "",
        "comparison_is_complete": False,
        "selected_comparison_model": None,
        "single_eval_source": "手動單一訓練",
    }
    for col in get_feature_candidates(df, target_default):
        defaults[f"feat_{col}"] = col in FEATURE_CANDIDATES
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


df = get_dataset(str(TRAIN_DATASET_PATH), str(TEST_DATASET_PATH), BASELINE_VERSION)
source_summaries = get_source_summaries(
    str(TRAIN_DATASET_PATH), str(TEST_DATASET_PATH), BASELINE_VERSION
)
_init_session_state(df)
st.session_state["dataset_df"] = df
st.session_state["source_summaries"] = source_summaries

pages = [
    st.Page(
        "app_pages/data_overview.py",
        title="1 資料總覽",
        icon=":material/table_chart:",
        help="檢視兩份來源 CSV 維度、時間區間、資料集切分、欄位角色與目標統計。",
        default=True,
    ),
    st.Page(
        "app_pages/model_config.py",
        title="2 特徵與模型設定",
        icon=":material/tune:",
        help="設定目標與特徵欄位、時間切分與交叉驗證折數，並啟動模型訓練。",
    ),
    st.Page(
        "app_pages/evaluation_results.py",
        title="3 評估結果",
        icon=":material/monitoring:",
        help="比較模型與近20日平均振幅（MA20）基準表現，檢視散佈圖、時間序列預測、殘差分布、特徵重要度與實驗紀錄。",
    ),
]

current_page = st.navigation(pages, position="sidebar")

with st.sidebar:
    st.markdown("### 英鎊期貨 ML 建模工作台 V2.0")
    st.space("small")
    with st.container(border=True):
        st.caption("目前資料來源（2 份 CSV）")
        for item in source_summaries:
            st.markdown(f":material/description: **{item['檔名']}**")
            st.caption(
                f"{item['用途']} · {item['原始列數']:,} 列 × {item['原始欄數']} 欄"
            )
        st.caption(f"合併建模：{df.shape[0]:,} 列 × {df.shape[1]} 欄")

current_page.run()
