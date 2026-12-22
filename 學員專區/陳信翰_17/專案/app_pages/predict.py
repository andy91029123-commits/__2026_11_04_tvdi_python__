"""預測分頁：原本 app.py 的預測功能，模型固定用 A 版（不受模型評估頁的「更換模型」影響）。"""
import datetime as dt

import numpy as np
import pandas as pd
import streamlit as st

from demo_core import MODEL_PATH, load_default_artifact

REF_DATE = dt.date(2026, 12, 14)          # 與訓練時計算「上架天數」的基準日相同
CARD = "功能_Steam Trading Cards"
SOFTWARE = {"Movie", "Utilities", "Audio Production", "Software Training", "Accounting",
            "Animation & Modeling", "Game Development", "Design & Illustration",
            "Video Production", "Photo Editing", "Web Publishing"}
KEEP = "session"                          # 切換分頁再回來時保留輸入

try:
    art = load_default_artifact()         # 已設定 n_jobs=1：單筆預測不需要平行運算
except FileNotFoundError:
    st.error(f"找不到模型檔：{MODEL_PATH}\n請先執行 feature_model.py。")
    st.stop()

model, cols, fill = art["model"], list(art["columns"]), art["fill"]


def options(prefix):
    return sorted(c[len(prefix):] for c in cols if c.startswith(prefix))


GENRES = [g for g in options("類型_") if g not in SOFTWARE]
TAGS = options("標籤_")
FEATS = [f for f in options("功能_") if f != "Steam Trading Cards"]
DEFAULT_LANG = int(round(float(fill.get("語言數", 5))))

# ---------- 預設值與範例 ----------
DEFAULTS = dict(genres=[], tags=[], feats=[], price=9.99, rel=dt.date(2022, 1, 1),
                ach=20, card=False, zh=False, dlc=0, lang=DEFAULT_LANG, audio=False)
for k, v in DEFAULTS.items():
    st.session_state.setdefault(k, v)

EXAMPLES = {
    "範例 1：RPG／策略、有交換卡牌": dict(genres=["RPG", "Strategy"], price=19.99,
                                  rel=dt.date(2020, 6, 1), ach=50, card=True, zh=True),
    "範例 2：動作、無交換卡牌": dict(genres=["Action"], price=9.99,
                              rel=dt.date(2020, 6, 1), ach=10, card=False, zh=False),
}


def load_example(name):
    st.session_state.update(DEFAULTS)
    ex = dict(EXAMPLES[name])
    ex["genres"] = [g for g in ex.get("genres", []) if g in GENRES]
    st.session_state.update(ex)


# ---------- 介面 ----------
st.title("🎮 Steam 單機遊戲遊玩時間預測")
st.caption("輸入遊戲規格，模型會估計這類遊戲的「遊玩時間中位數」。僅供課堂示範。")

with st.container(width=900):
    c1, c2 = st.columns(2)
    for col_, name in zip((c1, c2), EXAMPLES):
        col_.button(name, on_click=load_example, args=(name,), width="stretch")

    st.multiselect("遊戲類型", GENRES, key="genres", persist_state=KEEP)
    a, b = st.columns(2)
    a.number_input("原價（資料集單位，通常為美元；0 代表免費）", min_value=0.0, step=1.0,
                   format="%.2f", key="price", persist_state=KEEP)
    b.date_input("上架日期", min_value=dt.date(2003, 1, 1), max_value=dt.date(2026, 12, 31),
                 key="rel", persist_state=KEEP)
    a.number_input("成就數", min_value=0, step=1, key="ach", persist_state=KEEP)
    b.write("")
    b.checkbox("有 Steam 交換卡牌", key="card", persist_state=KEEP,
               help="Steam Trading Cards：玩遊戲可掉落、能在社群市集交易的交換卡牌，"
                    "不是「卡牌遊戲」這種遊戲類型。")
    b.checkbox("支援中文（繁或簡）", key="zh", persist_state=KEEP)

    with st.expander("進階設定"):
        st.multiselect("玩法標籤（資料中最常見的 30 個）", TAGS, key="tags", persist_state=KEEP)
        st.multiselect("其他功能", FEATS, key="feats", persist_state=KEEP)
        x, y_ = st.columns(2)
        x.number_input("DLC 數", min_value=0, step=1, key="dlc", persist_state=KEEP)
        y_.number_input("支援語言數", min_value=1, step=1, key="lang", persist_state=KEEP)
        st.checkbox("有完整配音", key="audio", persist_state=KEEP)

    # ---------- 組成特徵並預測 ----------
    s = st.session_state
    row = pd.Series(0.0, index=cols)
    price = float(s.price)
    days = max((REF_DATE - s.rel).days, 0)
    row["原價"] = np.log1p(price)              # 訓練時價格、DLC、成就數都取過 log1p
    row["是否免費"] = int(price == 0)
    row["上架天數"] = days
    row["DLC數"] = np.log1p(s.dlc)
    row["成就數"] = np.log1p(s.ach)
    row["語言數"] = s.lang
    row["語言數異常"] = 0
    row["支援中文"] = int(s.zh)
    row["完整配音"] = int(s.audio)
    for g in s.genres:
        row[f"類型_{g}"] = 1
    for t in s.tags:
        row[f"標籤_{t}"] = 1
    for f in s.feats:
        row[f"功能_{f}"] = 1
    if CARD in row.index:
        row[CARD] = int(s.card)

    pred_log = float(model.predict(pd.DataFrame([row])[cols])[0])
    hours = np.expm1(pred_log) / 60

    st.divider()
    st.metric("預估遊玩時間中位數", f"約 {hours:.1f} 小時")
    st.caption("模型：隨機森林 A 版（測試集平均誤差約 8 小時）。結果反映資料中的關聯，"
               "不代表「加上某個功能就會讓玩家玩更久」。")
