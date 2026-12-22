"""第 3 頁：評估結果。"""

from __future__ import annotations

from datetime import date
import math
from typing import Literal

import numpy as np
import pandas as pd
import streamlit as st
from hybrid import showcase

from ml_pipeline import (
    BASELINE_PRED_EXPORT_COL,
    BASELINE_VERSION,
    DATE_COL,
    FEATURE_CANDIDATES,
    TARGET_COL_DEFAULT,
    TrainingResult,
    build_comparison_export_df,
    build_comparison_summary_paragraphs,
    build_comparison_table_df,
    compute_baseline_improvement,
    compute_baseline_mae,
    compute_equal_scale_scatter_config,
    get_feature_candidates,
    rank_comparison_results,
)


def _render_placeholder_box(message: str) -> None:
    """在尚未訓練前顯示一致高度的圖表佔位框。"""
    with st.container(border=True, height=250, vertical_alignment="center"):
        st.caption(message)


def _build_metric_delta(
    improve: float | None,
    *,
    baseline_val: float | None = None,
    is_r2: bool = False,
) -> tuple[
    str | int | None,
    str | None,
    Literal["normal", "inverse", "off", "green", "red", "gray"],
    Literal["auto", "up", "down", "off"],
]:
    """依未四捨五入的改善值回傳 st.metric 所需的 delta、描述、顏色與箭頭方向。"""
    if improve is None or not math.isfinite(improve):
        return None, None, "off", "off"
    if abs(improve) < 1e-12:
        return 0, "與 MA20 基準無差異", "gray", "off"

    if is_r2:
        if improve > 0:
            return f"提升 +{improve:.4f}", None, "green", "up"
        return f"下降 {abs(improve):.4f}", None, "red", "down"

    pct_suffix = ""
    if (
        baseline_val is not None
        and math.isfinite(float(baseline_val))
        and float(baseline_val) != 0.0
    ):
        pct = abs(improve) / float(baseline_val) * 100.0
        pct_suffix = f"（{pct:.2f}%）"

    if improve > 0:
        return f"改善 {improve:.2f} 點{pct_suffix}", None, "green", "down"
    return f"退步 {abs(improve):.2f} 點{pct_suffix}", None, "red", "up"


def _is_comparison_config_stale(
    df: pd.DataFrame, comp_cfg: dict[str, object] | None
) -> bool:
    """檢查目前第 2 頁設定是否已與最近一次五種模型比較時的設定不同。"""
    if not comp_cfg:
        return False
    cur_target = str(st.session_state.get("target_col", TARGET_COL_DEFAULT))
    cur_features = tuple(
        col
        for col in get_feature_candidates(df, cur_target)
        if bool(st.session_state.get(f"feat_{col}", col in FEATURE_CANDIDATES))
    )
    is_custom = st.session_state.get("split_mode") == "自訂日期切分點"
    raw_custom_date = st.session_state.get("custom_split_date")
    cur_custom_date = (
        raw_custom_date.isoformat()
        if is_custom and isinstance(raw_custom_date, date)
        else None
    )
    current_sig: dict[str, object] = {
        "target_col": cur_target,
        "feature_cols": cur_features,
        "split_mode": "custom_date" if is_custom else "dataset_col",
        "custom_split_date": cur_custom_date,
        "cv_folds": int(st.session_state.get("cv_folds", 5)),
        "random_state": int(st.session_state.get("random_state", 42)),
        "rf_n_estimators": int(st.session_state.get("rf_n_estimators", 300)),
        "rf_max_depth": int(st.session_state.get("rf_max_depth", 8)),
        "rf_min_samples_leaf": int(st.session_state.get("rf_min_samples_leaf", 5)),
        "gb_n_estimators": int(st.session_state.get("gb_n_estimators", 200)),
        "gb_learning_rate": float(st.session_state.get("gb_learning_rate", 0.05)),
        "gb_max_depth": int(st.session_state.get("gb_max_depth", 4)),
        "ridge_alpha": float(st.session_state.get("ridge_alpha", 1.0)),
    }
    if comp_cfg.get("net") and comp_cfg["net"]!=st.session_state.get("net_options"):return True
    for key, val in current_sig.items():
        if comp_cfg.get(key) != val:
            return True
    return False


def _style_comparison_row(row: pd.Series) -> list[str]:
    """為排名第 1 列與 MA20 基準列加上低飽和度背景色，數值格式化交由 column_config。"""
    rank_val = str(row.get("排名", ""))
    if rank_val == "1":
        return ["background-color: #ECFDF5; font-weight: 600;" for _ in row]
    if rank_val == "基準":
        return ["background-color: #F8FAFC; color: #475569;" for _ in row]
    return ["" for _ in row]


df: pd.DataFrame = st.session_state["dataset_df"]
raw_result: TrainingResult | None = st.session_state.get("latest_result")
manual_result: TrainingResult | None = (
    raw_result
    if raw_result is not None
    and getattr(raw_result, "baseline_version", None) == BASELINE_VERSION
    else None
)

raw_comp_dict: dict[str, TrainingResult] = dict(
    st.session_state.get("comparison_results", {}) or {}
)
comp_dict: dict[str, TrainingResult] = {
    name: res
    for name, res in raw_comp_dict.items()
    if getattr(res, "baseline_version", None) == BASELINE_VERSION
}
comp_results_list: list[TrainingResult] = list(comp_dict.values())
comp_errors: dict[str, str] = dict(st.session_state.get("comparison_errors", {}) or {})
comp_config: dict[str, object] | None = st.session_state.get("comparison_config")
comp_run_id: int = int(st.session_state.get("comparison_run_id", 0))
comp_timestamp: str = str(st.session_state.get("comparison_timestamp", ""))
comp_is_complete: bool = bool(st.session_state.get("comparison_is_complete", False))

raw_history: list[dict[str, object]] = list(st.session_state.get("experiment_history", []))
history: list[dict[str, object]] = [rec for rec in raw_history if "MA20 MAE" in rec]
baseline_all_mae = compute_baseline_mae(
    df, target_col=str(st.session_state.get("target_col", TARGET_COL_DEFAULT))
)

st.title("評估結果")
mode=st.radio("結果來源",["七模型展示結果","自訂實驗"],horizontal=True,key="display_mode",persist_state="session")
demo=mode=="七模型展示結果"
if demo:
    if "demo_results" not in st.session_state:
        st.session_state["demo_results"]=showcase()
    comp_dict=st.session_state["demo_results"]
    comp_results_list=list(comp_dict.values())
    comp_errors={};comp_is_complete=True;comp_run_id=0;comp_config=None;comp_timestamp="七模型展示結果"
    manual_result=None
    st.caption("七分鐘版第 22、45 頁｜952 筆保留測試資料。GRU、LSTM 為三種子逐日平均，直方圖梯度提升樹採線上匯出值。原樣本含次日品質篩選，僅供歷史評估。")
else:
    st.caption("顯示本次連線的訓練結果。可在第 2 頁切換特徵與參數，重新訓練單一模型、五模型或七模型。")
count=7 if demo or (comp_config and comp_config.get("net")) else 5
title="七種模型比較" if count==7 else "五種模型比較"
source_key="demo_source" if demo else "single_eval_source"
tab_single,tab_compare=st.tabs(["單一模型評估",title],key="demo_tabs" if demo else "eval_tabs")

with tab_single:
    # 若已有五種模型比較結果，提供下拉選單直接檢視各完成模型（不重覆訓練，也不覆蓋手動訓練結果）
    result: TrainingResult | None = manual_result
    if comp_results_list:
        ranked_comp = rank_comparison_results(comp_results_list)
        prefix="專題展示：" if demo else f"批次比較 #{comp_run_id}："
        comp_options=[prefix+r.model_name for r in ranked_comp]
        source_options: list[str] = []
        if manual_result is not None:
            source_options.append("手動單一訓練")
        source_options.extend(comp_options)

        if st.session_state.get(source_key) not in source_options:
            selected_name = "GRU" if demo else st.session_state.get("selected_comparison_model")
            default_opt = (
                prefix+selected_name
                if selected_name in comp_dict
                else source_options[0]
            )
            st.session_state[source_key] = default_opt

        sel_col, dl_col = st.columns([3.2, 1.0], vertical_alignment="bottom")
        with sel_col:
            chosen_source = st.selectbox(
                "檢視模型結果來源",
                options=source_options,
                key=source_key,
                persist_state="session",
                help="可直接切換手動訓練結果或本次批次比較中任一已完成模型，無須重新訓練。",
            )
        if chosen_source == "手動單一訓練":
            result = manual_result
        else:

            chosen_model_name = chosen_source.removeprefix(prefix)
            result = comp_dict.get(chosen_model_name, manual_result)
            if result is not None and not demo:
                st.session_state["selected_comparison_model"] = result.model_name
    else:
        _, dl_col = st.columns([3.2, 1.0], vertical_alignment="center")

    with dl_col:
        csv_bytes = (
            result.eval_df.to_csv(index=False, encoding="utf-8-sig").encode("utf-8-sig")
            if result is not None
            else b""
        )
        st.download_button(
            "下載預測結果 CSV",
            data=csv_bytes,
            file_name=(
                f"ml_predictions_{result.model_name.lower().replace(' ', '_')}_run_{result.run_id}.csv"
                if result is not None
                else "ml_predictions.csv"
            ),
            mime="text/csv",
            width="stretch",
            disabled=(result is None),
            key="download_pred_csv",
        )

    kpi_cols = st.columns(5)
    if result is None:
        with kpi_cols[0]:
            st.metric(
                "基準 MAE（MA20，全體）",
                f"{baseline_all_mae:.2f}" if baseline_all_mae is not None else "—",
                help="使用全體資料的 range_ma20 動態計算之 MA20 基準 MAE。",
                border=True,
                height="stretch",
            )
        with kpi_cols[1]:
            st.metric("模型 MAE（測試期）", "—", border=True, height="stretch")
        with kpi_cols[2]:
            st.metric("模型 RMSE（測試期）", "—", border=True, height="stretch")
        with kpi_cols[3]:
            st.metric("模型 R²（測試期）", "—", border=True, height="stretch")
    else:
        improvements = compute_baseline_improvement(result)
        mae_delta, mae_desc, mae_color, mae_arrow = _build_metric_delta(
            improvements["mae_improve"],
            baseline_val=result.baseline_test_mae,
        )
        rmse_delta, rmse_desc, rmse_color, rmse_arrow = _build_metric_delta(
            improvements["rmse_improve"],
        )
        r2_delta, r2_desc, r2_color, r2_arrow = _build_metric_delta(
            improvements["r2_improve"],
            is_r2=True,
        )
        baseline_help = (
            f"MA20 測試期基準：MAE = {result.baseline_test_mae:.2f}、"
            f"RMSE = {result.baseline_test_rmse:.2f}、"
            f"R² = {result.baseline_test_r2:.4f}"
            if result.baseline_test_mae is not None
            and result.baseline_test_rmse is not None
            and result.baseline_test_r2 is not None
            else None
        )

        with kpi_cols[0]:
            st.metric(
                "基準 MAE（MA20，測試期）",
                f"{result.baseline_test_mae:.2f}" if result.baseline_test_mae is not None else "—",
                help=baseline_help,
                border=True,
                height="stretch",
            )
        with kpi_cols[1]:
            st.metric(
                "模型 MAE（測試期）",
                f"{result.test_mae:.2f}",
                delta=mae_delta,
                delta_description=mae_desc,
                delta_color=mae_color,
                delta_arrow=mae_arrow,
                border=True,
                height="stretch",
            )
        with kpi_cols[2]:
            st.metric(
                "模型 RMSE（測試期）",
                f"{result.test_rmse:.2f}",
                delta=rmse_delta,
                delta_description=rmse_desc,
                delta_color=rmse_color,
                delta_arrow=rmse_arrow,
                border=True,
                height="stretch",
            )
        with kpi_cols[3]:
            st.metric(
                "模型 R²（測試期）",
                f"{result.test_r2:.4f}",
                delta=r2_delta,
                delta_description=r2_desc,
                delta_color=r2_color,
                delta_arrow=r2_arrow,
                border=True,
                height="stretch",
            )
        all_note = (
            f" ｜ 全體資料 MA20 基準 MAE：{baseline_all_mae:.2f}"
            if baseline_all_mae is not None
            else ""
        )
        prefix_note="七模型展示結果" if demo else f"實驗 #{result.run_id}"
        cv_more=f"、RMSE：{result.cv_rmse_mean:.2f}、R²：{result.cv_r2_mean:.4f}" if np.isfinite(result.cv_rmse_mean) else "（原紀錄僅有五折平均 MAE）"
        st.caption(f"{prefix_note}（{result.model_name}）｜{result.cv_folds} 折時間序列驗證平均 MAE：{result.cv_mae_mean:.3f}{cv_more}{all_note}")
    with kpi_cols[4]:
        da=result.da if result else None
        st.metric("振幅方向 DA",f"{da:.2f}%" if da is not None else "—",border=True,height="stretch",help="預測與實際次日振幅相對當日的變化方向相同，即判斷正確。")
    if result:
        daily=result.eval_df
        if "判斷" in daily:
            good=(daily.判斷=="正確").sum()
            valid=daily.判斷.isin(["正確","錯誤"]).sum()
            st.caption(f"振幅擴大或縮小判對 {good}／{valid} 天，排除 {(daily.判斷=='持平排除').sum()} 天實際持平。DA 不代表價格漲跌或交易勝率。")
        with st.expander("逐日預測與交叉驗證明細"):
            if "判斷" in daily:
                selected=st.selectbox("預測發出日",daily.日期.tolist(),index=len(daily)-1)
                row=daily[daily.日期==selected].iloc[0]
                st.write(f"當日 {row.range_pts:.0f} 點，預測次日 {row.模型預測振幅:.2f} 點，實際 {row.實際振幅:.0f} 點。預測{row.預測方向}，實際{row.實際方向}，{row.判斷}。")
                st.dataframe(pd.crosstab(daily.實際方向,daily.預測方向).rename(columns=lambda x:"預測"+x))
            st.dataframe(daily,hide_index=True)
            if len(result.cv_fold_metrics):
                if result.cv_da is not None:st.caption(f"各折 DA 算術平均 {result.cv_da:.2f}%")
                st.dataframe(result.cv_fold_metrics,hide_index=True)
                st.download_button("下載逐折評分 CSV",result.cv_fold_metrics.to_csv(index=False).encode("utf-8-sig"),"folds.csv","text/csv")
            else:st.info("本次沒有可用的逐折預測。")
    row1_left, row1_right = st.columns(2)

    with row1_left:
        with st.container(border=True, height="stretch"):
            st.markdown("**預測值 vs 實際值**")
            if result is None:
                _render_placeholder_box("訓練後顯示散佈圖")
            else:
                eval_df = result.eval_df
                layout = compute_equal_scale_scatter_config(
                    eval_df["實際振幅"], eval_df["模型預測振幅"]
                )
                scatter_df = eval_df[["實際振幅", "模型預測振幅", DATE_COL]].copy()
                scatter_df["實際振幅"] = scatter_df["實際振幅"].round(2)
                scatter_df["模型預測振幅"] = scatter_df["模型預測振幅"].round(2)

                grid_w = int(layout["grid_width"])
                grid_h = int(layout["grid_height"])
                grid_top = int(layout["grid_top"])

                scatter_series: list[dict[str, object]] = [
                    {
                        "name": "測試樣本",
                        "type": "scatter",
                        "symbolSize": 6,
                        "itemStyle": {"color": "#2563EB", "opacity": 0.65},
                        "encode": {
                            "x": "實際振幅",
                            "y": "模型預測振幅",
                            "tooltip": [DATE_COL, "實際振幅", "模型預測振幅"],
                        },
                    }
                ]
                line_start = float(layout["line_start"])
                line_end = float(layout["line_end"])
                if line_end > line_start:
                    scatter_series.append(
                        {
                            "name": "Y = X",
                            "type": "line",
                            "silent": True,
                            "showSymbol": False,
                            "lineStyle": {"color": "#DC2626", "type": "dashed", "width": 1.5},
                            "data": [[line_start, line_start], [line_end, line_end]],
                        }
                    )

                st.echarts_chart(
                    {
                        "baseOption": {
                            "tooltip": {"trigger": "item"},
                            "legend": {"top": 0},
                            "grid": {
                                "top": grid_top,
                                "left": "center",
                                "width": grid_w,
                                "height": grid_h,
                            },
                            "dataset": {"source": scatter_df},
                            "xAxis": {
                                "type": "value",
                                "name": "實際振幅",
                                "nameLocation": "middle",
                                "nameGap": 26,
                                "min": layout["x_min"],
                                "max": layout["x_max"],
                            },
                            "yAxis": {
                                "type": "value",
                                "name": "模型預測振幅",
                                "min": layout["y_min"],
                                "max": layout["y_max"],
                            },
                            "series": scatter_series,
                        },
                        "media": layout["media"],
                    },
                    width="stretch",
                    height=316,
                    alt=f"{result.model_name} 測試期模型預測振幅與實際振幅散佈圖及 Y = X 參考線",
                )

    with row1_right:
        with st.container(border=True, height="stretch"):
            header_ts_left, header_ts_right = st.columns([1.8, 1.0], vertical_alignment="center")
            with header_ts_left:
                st.markdown("**時間序列：實際振幅與預測振幅**")
            with header_ts_right:
                show_baseline = st.toggle(
                    "顯示 MA20 基準",
                    value=True,
                    key="show_baseline_ts",
                    persist_state="session",
                    disabled=(
                        result is None
                        or BASELINE_PRED_EXPORT_COL
                        not in (result.eval_df.columns if result else [])
                    ),
                )
            if result is None:
                _render_placeholder_box("訓練後顯示折線圖（保留測試期 2020–2023）")
            else:
                eval_df = result.eval_df
                ts_cols = [DATE_COL, "實際振幅", "模型預測振幅"]
                series_spec: list[dict[str, object]] = [
                    {
                        "name": "實際振幅",
                        "type": "line",
                        "showSymbol": False,
                        "lineStyle": {"width": 1.5, "color": "#1E3A8A"},
                        "itemStyle": {"color": "#1E3A8A"},
                        "encode": {"x": DATE_COL, "y": "實際振幅"},
                    },
                    {
                        "name": "模型預測振幅",
                        "type": "line",
                        "showSymbol": False,
                        "lineStyle": {"width": 2, "color": "#EA580C"},
                        "itemStyle": {"color": "#EA580C"},
                        "encode": {"x": DATE_COL, "y": "模型預測振幅"},
                    },
                ]
                if show_baseline and BASELINE_PRED_EXPORT_COL in eval_df.columns:
                    ts_cols.append(BASELINE_PRED_EXPORT_COL)
                    series_spec.append(
                        {
                            "name": "MA20 基準振幅",
                            "type": "line",
                            "showSymbol": False,
                            "lineStyle": {"width": 1.5, "type": "dashed", "color": "#059669"},
                            "itemStyle": {"color": "#059669"},
                            "encode": {"x": DATE_COL, "y": BASELINE_PRED_EXPORT_COL},
                        }
                    )
                ts_df = eval_df[ts_cols].copy()
                for num_col in ts_cols[1:]:
                    ts_df[num_col] = pd.to_numeric(ts_df[num_col], errors="coerce").round(2)

                st.echarts_chart(
                    {
                        "tooltip": {"trigger": "axis"},
                        "legend": {"top": 0},
                        "grid": {"top": 34, "right": 18, "bottom": 62, "left": 48},
                        "dataset": {"source": ts_df},
                        "xAxis": {"type": "category", "boundaryGap": False},
                        "yAxis": {"type": "value", "name": "振幅(點)"},
                        "dataZoom": [
                            {"type": "inside"},
                            {"type": "slider", "height": 18, "bottom": 8},
                        ],
                        "series": series_spec,
                    },
                    height=300,
                    alt=f"{result.test_label} 時間序列實際振幅、模型預測振幅與 MA20 基準振幅比較",
                )

    row2_left, row2_right = st.columns(2)

    with row2_left:
        with st.container(border=True, height="stretch"):
            st.markdown("**殘差分布**")
            if result is None:
                _render_placeholder_box("訓練後顯示直方圖")
            else:
                residuals = result.eval_df["模型殘差"].to_numpy(dtype=float)
                counts, edges = np.histogram(residuals, bins=24)
                centers = [round(float((edges[i] + edges[i + 1]) / 2.0), 1) for i in range(len(counts))]
                hist_df = pd.DataFrame(
                    {
                        "殘差區間中點": [str(c) for c in centers],
                        "筆數": [int(c) for c in counts],
                    }
                )
                st.echarts_chart(
                    {
                        "tooltip": {"trigger": "axis"},
                        "grid": {"top": 24, "right": 16, "bottom": 42, "left": 48},
                        "dataset": {"source": hist_df},
                        "xAxis": {
                            "type": "category",
                            "name": "模型殘差 (實際 - 預測)",
                            "nameLocation": "middle",
                            "nameGap": 26,
                        },
                        "yAxis": {"type": "value", "name": "筆數"},
                        "series": [
                            {
                                "name": "樣本數",
                                "type": "bar",
                                "itemStyle": {"color": "#3B82F6", "borderRadius": [3, 3, 0, 0]},
                                "encode": {"x": "殘差區間中點", "y": "筆數"},
                            }
                        ],
                    },
                    height=280,
                    alt="測試期模型殘差分布直方圖",
                )

    with row2_right:
        with st.container(border=True, height="stretch"):
            network=result is not None and result.curves is not None and not result.curves.empty
            st.markdown("**訓練與驗證學習曲線**" if network else "**特徵重要度**")
            if result is None:
                _render_placeholder_box("訓練後顯示 range_ma20、range_pts、regime_post_2011 的重要度")
            elif network:
                curves=result.curves
                seed=st.selectbox("訓練種子",curves.種子.unique().tolist())
                curve=curves[curves.種子==seed]
                st.caption(f"內層驗證選用第 {int(curve.採用輪次.iloc[0])} 輪，誤差單位為點。")
                st.line_chart(curve,x="輪次",y=["訓練MAE","驗證MAE"],height=245)
                st.download_button("下載學習曲線 CSV",curves.to_csv(index=False).encode("utf-8-sig"),"curves.csv","text/csv")
            elif result.importance_df.empty:
                st.info("線上匯出檔沒有特徵重要度，請在自訂模式訓練後檢視。")
            else:
                if demo:st.caption("依原管線重算的訓練期置換重要度。" if result.model_name=="HistGradientBoosting" else "展示版採測試期置換重要度，依 MAE 增量正規化。")
                imp_df = result.importance_df.sort_values("重要性", ascending=True).copy()
                imp_df["百分比"] = (imp_df["重要性"] * 100.0).round(2)
                st.echarts_chart(
                    {
                        "tooltip": {"trigger": "axis", "valueFormatter": "%.2f%%"},
                        "grid": {"top": 18, "right": 28, "bottom": 34, "left": 125},
                        "dataset": {"source": imp_df[["特徵", "百分比"]]},
                        "xAxis": {"type": "value", "name": "重要度 (%)", "max": 100},
                        "yAxis": {"type": "category"},
                        "series": [
                            {
                                "name": "特徵重要度",
                                "type": "bar",
                                "barWidth": 20,
                                "itemStyle": {"color": "#2563EB", "borderRadius": [0, 4, 4, 0]},
                                "encode": {"x": "百分比", "y": "特徵"},
                            }
                        ],
                    },
                    height=280,
                    alt="模型特徵重要度排序長條圖",
                )

    with st.container(border=True):
        exp_header_left, exp_header_right = st.columns([1.0, 5.0], vertical_alignment="center")
        with exp_header_left:
            st.markdown("**實驗紀錄**")
        with exp_header_right:
            if not history:
                st.badge("尚無紀錄", color="blue")
            else:
                st.badge(f"{len(history)} 筆紀錄", color="blue")

        if not history:
            st.caption(
                "每次訓練會在此新增一列（模型、特徵、MA20 MAE、MAE 改善率、RMSE、R²），方便比較不同設定。"
            )
        else:
            hist_df = pd.DataFrame(history)
            st.dataframe(
                hist_df,
                hide_index=True,
                column_config={
                    "DA (%)":st.column_config.NumberColumn("DA",format="%.2f%%"),
                    "CV DA (%)":st.column_config.NumberColumn("CV DA",format="%.2f%%"),
                    "CV MAE": st.column_config.NumberColumn("CV MAE", format="%.2f"),
                    "測試 MAE": st.column_config.NumberColumn("測試 MAE", format="%.2f"),
                    "MA20 MAE": st.column_config.NumberColumn("MA20 MAE", format="%.2f"),
                    "MAE 改善率 (%)": st.column_config.NumberColumn("MAE 改善率 (%)", format="%.2f%%"),
                    "RMSE": st.column_config.NumberColumn("RMSE", format="%.2f"),
                    "R²": st.column_config.NumberColumn("R²", format="%.4f"),
                },
                alt="歷次訓練實驗設定與 MA20 基準比較紀錄表",
            )

    if history or st.session_state.get("batch_log"):
        with st.expander("下載單次與批次實驗紀錄"):
            log=pd.DataFrame(history+st.session_state.get("batch_log",[]))
            st.dataframe(log,hide_index=True)
            st.download_button("下載實驗紀錄 CSV",log.to_csv(index=False).encode("utf-8-sig"),"experiments.csv","text/csv")

with tab_compare:
    if not comp_results_list:
        if comp_errors:
            failed_detail = "；".join(f"{m}：{msg}" for m, msg in comp_errors.items())
            st.error(f"最近一次比較執行失敗：{failed_detail}", title="比較尚未成功")
        st.info("請前往特徵與模型設定，執行一鍵比較五種模型。", title="尚未執行五種模型比較")
        st.page_link(
            "app_pages/model_config.py",
            label="前往「2 特徵與模型設定」",
            icon=":material/tune:",
        )
    else:
        ranked_results = rank_comparison_results(comp_results_list)
        best_res = ranked_results[0]
        best_imp = compute_baseline_improvement(best_res)

        if _is_comparison_config_stale(df, comp_config):
            st.warning(
                "目前「特徵與模型設定」與本次批次比較不同；下方為先前記錄設定之比較結果，如需比較新設定請重新執行「一鍵比較五種模型」。",
                title="設定已變更",
            )
        if not comp_is_complete or comp_errors:
            failed_text = (
                "；".join(f"{m}：{msg}" for m, msg in comp_errors.items())
                if comp_errors
                else "部分模型未完成"
            )
            st.warning(
                f"本次{title}尚未完整（成功 {len(comp_results_list)}/{count}）：{failed_text}。",
                title="比較尚未完整",
            )

        export_df = build_comparison_export_df(
            ranked_results,
            batch_run_id=comp_run_id,
            batch_timestamp=comp_timestamp or best_res.timestamp,
        )
        comp_csv_bytes = export_df.to_csv(index=False, encoding="utf-8-sig").encode("utf-8-sig")

        meta_left, meta_right = st.columns([3.0, 1.2], vertical_alignment="center")
        with meta_left:
            st.caption(
                ("七分鐘發表版｜" if demo else f"批次實驗 B#{comp_run_id}（{comp_timestamp or best_res.timestamp}）｜") +
                f"目標：{best_res.target_col}｜特徵：{', '.join(best_res.feature_cols)}｜"
                f"訓練 {best_res.train_count:,} 筆（{best_res.train_date_range}）／"
                f"測試 {best_res.test_count:,} 筆（{best_res.test_date_range}）｜"
                f"{best_res.cv_folds} 折 TimeSeriesSplit"
            )
        with meta_right:
            st.download_button(
                "下載"+title+"結果 CSV",
                data=comp_csv_bytes,
                file_name=f"ml_{count}_models_comparison_batch_{comp_run_id}.csv",
                mime="text/csv",
                width="stretch",
                key="download_comparison_csv",
            )

        # 第一區：研究成果摘要
        summary_cols = st.columns(4)
        baseline = best_res.baseline_test_mae
        da, cv_da = best_res.da, best_res.cv_da
        with summary_cols[0]:
            st.metric(
                "測試 MAE 最低模型",
                best_res.model_name,
                delta=f"{len(ranked_results)} 種模型比較",
                delta_color="gray", delta_arrow="off",
                border=True, height="stretch",
            )
        with summary_cols[1]:
            st.metric(
                "最低測試 MAE",
                f"{best_res.test_mae:.2f} 點",
                delta=(f"MA20 基準 {baseline:.2f} 點"
                       if baseline is not None and math.isfinite(baseline) else "MA20 基準 —"),
                delta_color="gray", delta_arrow="off",
                border=True, height="stretch",
            )
        with summary_cols[2]:
            st.metric(
                "振幅方向準確率 DA",
                f"{da:.2f}%" if da is not None and math.isfinite(da) else "—",
                delta=(f"CV DA {cv_da:.2f}%"
                       if cv_da is not None and math.isfinite(cv_da) else "CV DA —"),
                delta_color="gray", delta_arrow="off",
                help="顯示測試 MAE 最低模型判對次日振幅擴大或縮小的比例，排除實際持平日。CV DA 為各折 DA 的算術平均。",
                border=True, height="stretch",
            )
        with summary_cols[3]:
            imp_pct = best_imp["mae_improve_pct"]
            imp_pts = best_imp["mae_improve"]
            if imp_pct is not None and math.isfinite(imp_pct) and imp_pts is not None:
                if imp_pct > 1e-12:
                    pct_delta = f"改善 {imp_pts:.2f} 點"
                    pct_color: Literal["green", "red", "gray"] = "green"
                    pct_arrow: Literal["up", "down", "off"] = "up"
                elif imp_pct < -1e-12:
                    pct_delta = f"退步 {abs(imp_pts):.2f} 點"
                    pct_color = "red"
                    pct_arrow = "down"
                else:
                    pct_delta = "與基準無差異"
                    pct_color = "gray"
                    pct_arrow = "off"
                st.metric(
                    "MAE 相對改善率",
                    f"{imp_pct:.2f}%",
                    delta=pct_delta,
                    delta_color=pct_color,
                    delta_arrow=pct_arrow,
                    border=True,
                    height="stretch",
                )
            else:
                st.metric("MAE 相對改善率", "—", border=True, height="stretch")

        # 第二區：模型績效排名表
        with st.container(border=True):
            st.markdown("**模型績效排名**")
            comp_table_df = build_comparison_table_df(
                ranked_results, include_baseline_row=True
            )
            styled_comp_df = comp_table_df.style.apply(_style_comparison_row, axis=1)
            st.dataframe(
                styled_comp_df,
                hide_index=True,
                column_config={
                    "排名": st.column_config.TextColumn("排名"),
                    "模型名稱": st.column_config.TextColumn("模型名稱"),
                    "DA (%)":st.column_config.NumberColumn("DA",format="%.2f%%"),
                    "CV DA (%)":st.column_config.NumberColumn("CV DA",format="%.2f%%"),
                    "CV MAE": st.column_config.NumberColumn("CV MAE", format="%.3f"),
                    "測試 MAE": st.column_config.NumberColumn("測試 MAE", format="%.3f"),
                    "測試 RMSE": st.column_config.NumberColumn("測試 RMSE", format="%.2f"),
                    "測試 R²": st.column_config.NumberColumn("測試 R²", format="%.4f"),
                    "MA20 基準 MAE": st.column_config.NumberColumn(
                        "MA20 基準 MAE", format="%.3f"
                    ),
                    "MAE 改善點數": st.column_config.NumberColumn(
                        "MAE 改善點數", format="%.3f"
                    ),
                    "MAE 改善率（%）": st.column_config.NumberColumn(
                        "MAE 改善率（%）", format="%.2f%%"
                    ),
                },
                alt="各模型與 MA20 基準於保留測試集之績效排名表",
            )
            st.caption(
                "DA 為測試期振幅方向準確率，CV DA 為各折準確率的算術平均。排名依本次保留測試集 MAE 排序。CV MAE 為訓練期間的時間序列交叉驗證結果，兩者反映不同期間的模型表現。"
            )

        # 第三區：視覺化圖表（並排兩張）
        chart_left, chart_right = st.columns(2)
        baseline_ref_mae = best_res.baseline_test_mae

        with chart_left:
            with st.container(border=True, height="stretch"):
                st.markdown(f"**{count} 種模型測試 MAE 比較**")
                st.caption("水平圓點圖｜橫軸為測試集 MAE（點），MAE 越低代表預測誤差越小")
                dot_rows: list[dict[str, object]] = []
                all_mae_vals = [float(r.test_mae) for r in ranked_results]
                if baseline_ref_mae is not None and math.isfinite(baseline_ref_mae):
                    all_mae_vals.append(float(baseline_ref_mae))
                raw_min = min(all_mae_vals)
                raw_max = max(all_mae_vals)
                mae_span = max(raw_max - raw_min, 0.5)
                x_dot_min = round(max(0.0, raw_min - mae_span * 0.28), 2)
                x_dot_max = round(raw_max + mae_span * 0.42, 2)

                for idx, r in enumerate(ranked_results):
                    val = round(float(r.test_mae), 3)
                    dot_rows.append(
                        {
                            "模型名稱": r.model_name,
                            "最低 MAE 模型": val if idx == 0 else None,
                            "其餘模型": val if idx > 0 else None,
                        }
                    )
                dot_df = pd.DataFrame(dot_rows)

                best_series: dict[str, object] = {
                    "name": "最低 MAE 模型",
                    "type": "scatter",
                    "symbolSize": 13,
                    "itemStyle": {"color": "#047857"},
                    "encode": {
                        "x": "最低 MAE 模型",
                        "y": "模型名稱",
                        "tooltip": ["模型名稱", "最低 MAE 模型"],
                    },
                    "label": {
                        "show": True,
                        "position": "right",
                        "formatter": "{@最低 MAE 模型}",
                        "color": "#047857",
                        "fontWeight": "bold",
                    },
                }
                if baseline_ref_mae is not None and math.isfinite(baseline_ref_mae):
                    best_series["markLine"] = {
                        "symbol": ["none", "none"],
                        "silent": True,
                        "lineStyle": {"color": "#EA580C", "type": "dashed", "width": 2},
                        "label": {
                            "show": True,
                            "position": "insideEndTop",
                            "formatter": f"MA20 基準：{baseline_ref_mae:.2f}",
                            "color": "#EA580C",
                            "fontWeight": "bold",
                        },
                        "data": [{"xAxis": round(float(baseline_ref_mae), 3)}],
                    }

                other_series: dict[str, object] = {
                    "name": "其餘模型",
                    "type": "scatter",
                    "symbolSize": 11,
                    "itemStyle": {"color": "#2563EB"},
                    "encode": {
                        "x": "其餘模型",
                        "y": "模型名稱",
                        "tooltip": ["模型名稱", "其餘模型"],
                    },
                    "label": {
                        "show": True,
                        "position": "right",
                        "formatter": "{@其餘模型}",
                        "color": "#1E293B",
                    },
                }

                st.echarts_chart(
                    {
                        "tooltip": {"trigger": "item"},
                        "legend": {"top": 0},
                        "grid": {
                            "top": 44,
                            "right": 34,
                            "bottom": 36,
                            "left": 12,
                            "containLabel": True,
                        },
                        "dataset": {"source": dot_df},
                        "xAxis": {
                            "type": "value",
                            "name": "測試 MAE（點，越低越好）",
                            "nameLocation": "middle",
                            "nameGap": 24,
                            "min": x_dot_min,
                            "max": x_dot_max,
                        },
                        "yAxis": {
                            "type": "category",
                            "inverse": True,
                            "splitLine": {"show": True, "lineStyle": {"type": "dotted"}},
                        },
                        "series": [best_series, other_series],
                    },
                    height=360 if count==7 else 310,
                    alt="各模型測試 MAE 水平圓點圖比較與 MA20 基準線",
                )

        with chart_right:
            with st.container(border=True, height="stretch"):
                st.markdown("**相較 MA20 基準的誤差改善率**")
                st.caption("水平長條圖｜以 0% 為基準線，正值代表優於 MA20、負值代表劣於 MA20")
                bar_rows: list[dict[str, object]] = []
                pct_vals: list[float] = [0.0]
                has_pos = False
                has_neg = False
                has_zero = False
                for r in ranked_results:
                    imp_r = compute_baseline_improvement(r)
                    pct_r = imp_r["mae_improve_pct"]
                    if pct_r is None or not math.isfinite(pct_r):
                        continue
                    pct_rounded = round(float(pct_r), 2)
                    pct_vals.append(pct_rounded)
                    is_pos = pct_r > 1e-12
                    is_neg = pct_r < -1e-12
                    is_zero = not is_pos and not is_neg
                    has_pos = has_pos or is_pos
                    has_neg = has_neg or is_neg
                    has_zero = has_zero or is_zero
                    bar_rows.append(
                        {
                            "模型名稱": r.model_name,
                            "正改善 (%)": pct_rounded if is_pos else None,
                            "負改善 (%)": pct_rounded if is_neg else None,
                            "無差異 (%)": 0.0 if is_zero else None,
                        }
                    )

                if not bar_rows:
                    _render_placeholder_box("目前資料無可計算之 MA20 基準改善率")
                else:
                    bar_df = pd.DataFrame(bar_rows)
                    keep_cols = ["模型名稱"]
                    if has_pos:
                        keep_cols.append("正改善 (%)")
                    if has_neg:
                        keep_cols.append("負改善 (%)")
                    if has_zero:
                        keep_cols.append("無差異 (%)")
                    bar_df = bar_df[keep_cols]
                    b_min = min(pct_vals)
                    b_max = max(pct_vals)
                    b_span = max(b_max - b_min, 1.0)
                    x_bar_min = round(min(0.0, b_min - b_span * 0.22), 2)
                    x_bar_max = round(max(0.0, b_max + b_span * 0.25), 2)

                    bar_series: list[dict[str, object]] = []
                    if has_pos:
                        bar_series.append(
                            {
                                "name": "優於 MA20（正改善）",
                                "type": "bar",
                                "barWidth": 18,
                                "barGap": "-100%",
                                "itemStyle": {
                                    "color": "#059669",
                                    "borderRadius": [0, 4, 4, 0],
                                },
                                "encode": {
                                    "x": "正改善 (%)",
                                    "y": "模型名稱",
                                    "tooltip": ["模型名稱", "正改善 (%)"],
                                },
                                "label": {
                                    "show": True,
                                    "position": "right",
                                    "formatter": "+{@正改善 (%)}%",
                                    "color": "#047857",
                                },
                            }
                        )
                    if has_neg:
                        bar_series.append(
                            {
                                "name": "劣於 MA20（負改善）",
                                "type": "bar",
                                "barWidth": 18,
                                "barGap": "-100%",
                                "itemStyle": {
                                    "color": "#DC2626",
                                    "borderRadius": [4, 0, 0, 4],
                                },
                                "encode": {
                                    "x": "負改善 (%)",
                                    "y": "模型名稱",
                                    "tooltip": ["模型名稱", "負改善 (%)"],
                                },
                                "label": {
                                    "show": True,
                                    "position": "left",
                                    "formatter": "{@負改善 (%)}%",
                                    "color": "#B91C1C",
                                },
                            }
                        )
                    if has_zero:
                        bar_series.append(
                            {
                                "name": "與 MA20 無差異",
                                "type": "bar",
                                "barWidth": 18,
                                "barGap": "-100%",
                                "itemStyle": {"color": "#64748B"},
                                "encode": {
                                    "x": "無差異 (%)",
                                    "y": "模型名稱",
                                    "tooltip": ["模型名稱", "無差異 (%)"],
                                },
                                "label": {
                                    "show": True,
                                    "position": "right",
                                    "formatter": "0.00%",
                                    "color": "#475569",
                                },
                            }
                        )
                    bar_series[0]["markLine"] = {
                        "symbol": ["none", "none"],
                        "silent": True,
                        "lineStyle": {"color": "#475569", "type": "solid", "width": 1.5},
                        "data": [{"xAxis": 0}],
                    }

                    st.echarts_chart(
                        {
                            "tooltip": {"trigger": "axis", "valueFormatter": "%.2f%%"},
                            "legend": {"top": 0},
                            "grid": {
                                "top": 38,
                                "right": 44,
                                "bottom": 36,
                                "left": 12,
                                "containLabel": True,
                            },
                            "dataset": {"source": bar_df},
                            "xAxis": {
                                "type": "value",
                                "name": "MAE 改善率（%）",
                                "nameLocation": "middle",
                                "nameGap": 24,
                                "min": x_bar_min,
                                "max": x_bar_max,
                            },
                            "yAxis": {
                                "type": "category",
                                "inverse": True,
                            },
                            "series": bar_series,
                        },
                        height=360 if count==7 else 310,
                        alt="各模型相較 MA20 基準的 MAE 改善率水平長條圖",
                    )

        from hybrid import bundle
        st.download_button("下載本次比較全部逐日預測 ZIP",bundle(ranked_results,export_df),"comparison.zip","application/zip")
        # 第四區：研究結果摘要
        first_para, second_para = build_comparison_summary_paragraphs(ranked_results)
        with st.container(border=True):
            st.markdown("**研究結果摘要**")
            st.markdown(first_para)
            st.caption(second_para)
