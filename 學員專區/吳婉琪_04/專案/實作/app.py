# -*- coding: utf-8 -*-
"""
咖啡單價預測系統（Streamlit 查詢頁面）
先執行 python 模型訓練.py 產生 模型.pkl，再執行 streamlit run app.py
"""
import joblib

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from 模型訓練 import 特徵, 讀取資料, 資料夾

st.set_page_config(page_title="咖啡單價預測系統", page_icon="☕", layout="wide")
st.header("☕ 咖啡單價預測系統")

檔 = joblib.load(資料夾 / "模型.pkl")
線性, 森林, 決策樹 = 檔["模型"]["線性迴歸"], 檔["模型"]["隨機森林"], 檔["模型"]["決策樹"]

df = 讀取資料()
df["月份"] = df["日期"].dt.strftime("%Y/%m")
df["線性迴歸"] = 線性.predict(df[特徵])
df["隨機森林"] = 森林.predict(df[特徵])
df["決策樹"] = 決策樹.predict(df[特徵])
df["XGBoost"] = df["日期"].map(檔["XGBoost預測"])          # 訓練時算好的預測值
顏色 = {"隨機森林": "tab:green", "XGBoost": "tab:purple", "決策樹": "tab:red", "線性迴歸": "tab:orange"}   # 和簡報的圖一樣
plt.rcParams["font.sans-serif"] = ["Microsoft JhengHei", "Noto Sans CJK JP", "Noto Sans CJK TC"]   # Windows 用正黑體，網路上用 Noto
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams.update({                                                   # 和網頁一樣的咖啡色系（.streamlit/config.toml）
    "figure.facecolor": "#FBF7F2", "axes.facecolor": "#FBF7F2", "savefig.facecolor": "#FBF7F2",
    "text.color": "#3E2723", "axes.labelcolor": "#7A6E66", "xtick.color": "#7A6E66", "ytick.color": "#7A6E66",
    "axes.edgecolor": "#E3D5C6", "axes.spines.top": False, "axes.spines.right": False,
    "grid.color": "#EADFD3", "xtick.major.size": 0, "ytick.major.size": 0, "font.size": 10})
最新 = df.iloc[-1]

左, 右 = st.columns([1, 2])

# ---------------------------------------------------------------- 1. 查詢預測單價
with 左.container(border=True, height="stretch"):
    st.subheader("查詢預測單價")
    月份 = st.selectbox("選擇月份（最上面是最新預測）", df["月份"][::-1])
    r = df[df["月份"] == 月份].iloc[0]
    st.metric("隨機森林預測（美元/公斤）", f"{r['隨機森林']:.2f}")
    a, b = st.columns(2)
    有實際 = pd.notna(r["進口單價"])
    a.metric("實際單價", f"{r['進口單價']:.2f}" if 有實際 else "尚未匯入")
    b.metric("線性迴歸預測", f"{r['線性迴歸']:.2f}")
    a.metric("上月單價", f"{r['上月單價']:.2f}")
    b.metric("預測誤差", f"{r['隨機森林'] - r['進口單價']:+.2f}" if 有實際 else "—")
    if not 有實際:
        st.caption("最新預測，還沒有實際單價")
    else:
        說明 = "這個月是測試資料" if r.name in 檔["測試"] else "這個月是訓練資料，模型已經看過"
        st.caption(說明 + ("；實際單價是初步值" if r["初步值"] == "是" else ""))

# ---------------------------------------------------------------- 2. 走勢圖
with 右.container(border=True, height="stretch"):
    st.subheader("每月實際與預測")
    甲, 乙 = st.columns(2)
    起 = 甲.slider("開始年份（模型用 2021/01 起的資料）", 2021, 2026, 2021)
    選 = 乙.multiselect("要比較的模型", list(顏色), list(顏色), placeholder="請選模型")
    圖 = df.set_index("日期")[["進口單價"] + 選].rename(columns={"進口單價": "實際單價"})
    圖 = 圖[圖.index.year >= 起]
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.plot(圖.index, 圖["實際單價"], color="#3E2723", linewidth=2.2, label="實際單價")
    for 名 in 選:
        ax.plot(圖.index, 圖[名], color=顏色[名], linewidth=1.3, label=名)
    ax.set_ylabel("美元/公斤")
    ax.grid(axis="y")
    ax.spines["left"].set_visible(False)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=len(選) + 1, frameon=False)
    fig.tight_layout()
    st.pyplot(fig)
    plt.close(fig)

左, 右 = st.columns(2)

# ---------------------------------------------------------------- 3. 試算
with 左.container(border=True, height="stretch"):
    st.subheader("試算：改變條件，單價會變多少？")
    甲, 乙 = st.columns(2)
    期貨 = 甲.slider("上月期貨（美分/磅）", 60.0, 420.0, float(round(最新["期貨_落後1月"], 1)), 0.1)
    運費 = 乙.slider("上月運費（遠洋運費指數）", 250.0, 650.0, float(round(最新["運費_落後1月"], 1)), 0.1)
    甲, 乙 = st.columns(2)
    缺口 = 甲.slider("合理價缺口（%）", -25.0, 40.0, float(round(最新["合理價缺口"] * 100, 1)), 0.1)
    匯率 = 乙.slider("上月匯率（台幣/美元）", 27.0, 35.0, float(round(最新["匯率_上月"], 2)), 0.01)
    條件 = pd.DataFrame([[期貨, 缺口 / 100, 匯率, 運費]], columns=特徵)
    丙, 丁 = st.columns(2)
    丙.metric("隨機森林試算（美元/公斤）", f"{森林.predict(條件)[0]:.2f}")
    丁.metric("線性迴歸試算", f"{線性.predict(條件)[0]:.2f}")

# ---------------------------------------------------------------- 4. 模型評估
with 右.container(border=True, height="stretch"):
    st.subheader("查看模型評估")
    st.table(檔["成績"].loc[list(顏色)].map("{:.3f}".format))
    st.caption("隨機森林分數最高，所以選用。R² 越接近 1 越好；MSE、RMSE 越小越好。隨機抽出 20% 測試，共 14 個月。")

st.caption("資料來源：財政部關務署（貨品號列 0901）、紐約咖啡期貨 KC=F、中央銀行、美國遠洋貨運價格指數（FRED PCU483111483111）。結果僅供參考。")
