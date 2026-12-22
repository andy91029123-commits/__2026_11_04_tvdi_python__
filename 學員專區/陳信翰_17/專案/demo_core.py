"""Demo 共用的資料與模型邏輯：讀 clean3、排除非遊戲、組特徵、評估、重訓、檢查上傳模型。

特徵的做法與 feature_model.py 相同（v3：原價、DLC數、成就數取 log1p），
只是改成「依欄位名稱逐欄組出」，這樣任何欄位組合的模型都能評估。
"""
from __future__ import annotations

import io
import time
from collections import Counter
from pathlib import Path

import joblib
from joblib import parallel_config
import numpy as np
import pandas as pd
import streamlit as st
from sklearn.ensemble import RandomForestRegressor
from sklearn.inspection import permutation_importance
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import train_test_split

BASE = Path(__file__).resolve().parent
DATA_PATH = BASE / "steam_data_clean3.csv"
NON_GAME_PATH = BASE / "non_game_list.csv"
MODEL_DIR = BASE / "model_output_v3"
MODEL_PATH = MODEL_DIR / "model_A.joblib"
RESULTS_PATH = MODEL_DIR / "results.csv"

# 與 feature_model.py 相同的設定
MANUAL_NON_GAMES = [1812620, 798810, 388080, 954280, 235900, 779960, 877850, 652150]
REF_DATE = pd.Timestamp("2026-12-14")
TARGET = "Median playtime forever"
ORIGINAL_SEED = 42
TEST_SIZE = 0.2
RF_PARAMS = dict(n_estimators=300, min_samples_leaf=5)   # random_state 由種子決定（原本是 42）
NUM_COLS = ["原價", "是否免費", "上架天數", "DLC數", "成就數",
            "語言數", "語言數異常", "支援中文", "完整配音"]
LOG_COLS = ["原價", "DLC數", "成就數"]
PREFIX_SOURCE = {"類型": "genres", "標籤": "tags", "功能": "cats"}
REQUIRED_KEYS = ("model", "columns", "fill")
CARD_ITEM = "Steam Trading Cards"
CARD_LABEL = "交換卡牌"


# ---------- 顯示用名稱（統一「交換卡牌」用詞，不改原始檔） ----------
def pretty_feature(col: str) -> str:
    return col.replace(CARD_ITEM, f"{CARD_ITEM}（{CARD_LABEL}）")


def pretty_version(name: str) -> str:
    return name.replace("無卡牌", f"無{CARD_LABEL}")


# ---------- 資料 ----------
def _to_list(x) -> list[str]:
    """與 feature_model.py 的 to_list 相同（不用 literal_eval，避免撇號出錯）"""
    if pd.isna(x):
        return []
    s = str(x).strip()
    is_dict = s.startswith("{")
    if s.startswith(("[", "{")):
        s = s[1:-1]
    items = s.split(",")
    if is_dict:
        items = [i.rsplit(":", 1)[0] for i in items]
    items = [i.strip().strip("'\"").strip() for i in items]
    return [i for i in items if i]


@st.cache_resource(show_spinner="讀取 steam_data_clean3.csv …")
def load_games() -> dict:
    """回傳排除 30 款非遊戲後的資料與解析好的清單欄位。內容唯讀，請勿修改。"""
    raw = pd.read_csv(DATA_PATH, encoding="utf-8-sig")
    flag = pd.read_csv(NON_GAME_PATH, encoding="utf-8-sig")
    drop_ids = set(flag.loc[flag["分組"].str.startswith("1_"), "AppID"]) | set(MANUAL_NON_GAMES)
    excluded = raw[raw["AppID"].isin(drop_ids)][["AppID", "Name", "Genres", TARGET]]
    df = raw[~raw["AppID"].isin(drop_ids)].reset_index(drop=True)

    langs = df["Supported languages"].apply(_to_list).apply(set)
    n_lang = langs.apply(len)
    abnormal = (n_lang >= 100) | (n_lang == 0)
    price = df["Initial price"]
    release = pd.to_datetime(df["Release date"], errors="coerce", format="mixed")
    num = pd.DataFrame({
        "原價": np.log1p(price),
        "是否免費": (price == 0).astype(int),
        "上架天數": (REF_DATE - release).dt.days,
        "DLC數": np.log1p(df["DLC count"]),
        "成就數": np.log1p(df["Achievements"]),
        "語言數": n_lang.where(~abnormal),
        "語言數異常": abnormal.astype(int),
        "支援中文": langs.apply(lambda s: int(any("Chinese" in v for v in s))),
        "完整配音": df["Full audio languages"].apply(_to_list).apply(lambda v: int(len(v) > 0)),
    })
    return {
        "df": df,
        "raw_rows": len(raw),
        "excluded": excluded.reset_index(drop=True),
        "num": num,
        "genres": df["Genres"].apply(_to_list).apply(set),
        "cats": df["Categories"].apply(_to_list).apply(set),
        "tags": df["Tags"].apply(_to_list).apply(set),
        "y_raw": df[TARGET],
        "y": np.log1p(df[TARGET]),
    }


def split(seed: int) -> tuple[pd.Index, pd.Index]:
    g = load_games()
    tr, te = train_test_split(g["df"].index, test_size=TEST_SIZE, random_state=seed)
    return pd.Index(tr), pd.Index(te)


def build_features(columns: list[str]) -> pd.DataFrame:
    """依欄位名稱組出特徵（全部 23,605 列，未補缺值）。"""
    g = load_games()
    out = {}
    for c in columns:
        if c in NUM_COLS:
            out[c] = g["num"][c]
        else:
            prefix, item = c.split("_", 1)
            out[c] = g[PREFIX_SOURCE[prefix]].apply(lambda s, i=item: int(i in s))
    return pd.DataFrame(out, index=g["df"].index)[columns]


def pipeline_columns(train_idx: pd.Index) -> list[str]:
    """照 feature_model.py 的規則決定欄位：全部類型、前 30 標籤（只看訓練集）、全部功能。"""
    g = load_games()
    genre_names = sorted(set().union(*g["genres"]))
    cat_names = sorted(c for c in set().union(*g["cats"]) if c.lower() != "single-player")
    skip = {x.lower() for x in genre_names} | {"singleplayer"}
    tag_count = Counter(t for s in g["tags"].loc[train_idx] for t in s if t.lower() not in skip)
    tag_names = [t for t, _ in tag_count.most_common(30)]
    return (NUM_COLS + [f"類型_{x}" for x in genre_names] + [f"標籤_{x}" for x in tag_names]
            + [f"功能_{x}" for x in cat_names])


# ---------- 模型 ----------
@st.cache_resource(show_spinner="載入 A 版模型 …")
def load_default_artifact() -> dict:
    art = joblib.load(MODEL_PATH)
    art["model"].n_jobs = 1   # 預測頁一次只算一筆，不需要平行
    return art


def load_results() -> pd.DataFrame:
    res = pd.read_csv(RESULTS_PATH, encoding="utf-8-sig")
    res["版本"] = res["版本"].map(pretty_version)
    return res


class ModelFormatError(ValueError):
    """上傳的模型檔不符合 v3 格式。"""


def check_artifact(file_bytes: bytes) -> dict:
    """讀入並檢查上傳的 joblib；不符合 v3 格式就丟出 ModelFormatError（訊息給使用者看）。"""
    try:
        art = joblib.load(io.BytesIO(file_bytes))
    except Exception as e:  # noqa: BLE001 - 任何讀取失敗都要轉成使用者看得懂的訊息
        raise ModelFormatError(f"無法用 joblib 讀取這個檔案（{type(e).__name__}: {e}）。"
                               "請確認是 joblib.dump 存出的檔案，且 scikit-learn 版本相容。") from e

    if not isinstance(art, dict):
        raise ModelFormatError(f"檔案內容是 {type(art).__name__}，但必須是 dict，"
                               "且包含 model、columns、fill 三個鍵。")
    missing = [k for k in REQUIRED_KEYS if k not in art]
    if missing:
        raise ModelFormatError(f"dict 缺少鍵：{'、'.join(missing)}（需要 model、columns、fill）。")

    model, fill = art["model"], art["fill"]
    if not callable(getattr(model, "predict", None)):
        raise ModelFormatError(f"model 是 {type(model).__name__}，沒有 predict 方法。")
    try:
        cols = list(art["columns"])
    except TypeError as e:
        raise ModelFormatError("columns 必須是欄位名稱的清單。") from e
    if not cols or not all(isinstance(c, str) for c in cols):
        raise ModelFormatError("columns 必須是非空的文字清單。")
    dup = sorted({c for c in cols if cols.count(c) > 1})
    if dup:
        raise ModelFormatError(f"columns 有重複欄位：{'、'.join(dup[:5])}")

    g = load_games()
    bad = []
    for c in cols:
        if c in NUM_COLS:
            continue
        prefix, _, item = c.partition("_")
        if prefix not in PREFIX_SOURCE or not item:
            bad.append(c)
        elif not g[PREFIX_SOURCE[prefix]].apply(lambda s, i=item: i in s).any():
            bad.append(c)
    if bad:
        raise ModelFormatError(
            f"有 {len(bad)} 個欄位無法從 clean3 組出（例如：{'、'.join(bad[:5])}）。"
            "欄位必須是 9 個數值欄或「類型_／標籤_／功能_」加上資料中存在的名稱。")

    n_in = getattr(model, "n_features_in_", None)
    if n_in is not None and n_in != len(cols):
        raise ModelFormatError(f"model 需要 {n_in} 個特徵，但 columns 有 {len(cols)} 個。")
    names_in = getattr(model, "feature_names_in_", None)
    if names_in is not None and list(names_in) != cols:
        raise ModelFormatError("model 訓練時的欄位名稱或順序與 columns 不一致。")

    if not isinstance(fill, pd.Series):
        raise ModelFormatError(f"fill 是 {type(fill).__name__}，必須是 pandas Series（訓練集中位數）。")
    if set(fill.index) != set(cols):
        raise ModelFormatError("fill 的索引必須和 columns 完全相同。")
    if not pd.api.types.is_numeric_dtype(fill) or fill.isna().any():
        raise ModelFormatError("fill 必須全是數字且不能有缺值。")

    # v3 的原價、成就數有取 log1p；舊版 v1/v2 存的是原始值，欄位一樣但數字會整個算錯
    for c in ("原價", "成就數"):
        if c in cols:
            med_log = float(np.nanmedian(g["num"][c]))
            med_raw = float(np.expm1(med_log))
            if abs(fill[c] - med_raw) < abs(fill[c] - med_log):
                raise ModelFormatError(
                    f"fill 的「{c}」是 {fill[c]:.2f}，接近原始值的中位數（{med_raw:.2f}），"
                    f"而不是 log1p 後的中位數（{med_log:.2f}）。這看起來是 v1/v2 舊版模型，"
                    "前處理和 v3 不同，不能換上。")

    try:
        sample = build_features(cols).head(5).fillna(fill[cols])
        pred = np.asarray(model.predict(sample), dtype=float)
    except Exception as e:  # noqa: BLE001
        raise ModelFormatError(f"試算 5 筆資料時失敗（{type(e).__name__}: {e}）。") from e
    if pred.shape != (5,) or not np.isfinite(pred).all():
        raise ModelFormatError("試算結果不是 5 個有效數字，模型輸出格式不對。")

    return {"model": model, "columns": cols, "fill": fill[cols]}


# ---------- 評估（以原始切分的測試集） ----------
@st.cache_data(show_spinner=False, max_entries=8)
def evaluate(_art: dict, key: str) -> dict:
    """在原始切分（random_state=42）的測試集上算預測、R²、MAE。key 用來區分模型。"""
    g = load_games()
    tr, te = split(ORIGINAL_SEED)
    cols, fill = _art["columns"], _art["fill"]
    X_te = build_features(cols).loc[te].fillna(fill)
    t0 = time.perf_counter()
    pred_log = np.asarray(_art["model"].predict(X_te), dtype=float)
    y_te, y_raw_te = g["y"].loc[te], g["y_raw"].loc[te]
    pred = pd.DataFrame({
        "遊戲": g["df"].loc[te, "Name"].to_numpy(),
        "實際小時": y_raw_te.to_numpy() / 60,
        "預測小時": np.expm1(pred_log) / 60,
    })
    return {
        "pred": pred,
        "r2": r2_score(y_te, pred_log),
        "mae_log": mean_absolute_error(y_te, pred_log),
        "mae_min": mean_absolute_error(y_raw_te, np.expm1(pred_log)),
        "n_test": len(te),
        "seconds": time.perf_counter() - t0,
    }


@st.cache_data(show_spinner=False, max_entries=8)
def importance(_art: dict, key: str) -> dict:
    """排列重要度：打亂一個特徵後，測試集 R² 下降多少（與 feature_model.py 相同：重複 5 次）。"""
    g = load_games()
    _, te = split(ORIGINAL_SEED)
    cols, fill = _art["columns"], _art["fill"]
    X_te = build_features(cols).loc[te].fillna(fill)
    t0 = time.perf_counter()
    # 用執行緒平行：森林預測會釋放 GIL，比複製模型到多個行程快（實測約 90 秒 vs 130 秒）
    with parallel_config(backend="threading"):
        perm = permutation_importance(_art["model"], X_te, g["y"].loc[te], n_repeats=5,
                                      random_state=42, scoring="r2", n_jobs=-1)
    imp = pd.DataFrame({
        "特徵": [pretty_feature(c) for c in cols],
        "R²下降量": perm.importances_mean,
        "標準差": perm.importances_std,
    }).sort_values("R²下降量", ascending=False, ignore_index=True)
    return {"table": imp, "seconds": time.perf_counter() - t0}


# ---------- 重新切分並重訓 A 版 ----------
@st.cache_data(show_spinner=False, max_entries=32)
def retrain(seed: int) -> dict:
    """用同一個亂數種子決定 80/20 切分和隨機森林的 random_state，照 A 版流程重訓（種子 42＝原本的 A 版）。"""
    g = load_games()
    tr, te = split(seed)
    cols = pipeline_columns(tr)
    X = build_features(cols)
    fill = X.loc[tr].median()
    X_tr, X_te = X.loc[tr].fillna(fill), X.loc[te].fillna(fill)
    t0 = time.perf_counter()
    rf = RandomForestRegressor(**RF_PARAMS, random_state=seed, n_jobs=-1).fit(X_tr, g["y"].loc[tr])
    fit_s = time.perf_counter() - t0
    pred_te = rf.predict(X_te)
    return {
        "種子": seed,
        "訓練筆數": len(tr),
        "測試筆數": len(te),
        "R2_訓練": r2_score(g["y"].loc[tr], rf.predict(X_tr)),
        "R2_測試": r2_score(g["y"].loc[te], pred_te),
        "MAE_log": mean_absolute_error(g["y"].loc[te], pred_te),
        "MAE_分鐘": mean_absolute_error(g["y_raw"].loc[te], np.expm1(pred_te)),
        "秒數": time.perf_counter() - t0,
        "訓練秒數": fit_s,
    }
