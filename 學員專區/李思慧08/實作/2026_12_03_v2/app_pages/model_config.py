"""第 2 頁：特徵與模型設定。"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pandas as pd
import streamlit as st
from hybrid import fit_workbench
from engine import DL
from ml_pipeline import TARGET_COL_DEFAULT

from ml_pipeline import (
    COMPARISON_MODELS,
    DATE_COL,
    SUPPORTED_MODELS,
    SplitConfig,
    TrainingResult,
    build_experiment_record,
    build_model_config_for_model,
    compute_baseline_improvement,
    get_feature_candidates,
    get_numeric_target_candidates,
    rank_comparison_results,
    split_train_test,
    train_and_evaluate,
)

df: pd.DataFrame = st.session_state["dataset_df"]
source_summaries: list[dict[str, object]] = list(
    st.session_state.get("source_summaries", [])
)
target_options = get_numeric_target_candidates(df)

date_min = pd.to_datetime(df[DATE_COL]).min().date()
date_max = pd.to_datetime(df[DATE_COL]).max().date()

st.title("特徵與模型設定")
st.caption("設定目標與特徵、切分方式與模型超參數，可在「切分與驗證」下方查看本次實驗摘要。")

left_col, right_col = st.columns([1.05, 1.0], gap="large")

with left_col:
    with st.container(border=True):
        st.markdown("**目標與特徵**")
        target_col = str(
            st.selectbox(
                "目標欄位 Y",
                options=target_options,
                key="target_col",
                persist_state="session",
            )
        )
        feature_candidates = get_feature_candidates(df, target_col)
        selected_features: list[str] = []
        for col in feature_candidates:
            feat_key = f"feat_{col}"
            if feat_key not in st.session_state:
                st.session_state[feat_key] = False
            checked = st.checkbox(
                col,
                key=feat_key,
                persist_state="session",
            )
            if checked:
                selected_features.append(col)

        st.session_state["selected_features"] = list(selected_features)

    with st.container(border=True):
        st.markdown("**切分與驗證**")
        split_options = [
            "依來源資料集：開發期(≤2019) 訓練，保留測試期(≥2020) 測試",
            "自訂日期切分點",
        ]
        split_choice = st.radio(
            "切分方式",
            options=split_options,
            key="split_mode",
            persist_state="session",
            label_visibility="collapsed",
        )
        is_custom_split = split_choice == "自訂日期切分點"
        custom_split_date: date | None = None
        if is_custom_split:
            picked_date = st.date_input(
                "切分日期（此日期起為測試期）",
                min_value=date_min,
                max_value=date_max,
                key="custom_split_date",
                persist_state="session",
            )
            if isinstance(picked_date, date):
                custom_split_date = picked_date
        cv_folds = int(
            st.number_input(
                "交叉驗證（時間序列）折數",
                min_value=2,
                max_value=10,
                step=1,
                key="cv_folds",
                persist_state="session",
            )
        )

with right_col:
    with st.container(border=True):
        st.markdown("**模型與超參數**")
        model_name = str(
            st.selectbox(
                "模型",
                options=list(SUPPORTED_MODELS)+DL,
                key="model_name",
                persist_state="session",
            )
        )

        n_estimators = int(st.session_state.get("rf_n_estimators", 300))
        max_depth: int | None = int(st.session_state.get("rf_max_depth", 8))
        min_samples_leaf = int(st.session_state.get("rf_min_samples_leaf", 5))
        learning_rate = float(st.session_state.get("gb_learning_rate", 0.05))
        alpha = float(st.session_state.get("ridge_alpha", 1.0))

        if model_name == "Random Forest":
            n_estimators = int(
                st.slider(
                    "n_estimators",
                    min_value=50,
                    max_value=500,
                    step=50,
                    key="rf_n_estimators",
                    persist_state="session",
                )
            )
            max_depth = int(
                st.slider(
                    "max_depth",
                    min_value=2,
                    max_value=20,
                    step=1,
                    key="rf_max_depth",
                    persist_state="session",
                )
            )
            min_samples_leaf = int(
                st.slider(
                    "min_samples_leaf",
                    min_value=1,
                    max_value=20,
                    step=1,
                    key="rf_min_samples_leaf",
                    persist_state="session",
                )
            )
        elif model_name in ("Gradient Boosting", "HistGradientBoosting"):
            n_estimators = int(
                st.slider(
                    "n_estimators / max_iter",
                    min_value=50,
                    max_value=500,
                    step=50,
                    key="gb_n_estimators",
                    persist_state="session",
                )
            )
            learning_rate = float(
                st.slider(
                    "learning_rate",
                    min_value=0.01,
                    max_value=0.30,
                    step=0.01,
                    key="gb_learning_rate",
                    persist_state="session",
                )
            )
            max_depth = int(
                st.slider(
                    "max_depth",
                    min_value=2,
                    max_value=12,
                    step=1,
                    key="gb_max_depth",
                    persist_state="session",
                )
            )
            min_samples_leaf = int(
                st.slider(
                    "min_samples_leaf",
                    min_value=1,
                    max_value=20,
                    step=1,
                    key="rf_min_samples_leaf",
                    persist_state="session",
                )
            )
        elif model_name == "Ridge":
            alpha = float(
                st.slider(
                    "alpha（L2 正則化強度）",
                    min_value=0.01,
                    max_value=20.0,
                    step=0.1,
                    key="ridge_alpha",
                    persist_state="session",
                )
            )
        elif model_name=="Linear Regression":
            st.caption("Linear Regression 使用標準化數值特徵進行最小平方擬合，無須額外超參數。")

        random_state = int(
            st.number_input(
                "random_state",
                min_value=0,
                max_value=9999,
                step=1,
                key="random_state",
                persist_state="session",
            )
        )

    with st.expander("GRU 與 LSTM 訓練參數", expanded=model_name in DL):
        st.caption("兩個網路共用下列設定，分開訓練。每折只用訓練資料做標準化和選輪。")
        def setting(label, key, low, high, default, step=1):
            return st.number_input(label,low,high,value=default,step=step,key="net_"+key,persist_state="session",**({"format":"%.5f"} if key=="lr" else {}))
        net_options=dict(width=setting("回看交易日數","width",1,120,20),
            hidden=setting("隱藏層單元數","hidden",4,128,32),
            epochs=setting("最多訓練輪數","epochs",1,300,10),
            patience=setting("提早停止耐心輪數","patience",1,50,3),
            batch=setting("批次大小","batch",8,512,32),
            lr=setting("學習率","lr",.00001,.1,.001,.0001),
            dropout=setting("Dropout","dropout",0.,.7,.2,.05))
        triple=st.selectbox("訓練種子",["使用 random_state","專題三種子平均（42、7、2026）"],key="net_seeds",persist_state="session")
        net_options["seeds"]=[42,7,2026] if triple.startswith("專題") else [random_state]
        st.caption("簡報採 20 日、32 單元、批次 32、學習率 0.001、Dropout 0.2、最多 100 輪、耐心 10 輪與三種子平均。自訂模式預設縮短訓練時間。")
    st.session_state["net_options"]=net_options
    if target_col!=TARGET_COL_DEFAULT:st.info("神經網路與振幅方向準確率僅適用於次日振幅目標。")
    rf_n_estimators = int(st.session_state.get("rf_n_estimators", 300))
    rf_max_depth = int(st.session_state.get("rf_max_depth", 8))
    rf_min_samples_leaf = int(st.session_state.get("rf_min_samples_leaf", 5))
    gb_n_estimators = int(st.session_state.get("gb_n_estimators", 200))
    gb_learning_rate = float(st.session_state.get("gb_learning_rate", 0.05))
    gb_max_depth = int(st.session_state.get("gb_max_depth", 4))
    ridge_alpha = float(st.session_state.get("ridge_alpha", 1.0))

    split_cfg = SplitConfig(
        mode="custom_date" if is_custom_split else "dataset_col",
        custom_split_date=custom_split_date,
        cv_folds=cv_folds,
    )
    model_cfg = build_model_config_for_model(
        model_name,
        target_col=target_col,
        feature_cols=tuple(selected_features),
        rf_n_estimators=rf_n_estimators,
        rf_max_depth=rf_max_depth,
        rf_min_samples_leaf=rf_min_samples_leaf,
        gb_n_estimators=gb_n_estimators,
        gb_learning_rate=gb_learning_rate,
        gb_max_depth=gb_max_depth,
        gb_min_samples_leaf=rf_min_samples_leaf,
        ridge_alpha=ridge_alpha,
        random_state=random_state,
    )

    train_preview, test_preview, train_label, test_label = split_train_test(
        df, split_cfg
    )

with left_col:
    with st.container(border=True):
        st.markdown("**本次實驗摘要**")
        if source_summaries:
            source_names = " / ".join(str(item["檔名"]) for item in source_summaries)
            st.markdown(f"來源檔案：{source_names}")
        st.markdown(f"目標：{target_col}")
        st.markdown(f"特徵：{len(selected_features)} 個")
        st.markdown(f"訓練資料：{train_label} {len(train_preview):,} 筆")
        st.markdown(f"測試資料：{test_label} {len(test_preview):,} 筆")
        st.markdown(f"模型：{model_name}")
        st.badge(
            "比較基準：近20日平均振幅（MA20）",
            color="blue",
            help="直接使用截至當日的近20日平均振幅，作為下一交易日的振幅預測，以評估機器學習模型的額外改善程度。",
        )
        st.caption(
            "直接使用截至當日的近20日平均振幅，作為下一交易日的振幅預測，以評估機器學習模型的額外改善程度。"
        )

with right_col:
    with st.container(border=True):
        st.markdown("**訓練與比較**")
        st.caption(
            "使用相同資料、特徵及時間驗證方式，可保留原五模型比較，或加入 GRU、LSTM 比較七模型。"
        )
        quick_hist = st.checkbox("HistGradientBoosting 快速試跑（50 輪）", value=False)
        reuse_hist = st.checkbox("HistGradientBoosting 設定相同時沿用結果", value=True)
        st.caption("快速試跑只調整 HistGradientBoosting，單一訓練與模型比較都適用。正式評分請關閉快速試跑。取消沿用即可重新訓練。")
        hist_options = dict(cache=st.session_state.setdefault("hist_cache_v1", {}),
                            quick=quick_hist, reuse=reuse_hist)
        btn_left, btn_right = st.columns(2)
        with btn_left:
            train_clicked = st.button(
                "開始訓練",
                type="primary",
                width="stretch",
                key="train_btn",
                disabled=(len(selected_features) == 0),
            )
        with btn_right:
            compare_clicked = st.button(
                "一鍵比較五種模型",
                type="secondary",
                width="stretch",
                key="compare_all_btn",
                disabled=(len(selected_features) == 0),
            )

        seven=st.button("一鍵比較七種模型",key="compare_seven",width="stretch",disabled=not selected_features or target_col!=TARGET_COL_DEFAULT)
        if st.button("查看七模型展示結果（免訓練）", key="show_demo", width="stretch", help="讀取專題預存的七種模型結果，不套用目前設定，也不會覆蓋自訂實驗。"):
            st.session_state["display_mode"]="七模型展示結果"
            st.switch_page("app_pages/evaluation_results.py")
        if len(selected_features) == 0:
            st.warning("請至少勾選一個特徵欄位才能開始訓練。", title="尚未選擇特徵")

        if train_clicked:
            try:
                next_run_id = int(st.session_state.get("run_counter", 0)) + 1
                with st.spinner("正在執行時間序列交叉驗證與模型訓練..."):
                    result = fit_workbench(**hist_options, options=net_options,progress=st.empty().caption,
                        df=df,
                        split_cfg=split_cfg,
                        model_cfg=model_cfg,
                        run_id=next_run_id,
                    )
                st.session_state["run_counter"] = next_run_id
                st.session_state["display_mode"]="自訂實驗"
                st.session_state["latest_result"] = result
                st.session_state["single_eval_source"] = "手動單一訓練"
                history: list[dict[str, object]] = list(
                    st.session_state.get("experiment_history", [])
                )
                history.insert(0, {**build_experiment_record(result),"參數":result.hyperparams_summary})
                st.session_state["experiment_history"] = history
                st.success(
                    f"實驗 #{result.run_id} 完成！測試期 MAE = {result.test_mae:.2f}、R² = {result.test_r2:.4f}。",
                    title="訓練完成",
                )
                st.page_link(
                    "app_pages/evaluation_results.py",
                    label="前往「3 評估結果」查看完整圖表",
                    icon=":material/monitoring:",
                )
            except (ValueError,RuntimeError,ImportError) as err:
                st.error(str(err), title="無法執行訓練")

        if compare_clicked or seven:
            batch_models=COMPARISON_MODELS+tuple(DL) if seven else COMPARISON_MODELS
            batch_title="七種模型比較" if seven else "五種模型比較"
            st.session_state["display_mode"]="自訂實驗"
            next_batch_id = int(st.session_state.get("comparison_run_id", 0)) + 1
            total_models = len(batch_models)
            batch_results: dict[str, TrainingResult] = {}
            batch_errors: dict[str, str] = {}
            batch_config: dict[str, object] = {
                "net":net_options if seven else None,
                "target_col": target_col,
                "feature_cols": tuple(selected_features),
                "split_mode": split_cfg.mode,
                "custom_split_date": custom_split_date.isoformat()
                if custom_split_date is not None
                else None,
                "cv_folds": cv_folds,
                "random_state": random_state,
                "rf_n_estimators": rf_n_estimators,
                "rf_max_depth": rf_max_depth,
                "rf_min_samples_leaf": rf_min_samples_leaf,
                "gb_n_estimators": gb_n_estimators,
                "gb_learning_rate": gb_learning_rate,
                "gb_max_depth": gb_max_depth,
                "ridge_alpha": ridge_alpha,
            }

            with st.status(
                f"正在依序訓練 {total_models} 種模型…",
                expanded=True,
            ) as status_box:
                progress_bar = st.progress(
                    0.0,
                    text=f"正在訓練 {COMPARISON_MODELS[0]}（1/{total_models}）",
                )
                step_caption = st.empty()
                for idx, comp_model in enumerate(batch_models, start=1):
                    step_caption.write(f"正在訓練 {comp_model}（{idx}/{total_models}）")
                    progress_bar.progress(
                        (idx - 1) / total_models,
                        text=f"正在訓練 {comp_model}（{idx}/{total_models}）",
                    )
                    comp_cfg = build_model_config_for_model(
                        comp_model,
                        target_col=target_col,
                        feature_cols=tuple(selected_features),
                        rf_n_estimators=rf_n_estimators,
                        rf_max_depth=rf_max_depth,
                        rf_min_samples_leaf=rf_min_samples_leaf,
                        gb_n_estimators=gb_n_estimators,
                        gb_learning_rate=gb_learning_rate,
                        gb_max_depth=gb_max_depth,
                        gb_min_samples_leaf=rf_min_samples_leaf,
                        ridge_alpha=ridge_alpha,
                        random_state=random_state,
                    )
                    try:
                        comp_res = fit_workbench(**hist_options, options=net_options,progress=step_caption.caption,
                            df=df,
                            split_cfg=split_cfg,
                            model_cfg=comp_cfg,
                            run_id=next_batch_id,
                        )
                        batch_results[comp_model] = comp_res
                        progress_bar.progress(
                            idx / total_models,
                            text=f"已完成 {comp_model}（{idx}/{total_models}）",
                        )
                    except Exception as err:
                        batch_errors[comp_model] = str(err)
                        progress_bar.progress(
                            idx / total_models,
                            text=f"{comp_model} 訓練失敗（{idx}/{total_models}）",
                        )

                step_caption.empty()
                is_complete = (
                    len(batch_errors) == 0 and len(batch_results) == total_models
                )
                st.session_state["comparison_run_id"] = next_batch_id
                st.session_state["comparison_timestamp"] = datetime.now(
                    timezone(timedelta(hours=8))
                ).strftime("%H:%M:%S")
                st.session_state["comparison_config"] = batch_config
                st.session_state["comparison_results"] = batch_results
                st.session_state["comparison_errors"] = batch_errors
                st.session_state["comparison_is_complete"] = is_complete

                if batch_results:
                    ranked_batch = rank_comparison_results(list(batch_results.values()))
                    best_res = ranked_batch[0]
                    st.session_state["selected_comparison_model"] = best_res.model_name
                    st.session_state["single_eval_source"]=f"批次比較 #{next_batch_id}：{best_res.model_name}"
                    batch_log=st.session_state.setdefault("batch_log",[])
                    for entry in ranked_batch:
                        row=build_experiment_record(entry)
                        row["實驗"]=f"B#{next_batch_id}"
                        row["參數"]=entry.hyperparams_summary
                        batch_log.insert(0,row)
                    best_imp = compute_baseline_improvement(best_res)
                    best_pct = best_imp["mae_improve_pct"]
                    base_str = (
                        f"{best_res.baseline_test_mae:.2f} 點"
                        if best_res.baseline_test_mae is not None
                        else "—"
                    )
                    pct_str = f"{best_pct:.2f}%" if best_pct is not None else "—"
                else:
                    best_res = None
                    base_str = "—"
                    pct_str = "—"

                if is_complete and best_res is not None:
                    status_box.update(
                        label=batch_title+"完成",
                        state="complete",
                        expanded=True,
                    )
                    st.success(
                        f"測試 MAE 最低模型：{best_res.model_name}（{best_res.test_mae:.2f} 點）｜"
                        f"MA20 基準 MAE：{base_str}｜相對改善率：{pct_str}",
                        title=batch_title+"完成",
                    )
                else:
                    status_box.update(
                        label=batch_title+"尚未完整（部分模型訓練失敗）",
                        state="error",
                        expanded=True,
                    )
                    failed_lines = "；".join(
                        f"{m}：{msg}" for m, msg in batch_errors.items()
                    )
                    st.error(
                        f"失敗模型：{failed_lines}。已保留成功模型的比較結果（{len(batch_results)}/{total_models}），目前比較尚未完整。",
                        title="部分模型訓練失敗",
                    )
                    if best_res is not None:
                        st.info(
                            f"目前已成功模型中最低測試 MAE：{best_res.model_name}（{best_res.test_mae:.2f} 點）｜"
                            f"MA20 基準 MAE：{base_str}｜相對改善率：{pct_str}",
                        )

            if batch_results:
                st.page_link(
                    "app_pages/evaluation_results.py",
                    label="前往「3 評估結果」查看"+batch_title,
                    icon=":material/monitoring:",
                )
