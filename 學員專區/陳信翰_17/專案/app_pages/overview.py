"""資料概覽分頁：steam_data_clean3.csv 排除 30 款非遊戲後（23,605 筆），現場計算。"""
import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

from demo_core import DATA_PATH, TARGET, load_games

st.title("資料概覽")
st.caption("資料：steam_data_clean3.csv，排除 30 款非遊戲（與 feature_model.py 相同：non_game_list.csv 的"
           "「1_軟體」22 款＋人工判斷 8 款）。以下數字都在開啟頁面時現場計算。")

try:
    g = load_games()
except FileNotFoundError as e:
    st.error(f"找不到資料檔：{e.filename or DATA_PATH}", title="無法讀取資料")
    st.stop()

df = g["df"]
y = df[TARGET]

with st.container(horizontal=True):
    st.metric("分析用筆數", f"{len(df):,}", border=True,
              help=f"clean3 原有 {g['raw_rows']:,} 筆，排除 {len(g['excluded'])} 款非遊戲")
    st.metric("欄位數", df.shape[1], border=True)
    st.metric("遊玩時間中位數（全體的中位數）", f"{y.median() / 60:.1f} 小時", border=True,
              help=f"{y.median():,.0f} 分鐘")
    st.metric("平均", f"{y.mean() / 60:.1f} 小時", border=True,
              help="平均被少數極端值拉高，遠大於中位數")

# ---------- 遊玩時間中位數的基本統計 ----------
st.subheader("遊玩時間中位數（Median playtime forever）")
left, right = st.columns([2, 3])

pcts = [.01, .05, .25, .5, .75, .95, .99]
desc = y.describe(percentiles=pcts)
labels = {"count": "筆數", "mean": "平均", "std": "標準差", "min": "最小值", "max": "最大值",
          "1%": "1%", "5%": "5%", "25%": "25%（Q1）", "50%": "50%（中位數）",
          "75%": "75%（Q3）", "95%": "95%", "99%": "99%"}
stats = pd.DataFrame({"統計量": [labels[i] for i in desc.index],
                      "分鐘": desc.to_numpy(),
                      "小時": desc.to_numpy() / 60})
stats.loc[stats["統計量"] == "筆數", "小時"] = np.nan
left.dataframe(
    stats, hide_index=True, alt="遊玩時間中位數的描述統計，單位分鐘與小時",
    column_config={"分鐘": st.column_config.NumberColumn(format="%,.1f"),
                   "小時": st.column_config.NumberColumn(format="%,.2f")},
)
left.caption(f"偏度：原始 {y.skew():.2f}，取 log1p 後 {np.log1p(y).skew():.2f}。"
             f"超過 1,000 小時（60,000 分鐘）有 {(y > 60000).sum()} 款。"
             "分布極度右偏，所以模型預測的是 log1p(分鐘)。")

# 直方圖：分箱在 log10(分鐘) 上等寬、從 1 分鐘起算（時數是整數分鐘，從小時切會出現空箱），x 軸顯示小時
edges = 10 ** np.arange(0, np.log10(y.max()) + 0.25, 0.25)
counts, _ = np.histogram(y, bins=edges)
hist = pd.DataFrame({"起": edges[:-1] / 60, "迄": edges[1:] / 60, "遊戲數": counts})
chart = (
    alt.Chart(hist)
    .mark_bar(color="#66c0f4", cornerRadiusTopLeft=3, cornerRadiusTopRight=3)
    .encode(
        x=alt.X("起:Q", scale=alt.Scale(type="log"), title="遊玩時間中位數（小時，對數刻度）",
                axis=alt.Axis(values=[0.01, 0.1, 1, 10, 100, 1000, 10000], format="~g")),
        x2="迄:Q",
        y=alt.Y("遊戲數:Q", title="遊戲數"),
        tooltip=[alt.Tooltip("起:Q", title="從（小時）", format=",.2f"),
                 alt.Tooltip("迄:Q", title="到（小時）", format=",.2f"),
                 alt.Tooltip("遊戲數:Q", format=",")],
    )
    .properties(height=320)
)
right.altair_chart(chart, alt="遊玩時間中位數分布直方圖，小時取對數刻度，大多數遊戲落在 1 到 10 小時")

# ---------- 欄位 ----------
st.subheader("欄位")
cols = pd.DataFrame({
    "欄位": df.columns,
    "型態": df.dtypes.astype(str).to_numpy(),
    "非空值": df.notna().sum().to_numpy(),
    "缺值": df.isna().sum().to_numpy(),
    "缺值%": (df.isna().mean() * 100).to_numpy(),
    "不重複值": df.nunique().to_numpy(),
    "範例": [str(df[c].dropna().iloc[0])[:60] if df[c].notna().any() else "" for c in df.columns],
})
st.dataframe(cols, hide_index=True, alt="clean3 的 21 個欄位：型態、缺值與範例值",
             column_config={"缺值%": st.column_config.NumberColumn(format="%.2f%%")})

with st.expander(f"排除的 {len(g['excluded'])} 款非遊戲"):
    st.dataframe(g["excluded"], hide_index=True, alt="被排除的非遊戲清單")
