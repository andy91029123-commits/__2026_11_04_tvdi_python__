"""隨機抽樣與分層抽樣互動實驗.

從 practice1.ipynb 延伸的教學 App:
比較 train_test_split 隨機抽樣 vs stratify=y 分層抽樣
在類別不平衡資料上的差異.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st
from sklearn.model_selection import train_test_split

st.set_page_config(
    page_title="隨機抽樣與分層抽樣實驗",
    page_icon=":material/science:",
    layout="wide",
)

st.session_state.setdefault("random_state", 123)


def randomize_seed() -> None:
    st.session_state.random_state = int(np.random.randint(0, 201))


@st.cache_data
def load_data() -> pd.DataFrame:
    csv_path = Path(__file__).with_name("客戶違約資料集.csv")
    df = pd.read_csv(csv_path)
    return df


df = load_data()
y = df["是否違約"]
orig_ratio = float((y == "違約").mean())

st.title("隨機抽樣與分層抽樣互動實驗")
st.markdown(
    "用客戶違約資料集（85% 正常、15% 違約）實際操作一次抽樣，"
    "理解為什麼類別不平衡時需要 `stratify=y`。"
)

with st.sidebar:
    st.subheader("實驗參數", divider="rainbow")
    test_size = st.slider(
        "測試集比例",
        min_value=0.1,
        max_value=0.5,
        value=0.2,
        step=0.05,
        help="train_test_split 的 test_size",
    )
    st.slider(
        "隨機種子",
        min_value=0,
        max_value=200,
        key="random_state",
        help="同一個種子下比較隨機抽樣與分層抽樣才公平",
    )
    n_trials = st.slider(
        "重複模擬次數",
        min_value=20,
        max_value=500,
        value=100,
        step=20,
        help="每次換一個種子，重複抽樣看分佈穩定度",
    )
    st.button(
        "換一個隨機種子",
        icon=":material/shuffle:",
        width="stretch",
        key="shuffle_seed",
        on_click=randomize_seed,
    )

random_state: int = int(st.session_state.random_state)

# ---------- 單次抽樣 ----------
X = df[["年齡", "年收入_萬元", "信用評分"]]
_, _, _, y_test_r = train_test_split(
    X, y, test_size=test_size, random_state=random_state
)
_, _, _, y_test_s = train_test_split(
    X, y, test_size=test_size, random_state=random_state, stratify=y
)
r_ratio = float((y_test_r == "違約").mean())
s_ratio = float((y_test_s == "違約").mean())
r_bias = abs(r_ratio - orig_ratio)
s_bias = abs(s_ratio - orig_ratio)

st.subheader("資料總覽", divider="blue")
with st.container(horizontal=True):
    st.metric("總筆數", f"{len(df)} 筆", border=True)
    st.metric("正常比例", f"{1 - orig_ratio:.1%}", border=True)
    st.metric("違約比例", f"{orig_ratio:.1%}", border=True)
    st.metric("測試集筆數", f"{len(y_test_r)} 筆", border=True)

with st.container(border=True):
    st.markdown("**原始資料預覽**")
    st.dataframe(df.head(10), hide_index=True, alt="客戶違約資料集前 10 列預覽")

st.subheader("單次抽樣對比", divider="blue")
st.caption(f"目前種子 random_state={random_state}，測試集比例={test_size:.0%}")

with st.container(horizontal=True):
    st.metric("母體違約率", f"{orig_ratio:.1%}", border=True)
    st.metric(
        "隨機抽樣違約率",
        f"{r_ratio:.1%}",
        delta=f"{(r_ratio - orig_ratio):+.1%} 偏差",
        delta_color="inverse",
        border=True,
    )
    st.metric(
        "分層抽樣違約率",
        f"{s_ratio:.1%}",
        delta=f"{(s_ratio - orig_ratio):+.1%} 偏差",
        delta_color="inverse",
        border=True,
    )

col_chart, col_table = st.columns([3, 2])
with col_chart:
    with st.container(border=True):
        st.markdown("**違約率對比**")
        compare_df = pd.DataFrame(
            {
                "資料集": ["原始母體", "隨機抽樣測試集", "分層抽樣測試集"],
                "違約比例": [orig_ratio * 100, r_ratio * 100, s_ratio * 100],
            }
        ).set_index("資料集")
        st.bar_chart(
            compare_df,
            y="違約比例",
            y_label="違約比例 (%)",
            alt="原始母體與兩種抽樣測試集的違約率長條圖，分層抽樣貼近母體",
        )

with col_table:
    with st.container(border=True):
        st.markdown("**測試集組成**")
        detail = pd.DataFrame(
            {
                "抽樣方式": ["隨機抽樣", "分層抽樣"],
                "正常筆數": [
                    int((y_test_r == "正常").sum()),
                    int((y_test_s == "正常").sum()),
                ],
                "違約筆數": [
                    int((y_test_r == "違約").sum()),
                    int((y_test_s == "違約").sum()),
                ],
                "違約率": [f"{r_ratio:.1%}", f"{s_ratio:.1%}"],
                "與母體差距": [f"{r_bias:.1%}", f"{s_bias:.1%}"],
            }
        )
        st.dataframe(detail, hide_index=True, alt="兩種抽樣測試集組成對照表")

if r_bias > s_bias:
    st.success(
        "這次種子下，分層抽樣更接近母體。",
        icon=":material/check_circle:",
    )
elif r_bias < s_bias:
    st.warning(
        "這個種子下隨機抽樣剛好比較接近，但這只是運氣，多做幾次就會看出差異。",
        icon=":material/casino:",
    )
else:
    st.info("兩種方式這次結果相同，換個種子試試看。")

with st.expander("查看對應的 Python 程式碼"):
    st.code(
        f"""from sklearn.model_selection import train_test_split

# 隨機抽樣
_, _, _, y_test_r = train_test_split(
    X, y, test_size={test_size}, random_state={random_state}
)

# 分層抽樣：加上 stratify=y
_, _, _, y_test_s = train_test_split(
    X, y, test_size={test_size}, random_state={random_state}, stratify=y
)""",
        language="python",
    )

# ---------- 多次模擬 ----------
st.subheader("多次模擬：穩定度大考驗", divider="blue")
st.markdown(
    "換個想法：如果重複抽樣 100 次，哪種方法每次都穩定？下方以不同種子重複實驗。"
)

seeds = range(random_state, random_state + n_trials)
rand_ratios: list[float] = []
strat_ratios: list[float] = []
for s in seeds:
    _, _, _, yr = train_test_split(X, y, test_size=test_size, random_state=s)
    _, _, _, ys = train_test_split(
        X, y, test_size=test_size, random_state=s, stratify=y
    )
    rand_ratios.append(float((yr == "違約").mean()))
    strat_ratios.append(float((ys == "違約").mean()))

rand_arr = np.array(rand_ratios)
strat_arr = np.array(strat_ratios)

with st.container(horizontal=True):
    st.metric(
        "隨機抽樣平均違約率",
        f"{rand_arr.mean():.1%}",
        delta=f"標準差 {rand_arr.std():.2%}",
        delta_color="off",
        border=True,
    )
    st.metric(
        "分層抽樣平均違約率",
        f"{strat_arr.mean():.1%}",
        delta=f"標準差 {strat_arr.std():.2%}",
        delta_color="off",
        border=True,
    )
    bad = int((np.abs(rand_arr - orig_ratio) > 0.02).sum())
    st.metric(
        "隨機抽樣偏離母體超過 2% 的次數",
        f"{bad} / {n_trials}",
        border=True,
    )

traj = pd.DataFrame(
    {
        "第幾次實驗": np.arange(1, n_trials + 1),
        "隨機抽樣": rand_arr * 100,
        "分層抽樣": strat_arr * 100,
    }
).set_index("第幾次實驗")

tab_trend, tab_dist = st.tabs(["逐次趨勢", "分佈直方圖"], on_change="rerun")
if tab_trend.open:
    with tab_trend:
        with st.container(border=True):
            st.markdown("**每次抽樣的違約率走勢**")
            st.line_chart(
                traj,
                y=["隨機抽樣", "分層抽樣"],
                y_label="違約率 (%)",
                alt="多次重複抽樣下隨機抽樣波動大分層抽樣穩定的折線圖",
            )
if tab_dist.open:
    with tab_dist:
        with st.container(border=True):
            st.markdown("**違約率分佈**")
            bins = np.linspace(0, max(0.3, rand_arr.max() + 0.02), 13)
            labels = [f"{bins[i]:.1%}-{bins[i + 1]:.1%}" for i in range(len(bins) - 1)]
            hr, _ = np.histogram(rand_arr, bins=bins)
            hs, _ = np.histogram(strat_arr, bins=bins)
            hist_df = pd.DataFrame(
                {"區間": labels, "隨機抽樣": hr, "分層抽樣": hs}
            ).set_index("區間")
            st.bar_chart(
                hist_df,
                y=["隨機抽樣", "分層抽樣"],
                y_label="次數",
                alt="隨機抽樣違約率分散分層抽樣集中的直方圖",
            )

st.info(
    "觀念總結：在分類不平衡時，務必使用 stratify=y，讓訓練集與測試集都保持與母體一致的類別比例，"
    "否則模型評估會因為抽樣偏差而失真。",
    icon=":material/lightbulb:",
)
