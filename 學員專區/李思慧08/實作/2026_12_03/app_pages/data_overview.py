"""第 1 頁：資料總覽。"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from ml_pipeline import (
    BASELINE_COL,
    BASELINE_SOURCE_COL,
    DEV_SPLIT_VALUE,
    SPLIT_COL,
    TARGET_COL_DEFAULT,
    TEST_SPLIT_VALUE,
    SourceFileInfo,
    compute_dataset_overview,
)

df: pd.DataFrame = st.session_state["dataset_df"]
source_summaries: list[SourceFileInfo] | None = st.session_state.get("source_summaries")
target_col: str = str(st.session_state.get("target_col", TARGET_COL_DEFAULT))
overview = compute_dataset_overview(
    df,
    target_col=target_col,
    source_summaries=source_summaries,
)

st.title("資料總覽")
st.caption("檢視訓練集與測試集來源資料、切分比例、欄位角色與目標統計後，再進入建模設定。")

kpi_cols = st.columns(4)
with kpi_cols[0]:
    st.metric("總筆數", f"{overview.row_count:,}", border=True, height="stretch")
with kpi_cols[1]:
    derived_note = (
        f"另含{overview.derived_col_count}個衍生基準預測欄位"
        if overview.derived_col_count > 0
        else None
    )
    st.metric(
        "建模資料欄位數",
        f"{overview.col_count:,}",
        delta=derived_note,
        delta_color="off",
        delta_arrow="off",
        help="實際載入至建模 DataFrame 的欄位數；「基準預測Y（MA20）」於檢視時動態衍生，不納入模型輸入特徵數。",
        border=True,
        height="stretch",
    )
with kpi_cols[2]:
    has_dates = overview.date_min != "—" and overview.date_max != "—"
    date_span = f"{overview.date_min[:4]} – {overview.date_max[:4]}" if has_dates else "—"
    date_detail = f"{overview.date_min} ~ {overview.date_max}" if has_dates else None
    st.metric(
        "日期區間",
        date_span,
        delta=date_detail,
        delta_color="off",
        delta_arrow="off",
        help=f"完整日期區間：{date_detail}" if date_detail else None,
        border=True,
        height="stretch",
    )
with kpi_cols[3]:
    st.metric(
        "缺值欄位",
        f"{overview.missing_col_count:,}",
        border=True,
        height="stretch",
    )

top_left, top_right = st.columns(2)

with top_left:
    with st.container(border=True, height="stretch"):
        st.markdown("**資料來源與切分**")
        split_df = overview.split_summary
        if not split_df.empty and len(split_df) >= 2:
            dev_pct = float(split_df.iloc[0]["占比"])
            test_pct = round(100.0 - dev_pct, 1)
            bar_df = pd.DataFrame(
                {
                    "類別": ["資料集占比"],
                    str(split_df.iloc[0]["資料集"]): [dev_pct],
                    str(split_df.iloc[1]["資料集"]): [test_pct],
                }
            )
            st.echarts_chart(
                {
                    "tooltip": {"trigger": "item", "valueFormatter": "%.1f%%"},
                    "grid": {"top": 6, "bottom": 6, "left": 4, "right": 4},
                    "dataset": {"source": bar_df},
                    "xAxis": {"type": "value", "max": 100, "show": False},
                    "yAxis": {"type": "category", "show": False},
                    "series": [
                        {
                            "type": "bar",
                            "stack": "total",
                            "barWidth": 14,
                            "itemStyle": {"color": "#2563EB", "borderRadius": [6, 0, 0, 6]},
                        },
                        {
                            "type": "bar",
                            "stack": "total",
                            "barWidth": 14,
                            "itemStyle": {"color": "#D97706", "borderRadius": [0, 6, 6, 0]},
                        },
                    ],
                },
                height=34,
                alt=f"開發期占 {dev_pct:.1f}% 與保留測試期占 {test_pct:.1f}% 的切分比例",
            )
        st.dataframe(
            split_df[["資料集", "來源檔案", "期間", "筆數", "占比"]],
            hide_index=True,
            column_config={
                "筆數": st.column_config.NumberColumn("筆數", format="%d"),
                "占比": st.column_config.NumberColumn("占比", format="%.1f%%"),
            },
            alt="訓練集與測試集來源檔案、期間、筆數與占比摘要",
        )
        if source_summaries:
            source_notes = "、".join(
                f"{item['檔名']}（{item['原始列數']:,} 列 × {item['原始欄數']} 欄，{item['備註']}）"
                for item in source_summaries
            )
            st.caption(
                f"來源檔明細：{source_notes}。基準模型採用近20日平均振幅，作為次一交易日振幅的預測值。"
            )
        else:
            st.caption("基準模型採用近20日平均振幅，作為次一交易日振幅的預測值。")

with top_right:
    with st.container(border=True, height="stretch"):
        st.markdown(
            "**欄位角色**",
            help="直接取用 range_ma20 作為次日振幅預測基準，不額外增加模型輸入特徵。",
        )
        st.dataframe(
            overview.column_roles,
            hide_index=True,
            alt="資料集各欄位的資料型別與建模角色說明",
        )

mid_left, mid_right = st.columns(2)

with mid_left:
    with st.container(border=True, height="stretch"):
        st.markdown("**目標 Y 與欄位相關係數**")
        st.dataframe(
            overview.correlation_summary,
            hide_index=True,
            column_config={
                "相關係數": st.column_config.NumberColumn("相關係數", format="%.2f"),
            },
            alt="目標 Y 與各數值特徵欄位的相關係數",
        )

with mid_right:
    with st.container(border=True, height="stretch"):
        st.markdown("**目標 Y 分布統計**")
        stats = overview.target_stats
        stats_rows: list[dict[str, object]] = [
            {"統計項目": "平均數", "數值": stats["mean"]},
            {"統計項目": "中位數", "數值": stats["median"]},
            {"統計項目": "標準差", "數值": stats["std"]},
            {"統計項目": "最小值", "數值": stats["min"]},
            {"統計項目": "最大值", "數值": stats["max"]},
        ]
        if overview.baseline_mae is not None:
            stats_rows.append(
                {"統計項目": "MA20 基準 MAE（全體資料）", "數值": overview.baseline_mae}
            )
        st.dataframe(
            pd.DataFrame(stats_rows),
            hide_index=True,
            column_config={
                "數值": st.column_config.NumberColumn("數值", format="%,.2f"),
            },
            alt="目標 Y 的集中趨勢、離散程度與全體資料 MA20 基準 MAE 統計",
        )

train_file_name = (
    str(overview.source_files.iloc[0]["檔名"])
    if not overview.source_files.empty
    else "英鎊期貨_訓練集.csv"
)
test_file_name = (
    str(overview.source_files.iloc[1]["檔名"])
    if len(overview.source_files) > 1
    else "英鎊期貨_測試集.csv"
)

with st.container(border=True):
    with st.container(
        horizontal=True,
        vertical_alignment="center",
        horizontal_alignment="distribute",
    ):
        st.markdown("**資料預覽**")
        preview_options = [
            "全部來源（各前 3 列）",
            train_file_name,
            test_file_name,
        ]
        preview_choice = st.segmented_control(
            "預覽來源檔案",
            options=preview_options,
            default=preview_options[0],
            required=True,
            key="overview_preview_source",
            label_visibility="collapsed",
        )

    if preview_choice == train_file_name and SPLIT_COL in df.columns:
        preview_df = df[df[SPLIT_COL] == DEV_SPLIT_VALUE].head(5)
    elif preview_choice == test_file_name and SPLIT_COL in df.columns:
        preview_df = df[df[SPLIT_COL] == TEST_SPLIT_VALUE].head(5)
    elif SPLIT_COL in df.columns:
        preview_df = pd.concat(
            [
                df[df[SPLIT_COL] == DEV_SPLIT_VALUE].head(3),
                df[df[SPLIT_COL] == TEST_SPLIT_VALUE].head(3),
            ],
            ignore_index=True,
        )
    else:
        preview_df = df.head(5)

    if BASELINE_SOURCE_COL in preview_df.columns and BASELINE_COL not in preview_df.columns:
        preview_df = preview_df.assign(**{BASELINE_COL: preview_df[BASELINE_SOURCE_COL]})

    st.dataframe(
        preview_df,
        hide_index=True,
        alt="訓練集與測試集來源資料列預覽",
    )
