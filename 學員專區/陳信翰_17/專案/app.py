"""Steam 單機遊戲遊玩時間 Demo（Streamlit）。執行：streamlit run app.py

三個分頁放在 app_pages/：資料概覽、模型評估、預測。共用邏輯在 demo_core.py。
"""
import streamlit as st

st.set_page_config(page_title="Steam 遊玩時間預測 Demo", page_icon="🎮", layout="wide")

page = st.navigation(
    [
        st.Page("app_pages/overview.py", title="資料概覽", icon=":material/table_chart:",
                help="steam_data_clean3.csv 排除 30 款非遊戲後的筆數、欄位與遊玩時間中位數的基本統計。"),
        st.Page("app_pages/evaluation.py", title="模型評估", icon=":material/analytics:",
                help="A–E 版比較、預測 vs 實際、特徵重要度、換亂數種子重訓，以及上傳新模型替換。"),
        st.Page("app_pages/predict.py", title="預測", icon=":material/sports_esports:",
                help="輸入遊戲規格，用 A 版隨機森林估計遊玩時間中位數。"),
    ],
    position="top",
)
page.run()
