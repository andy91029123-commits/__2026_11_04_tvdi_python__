# -*- coding: utf-8 -*-
"""黃金、WTI 原油與新台幣匯率互動式儀表板
以專題既有 CSV 建立的 SQLite 資料庫為資料來源。
"""
from pathlib import Path
import sqlite3
import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go

ROOT = Path(__file__).resolve().parent
DB = ROOT / "gold_oil_project.db"

st.set_page_config(page_title="黃金與原油機器學習儀表板", page_icon="📊", layout="wide")
st.title("黃金 × WTI 原油 × 新台幣匯率")
st.caption("互動式專題儀表板｜資料來自專題既有 CSV，並匯入 SQLite 資料庫")

if not DB.exists():
    st.error("尚未建立資料庫。請先在專題根目錄執行：python setup_database.py")
    st.stop()

@st.cache_data
def load_table(table):
    with sqlite3.connect(DB) as conn:
        return pd.read_sql_query(f'SELECT * FROM "{table}"', conn)

tables = set()
with sqlite3.connect(DB) as conn:
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}

def get_table(candidates):
    for name in candidates:
        if name in tables:
            return load_table(name)
    return pd.DataFrame()

raw = get_table(["monthly_data", "gold_oil_fx_monthly_2000_2025"])
pred = get_table(["model_predictions"])
metrics = get_table(["model_comparison"])
yearly = get_table(["yearly_error_summary"])
price_corr = get_table(["price_level_correlation"])
change_corr = get_table(["monthly_change_correlation"])

if raw.empty:
    st.error("資料庫中找不到月資料表。請確認 data/gold_oil_fx_monthly_2000_2025.csv 存在並重新執行 setup_database.py。")
    st.stop()

date_col = "date" if "date" in raw.columns else raw.columns[0]
raw[date_col] = pd.to_datetime(raw[date_col], errors="coerce")
raw = raw.dropna(subset=[date_col]).sort_values(date_col)

numeric_cols = [c for c in raw.columns if c != date_col and pd.api.types.is_numeric_dtype(raw[c])]
if len(numeric_cols) < 3:
    st.warning("月資料欄位不足三個數值欄位，請檢查原始 CSV 欄位。")
    st.stop()

# Recognize project columns, with positional fallback to source CSV order.
gold = "gold_usd_per_troy_oz" if "gold_usd_per_troy_oz" in raw.columns else numeric_cols[0]
wti = "wti_usd_per_barrel" if "wti_usd_per_barrel" in raw.columns else numeric_cols[1]
fx = "twd_per_usd" if "twd_per_usd" in raw.columns else numeric_cols[2]

st.sidebar.header("互動篩選")
min_date, max_date = raw[date_col].min().date(), raw[date_col].max().date()
date_range = st.sidebar.date_input("資料日期區間", value=(min_date, max_date), min_value=min_date, max_value=max_date)
if isinstance(date_range, tuple) and len(date_range) == 2:
    start, end = pd.Timestamp(date_range[0]), pd.Timestamp(date_range[1])
    view = raw[(raw[date_col] >= start) & (raw[date_col] <= end)]
else:
    view = raw.copy()

st.sidebar.caption("切換日期區間後，圖表與資料表會同步更新。")

c1,c2,c3,c4 = st.columns(4)
c1.metric("原始月資料筆數", f"{len(raw):,}")
c2.metric("目前篩選筆數", f"{len(view):,}")
c3.metric("起始月份", view[date_col].min().strftime("%Y-%m") if not view.empty else "—")
c4.metric("最新月份", view[date_col].max().strftime("%Y-%m") if not view.empty else "—")

tab1,tab2,tab3,tab4 = st.tabs(["價格趨勢", "模型評估", "預測回測", "資料查詢"])

with tab1:
    st.subheader("三項變數歷史趨勢")
    selected = st.multiselect("選擇要顯示的變數", [gold,wti,fx], default=[gold,wti,fx],
                              format_func=lambda x: {gold:"黃金價格（美元／金衡盎司）",wti:"WTI 原油（美元／桶）",fx:"美元兌新台幣（新台幣／美元）"}.get(x,x))
    if selected and not view.empty:
        long = view[[date_col]+selected].melt(id_vars=date_col, var_name="變數", value_name="數值")
        names={gold:"黃金價格",wti:"WTI 原油價格",fx:"美元兌新台幣"}
        long["變數"]=long["變數"].map(names).fillna(long["變數"])
        fig=px.line(long,x=date_col,y="數值",color="變數",markers=False)
        fig.update_layout(height=480,legend_title_text="",xaxis_title="月份",yaxis_title="原始數值（各變數單位不同）")
        st.plotly_chart(fig,use_container_width=True)
        st.info("三項變數的計價單位不同；同圖主要用來觀察各自走勢，不宜直接比較數值大小。")
    st.subheader("價格水準相關係數")
    if not view.empty:
        corr=view[[gold,wti,fx]].corr(numeric_only=True)
        corr.index=["黃金","WTI 原油","美元／新台幣"]
        corr.columns=["黃金","WTI 原油","美元／新台幣"]
        st.plotly_chart(px.imshow(corr,text_auto=".3f",zmin=-1,zmax=1,color_continuous_scale="RdBu_r",
                                  aspect="auto",title="依目前篩選日期重新計算 Pearson 相關係數"),
                        use_container_width=True)

with tab2:
    st.subheader("模型整體效能")
    if not metrics.empty:
        st.dataframe(metrics,use_container_width=True,hide_index=True)
        if {"Model","MAE"}.issubset(metrics.columns):
            st.plotly_chart(px.bar(metrics,x="Model",y="MAE",title="模型 MAE 比較（越低越好）",text_auto=".3f"),
                            use_container_width=True)
    else:
        st.warning("資料庫尚無 model_comparison.csv 對應資料表。")
    st.subheader("年度預測誤差")
    if not yearly.empty:
        st.dataframe(yearly,use_container_width=True,hide_index=True)
        if "year" in yearly.columns:
            cols=[c for c in ["linear_MAE","baseline_MAE","forest_MAE"] if c in yearly.columns]
            if cols:
                yl=yearly.melt(id_vars="year",value_vars=cols,var_name="模型",value_name="MAE")
                st.plotly_chart(px.line(yl,x="year",y="MAE",color="模型",markers=True,title="年度 MAE 變化"),
                                use_container_width=True)
    else:
        st.warning("資料庫尚無 yearly_error_summary.csv 對應資料表。")

with tab3:
    st.subheader("實際黃金價格與模型預測比較")
    if not pred.empty:
        datep="date" if "date" in pred.columns else pred.columns[0]
        pred[datep]=pd.to_datetime(pred[datep],errors="coerce")
        st.dataframe(pred,use_container_width=True,hide_index=True)
        ycols=[c for c in ["actual_gold_price","baseline_prediction","linear_prediction","random_forest_prediction"] if c in pred.columns]
        if ycols:
            pl=pred.melt(id_vars=datep,value_vars=ycols,var_name="序列",value_name="黃金價格")
            labels={"actual_gold_price":"實際價格","baseline_prediction":"基準模型","linear_prediction":"線性迴歸","random_forest_prediction":"隨機森林"}
            pl["序列"]=pl["序列"].map(labels).fillna(pl["序列"])
            st.plotly_chart(px.line(pl,x=datep,y="黃金價格",color="序列",title="測試資料回測結果"),
                            use_container_width=True)
        st.caption("此頁顯示歷史測試資料回測，不是即時行情，也不是未來月份保證價格。")
    else:
        st.warning("資料庫尚無 model_predictions.csv 對應資料表。")

with tab4:
    st.subheader("依日期查詢原始月資料")
    st.dataframe(view,use_container_width=True,hide_index=True)
    st.download_button("下載目前篩選資料 CSV",view.to_csv(index=False).encode("utf-8-sig"),
                       file_name="filtered_gold_oil_fx_data.csv",mime="text/csv")

st.divider()
st.caption("資料庫來源：專題既有 data/ 與 outputs/ CSV。此儀表板不連接即時行情 API；更新 CSV 後重新執行資料庫匯入即可更新。")
