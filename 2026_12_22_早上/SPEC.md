# 集成學習（Ensemble Learning）教學教材與互動實作規格（SPEC）

## 目標

為機器學習初學者建立容易理解的「集成學習（Ensemble Learning）」繁體中文教材，包含詳細教學 Markdown 文件、可完整執行的 Jupyter Notebook 範例筆記本，以及使用 scikit-learn 經典範例資料集的 Streamlit 互動教學應用程式。

## 範圍

- **包含（In Scope）**：
  - 教學指南 `ensemble_learning_guide.md`（繁體中文、含 Mermaid 流程圖、比較表與自我測驗）。
  - 教學筆記本 `ensemble_learning_tutorial.ipynb`（nbformat v4、Step 1–Step 7 可執行範例與視覺化）。
  - 核心模組 `ensemble_models.py`、單元測試 `test_ensemble_models.py` 與互動網頁 `app.py`（Streamlit）。
  - 經典離線資料集（scikit-learn 內建：Iris、Wine、Breast Cancer）。
- **不包含（Out of Scope）**：
  - 外部資料庫連線或需要連網下載的資料集。
  - 修改專案其他日期目錄或根目錄既有內容。

## 交付項目與子任務規格

- [集成學習教學文件與範例筆記本](specs/集成學習教學文件與範例筆記本_spec.md)：
  - `ensemble_learning_guide.md`
  - `ensemble_learning_tutorial.ipynb`
- [集成學習 Streamlit 互動實作](specs/集成學習Streamlit互動實作_spec.md)：
  - `ensemble_models.py`
  - `test_ensemble_models.py`
  - `app.py`

## 驗收標準

1. `ensemble_learning_guide.md` 結構完整、繁體中文清晰易懂，包含核心概念、Bias-Variance Tradeoff、三大策略 Mermaid 流程圖、方法比較表、三個經典資料集介紹、4 題自我測驗含解析與實作使用指南。
2. `ensemble_learning_tutorial.ipynb` 可透過 `uv run jupyter nbconvert --to notebook --execute --inplace 2026_12_22_早上/ensemble_learning_tutorial.ipynb` 零錯誤執行，且所有程式碼 Cell 皆保留輸出。
3. `uv run python -m unittest discover -s 2026_12_22_早上 -p "test_*.py" -v` 全部測試通過。
4. `app.py` 遵守 Streamlit 1.67.0 規範（無 `use_container_width`、無 `<style>` 注入、使用 `@st.cache_data`、`st.segmented_control` 與 `alt=`），且 4 個教學頁面皆可正常載入與互動、零錯誤。
5. 所有教材、程式碼、測試與規格文件皆集中存放於 `2026_12_22_早上/` 工作目錄內。
