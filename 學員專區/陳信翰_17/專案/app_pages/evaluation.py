"""模型評估分頁：A–E 比較、預測 vs 實際、特徵重要度、換種子重訓、上傳新模型替換。"""
import hashlib

import altair as alt
import pandas as pd
import streamlit as st

from demo_core import (CARD_LABEL, MODEL_PATH, ORIGINAL_SEED, RESULTS_PATH, ModelFormatError,
                       check_artifact, evaluate, importance, load_default_artifact, load_games,
                       load_results, retrain)

BLUE = "#66c0f4"      # config.toml 的 primaryColor
GRAY = "#8f98a0"      # 參考線

st.title("模型評估")

# ---------- 狀態 ----------
st.session_state.setdefault("eval_model", None)     # None = 原本的 A 版；否則 {name, key, art}
st.session_state.setdefault("upload_check", None)   # (sha, art 或 None, 錯誤訊息)
st.session_state.setdefault("retrain_runs", [])
st.session_state.setdefault("imp_results", {})

try:
    load_games()
    default_art = load_default_artifact()
    results = load_results()
except FileNotFoundError as e:
    st.error(f"找不到 {e.filename}。需要 steam_data_clean3.csv、non_game_list.csv 與 "
             f"{MODEL_PATH.parent.name} 資料夾。", title="缺少檔案")
    st.stop()

active = st.session_state.eval_model
if active is None:
    art, key, model_name = default_art, "A", "原本的 A 版隨機森林（model_output_v3/model_A.joblib）"
else:
    art, key, model_name = active["art"], active["key"], f"上傳的模型：{active['name']}"


def use_uploaded():
    sha, up_art, _ = st.session_state.upload_check
    st.session_state.eval_model = {"name": st.session_state.uploaded_model.name,
                                   "key": sha, "art": up_art}


def use_default():
    st.session_state.eval_model = None


# ---------- 更換模型 ----------
with st.container(border=True):
    st.markdown(f"**目前評估的模型**：{model_name}")
    if active is not None:
        st.button("還原為原本的 A 版", icon=":material/undo:", on_click=use_default, key="use_default")
    with st.expander("更換模型（上傳 joblib）", expanded=False):
        st.caption("只接受和 v3 同格式的 joblib dict：`model`（有 predict 的模型）、`columns`（特徵欄位清單）、"
                   "`fill`（訓練集中位數，pandas Series），且原價、DLC 數、成就數要取 log1p。"
                   "換上後，下面的指標、散布圖與特徵重要度都會用新模型在原本的測試集重算；"
                   "「預測」分頁仍固定使用 A 版。")
        st.caption("注意：joblib 載入時會執行檔案中的程式碼，請只上傳自己訓練的檔案。")
        up = st.file_uploader("模型檔", type=["joblib", "pkl"], key="uploaded_model")
        if up is not None:
            data = up.getvalue()
            sha = hashlib.sha256(data).hexdigest()[:16]
            if st.session_state.upload_check is None or st.session_state.upload_check[0] != sha:
                with st.spinner("檢查模型格式 …"):
                    try:
                        st.session_state.upload_check = (sha, check_artifact(data), None)
                    except ModelFormatError as e:
                        st.session_state.upload_check = (sha, None, str(e))
            _, up_art, err = st.session_state.upload_check
            if err:
                st.error(err, title="這個檔案不能換上")
            elif key == sha:
                st.success("目前正在使用這個模型。")
            else:
                st.success(f"格式正確：{type(up_art['model']).__name__}，{len(up_art['columns'])} 個特徵。")
                st.button("改用這個模型", type="primary", icon=":material/swap_horiz:",
                          on_click=use_uploaded, key="use_uploaded")

# ---------- A–E 比較表 ----------
st.subheader("A–E 版比較")
st.caption(f"讀取 {RESULTS_PATH.parent.name}/{RESULTS_PATH.name}（feature_model.py 的訓練結果）。"
           f"D 版是拿掉「Steam Trading Cards（{CARD_LABEL}）」特徵的版本。MAE_分鐘 是換回分鐘後的平均誤差。")
st.dataframe(
    results, hide_index=True, alt="A 到 E 五個資料版本、線性迴歸與隨機森林的 R² 與 MAE 比較表",
    column_config={
        "R2_訓練": st.column_config.NumberColumn("R² 訓練", format="%.3f"),
        "R2_測試": st.column_config.ProgressColumn("R² 測試", format="%.3f", min_value=0, max_value=0.4),
        "MAE_log": st.column_config.NumberColumn("MAE（log）", format="%.3f"),
        "MAE_分鐘": st.column_config.NumberColumn("MAE（分鐘）", format="%.1f"),
    },
)

# ---------- 預測 vs 實際 ----------
st.subheader("預測 vs 實際")
with st.spinner("在測試集上預測 …"):
    ev = evaluate(art, key)
ref = results[(results["版本"].str.startswith("A")) & (results["模型"] == "隨機森林")].iloc[0]
with st.container(horizontal=True):
    st.metric("測試集 R²", f"{ev['r2']:.3f}", border=True,
              delta=None if key == "A" else f"{ev['r2'] - ref['R2_測試']:+.3f} vs A 版",
              delta_color="normal")
    st.metric("平均誤差（小時）", f"{ev['mae_min'] / 60:.1f}", border=True,
              help=f"MAE {ev['mae_min']:,.1f} 分鐘")
    st.metric("平均誤差（log）", f"{ev['mae_log']:.3f}", border=True)
    st.metric("測試筆數", f"{ev['n_test']:,}", border=True)
st.caption(f"測試集：原本的切分（random_state={ORIGINAL_SEED}、20%），共 {ev['n_test']:,} 款。"
           + ("" if key == "A" else "若上傳的模型訓練時用過這些遊戲，分數會偏高。"))

pred = ev["pred"]
lo = float(min(pred["實際小時"].min(), pred["預測小時"].min()))
hi = float(max(pred["實際小時"].max(), pred["預測小時"].max()))
diag = pd.DataFrame({"實際小時": [lo, hi], "預測小時": [lo, hi]})


def log_axis() -> alt.Axis:
    return alt.Axis(values=[0.01, 0.1, 1, 10, 100, 1000, 10000], format="~g")


points = (
    alt.Chart(pred)
    .mark_circle(color=BLUE, opacity=0.35, size=22)
    .encode(
        x=alt.X("實際小時:Q", scale=alt.Scale(type="log"), title="實際遊玩時間中位數（小時，對數刻度）",
                axis=log_axis()),
        y=alt.Y("預測小時:Q", scale=alt.Scale(type="log"), title="預測（小時，對數刻度）",
                axis=log_axis()),
        tooltip=["遊戲:N", alt.Tooltip("實際小時:Q", format=",.1f"),
                 alt.Tooltip("預測小時:Q", format=",.1f")],
    )
)
line = alt.Chart(diag).mark_line(color=GRAY, strokeDash=[6, 4], strokeWidth=2).encode(
    x="實際小時:Q", y="預測小時:Q")
p10, p90 = pred["預測小時"].quantile([.1, .9])
a10, a90 = pred["實際小時"].quantile([.1, .9])
st.altair_chart((line + points).properties(height=460),
                alt=f"測試集預測 vs 實際散布圖，虛線為預測等於實際；八成預測落在 {p10:.1f} 到 "
                    f"{p90:.1f} 小時，實際值分布更廣")
st.caption(f"虛線＝預測完全等於實際，點越貼近虛線越準。中間八成的預測落在 {p10:.1f}–{p90:.1f} 小時，"
           f"實際值卻是 {a10:.1f}–{a90:.1f} 小時：模型傾向把預測往中間收斂，"
           "很短或很長的遊戲都猜不準。")

# ---------- 特徵重要度 ----------
st.subheader("特徵重要度")


@st.fragment
def importance_section():
    st.caption("方法同簡報第 14 頁：在測試集把某個特徵打亂（重複 5 次），看 R² 平均下降多少。"
               "下降越多，代表模型越依賴這個特徵。")
    done = st.session_state.imp_results.get(key)
    if done is None:
        n = len(art["columns"])
        holder = st.empty()
        with holder.container():
            st.info(f"要計算 {n} 個特徵 × 5 次打亂，A 版在這台電腦約需 1.5 分鐘；"
                    "算完會保留，換回同一個模型不必重算。", icon=":material/schedule:")
            clicked = st.button("計算特徵重要度", type="primary", icon=":material/play_arrow:",
                                key="imp_go")
        if not clicked:
            return
        holder.empty()
        with st.spinner("計算中（約 1.5 分鐘）…"):
            done = importance(art, key)
        st.session_state.imp_results[key] = done

    imp = done["table"]
    top = imp.head(15)
    bars = (
        alt.Chart(top)
        .mark_bar(color=BLUE, cornerRadiusTopRight=3, cornerRadiusBottomRight=3)
        .encode(
            x=alt.X("R²下降量:Q", title="打亂該特徵後 R² 下降量"),
            y=alt.Y("特徵:N", sort="-x", title=None, axis=alt.Axis(labelLimit=320)),
            tooltip=["特徵:N", alt.Tooltip("R²下降量:Q", format=".4f"),
                     alt.Tooltip("標準差:Q", format=".4f")],
        )
        .properties(height=440)
    )
    st.altair_chart(bars, alt=f"前 15 名重要特徵的橫條圖，第一名是 {top.iloc[0]['特徵']}")
    card_rank = imp.index[imp["特徵"].str.contains(CARD_LABEL)]
    if len(card_rank):
        note = (f"{CARD_LABEL}在這個模型排第 {card_rank[0] + 1} 名，但它也可能只是反映遊戲的規模、知名度，"
                f"不代表加了{CARD_LABEL}玩家就會玩更久。")
    else:
        note = f"這個模型沒有{CARD_LABEL}特徵（類似 D 版）。"
    st.caption(f"計算耗時 {done['seconds']:.0f} 秒。{note}")
    with st.expander("全部特徵的數值"):
        st.dataframe(imp, hide_index=True, alt="全部特徵的排列重要度與標準差",
                     column_config={"R²下降量": st.column_config.NumberColumn(format="%.4f"),
                                    "標準差": st.column_config.NumberColumn(format="%.4f")})


importance_section()

# ---------- 隨機切分重訓 ----------
st.subheader("隨機切分：結果穩不穩？")


@st.fragment
def retrain_section():
    st.caption("換一個亂數種子重新切出 20% 測試集，照 A 版流程（同樣的特徵規則、300 棵樹、min_samples_leaf=5）"
               "重訓隨機森林。這個種子同時決定「哪些遊戲被分到測試集」和「森林本身的隨機性」（每棵樹抽哪些樣本、"
               "考慮哪些特徵）；種子 42 就是原本的 A 版。")
    with st.container(horizontal=True, vertical_alignment="bottom"):
        seed = st.number_input("亂數種子", min_value=0, max_value=2**31 - 1, value=7, step=1,
                               key="retrain_seed", width=200)
        go = st.button("重新切分並重訓（約 15 秒）", type="primary", icon=":material/refresh:",
                       key="retrain_go")
    if go:
        with st.spinner(f"種子 {seed}：切分、組特徵、訓練 300 棵樹 …"):
            r = retrain(int(seed))
        runs = [x for x in st.session_state.retrain_runs if x["種子"] != r["種子"]]
        st.session_state.retrain_runs = runs + [r]

    runs = st.session_state.retrain_runs
    orig = {"種子": ORIGINAL_SEED, "說明": "原本（results.csv）", "訓練筆數": int(ref["訓練筆數"]),
            "測試筆數": int(ref["測試筆數"]), "R2_訓練": ref["R2_訓練"], "R2_測試": ref["R2_測試"],
            "MAE_log": ref["MAE_log"], "MAE_分鐘": ref["MAE_分鐘"], "秒數": None}
    if runs:
        last = runs[-1]
        with st.container(horizontal=True):
            st.metric("原本 R²（種子 42）", f"{ref['R2_測試']:.3f}", border=True)
            st.metric(f"本次 R²（種子 {last['種子']}）", f"{last['R2_測試']:.3f}", border=True,
                      delta=f"{last['R2_測試'] - ref['R2_測試']:+.3f}")
            st.metric(f"本次平均誤差（種子 {last['種子']}）", f"{last['MAE_分鐘'] / 60:.1f} 小時", border=True,
                      help="MAE（分鐘）會被少數 1,000 小時以上的極端遊戲是否落在測試集大幅影響")
            st.metric("本次耗時", f"{last['秒數']:.0f} 秒", border=True)
    table = pd.DataFrame([orig] + [{**r, "說明": "重訓"} for r in runs]).drop(columns=["訓練秒數"],
                                                                            errors="ignore")
    if len(runs) >= 2:
        r2s = pd.Series([r["R2_測試"] for r in runs])
        st.caption(f"已試 {len(runs)} 個種子：測試 R² 介於 {r2s.min():.3f}–{r2s.max():.3f}，"
                   f"平均 {r2s.mean():.3f}。")
    st.dataframe(
        table[["種子", "說明", "訓練筆數", "測試筆數", "R2_訓練", "R2_測試", "MAE_log", "MAE_分鐘", "秒數"]],
        hide_index=True, alt="原本切分與各亂數種子重訓結果的比較表",
        column_config={
            "R2_訓練": st.column_config.NumberColumn("R² 訓練", format="%.3f"),
            "R2_測試": st.column_config.NumberColumn("R² 測試", format="%.3f"),
            "MAE_log": st.column_config.NumberColumn("MAE（log）", format="%.3f"),
            "MAE_分鐘": st.column_config.NumberColumn("MAE（分鐘）", format="%.1f"),
            "秒數": st.column_config.NumberColumn("耗時（秒）", format="%.1f"),
        },
    )


retrain_section()
