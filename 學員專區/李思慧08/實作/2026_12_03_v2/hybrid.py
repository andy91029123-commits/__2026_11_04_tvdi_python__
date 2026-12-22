"""原工作台與深度學習實驗之間的介面。"""

from time import perf_counter
from datetime import datetime

import json
import pandas as pd
import numpy as np
import engine as en
import ml_pipeline as ml


def make_result(z, name, train, cols, params, run_id, duration, seed):
    b = z["test"]
    p = z["preds"][name]
    m = en.score(b, p)
    base = en.score(b, b.range_ma20)
    daily = en.detail(b, p)
    daily.insert(
        1,
        ml.SPLIT_COL,
        b[ml.SPLIT_COL].to_numpy() if ml.SPLIT_COL in b else ml.TEST_SPLIT_VALUE,
    )
    cv = z["cv"]
    v = cv[cv.模型 == name].drop(columns="模型").rename(columns={"折": "折次"}).copy()
    v["DA (%)"] = 100 * v.pop("DA")
    curves = z["curves"]
    imp = pd.DataFrame(columns=["特徵", "重要性"])
    if name in z["importance"]:
        vals = pd.Series(z["importance"][name]).clip(lower=0)
        if vals.sum() > 0:
            imp = (vals / vals.sum()).rename("重要性").rename_axis("特徵").reset_index()

    def span(d):
        return d.日期.iloc[0] + " ~ " + d.日期.iloc[-1]

    r = ml.TrainingResult(
        run_id=run_id,
        timestamp="PPT" if not run_id else datetime.now().strftime("%H:%M:%S"),
        model_name=name,
        target_col=ml.TARGET_COL_DEFAULT,
        feature_cols=list(cols),
        train_count=len(train),
        test_count=len(b),
        train_label="開發期",
        test_label="測試期",
        cv_folds=len(v) or 5,
        cv_mae_mean=float(v.MAE.mean()),
        cv_rmse_mean=float(v.RMSE.mean()),
        cv_r2_mean=float(v["R²"].mean()),
        cv_fold_metrics=v,
        test_mae=m["MAE"],
        test_rmse=m["RMSE"],
        test_r2=m["R²"],
        baseline_test_mae=base["MAE"],
        baseline_test_rmse=base["RMSE"],
        baseline_test_r2=base["R²"],
        eval_df=daily,
        importance_df=imp,
        duration_sec=duration,
        pipeline=None,
        train_date_range=span(train),
        test_date_range=span(b),
        hyperparams_summary=params,
        random_state=seed,
        curves=curves[curves.模型 == name].copy(),
        baseline_cv_mae=cv[cv.模型 == en.BASE].MAE.mean(),
        baseline_cv_da=100 * cv[cv.模型 == en.BASE].DA.mean(),
    )
    return r


def showcase():
    raw, a, b = en.read()
    z = en.reference(a, b)
    results = {}
    for name in en.MODELS:
        params = (
            "20 日、32 單元、三種子 42 / 7 / 2026 逐日平均"
            if name in en.DL
            else ml.format_model_hyperparams(ml.build_model_config_for_model(name))
        )
        results[name] = make_result(z, name, a, en.FEATURES, params, 0, 0, 42)
    return results


def fit(df, split_cfg, model_cfg, run_id, options, progress):
    if model_cfg.model_name not in en.DL:
        return ml.train_and_evaluate(df, split_cfg, model_cfg, run_id)
    if model_cfg.target_col != ml.TARGET_COL_DEFAULT:
        raise ValueError("GRU 和 LSTM 的目標請選 Y_次日振幅(點)。")
    start = perf_counter()
    raw, _, _ = en.read()
    a, b, *_ = ml.split_train_test(df, split_cfg)
    if split_cfg.mode == "custom_date":
        # 和原管線相同，排除在切分日才取得標籤的訓練列。
        label = pd.to_datetime(df.日期).shift(-1)
        label.loc[df.index[df.資料集 == ml.DEV_SPLIT_VALUE][-1]] = pd.Timestamp(
            ml.LAST_DEV_LABEL_DATE
        )
        a = a[a.日期.isin(df.日期[label < pd.Timestamp(split_cfg.custom_split_date)])]
    if len(a) < max(30, split_cfg.cv_folds * 6) or len(b) < 5:
        raise ValueError("訓練或測試筆數不足，請調整切分日。")
    a, b = [
        g.rename(columns={ml.TARGET_COL_DEFAULT: en.Y}).reset_index(drop=True)
        for g in (a, b)
    ]
    name = model_cfg.model_name
    cols = list(model_cfg.feature_cols)
    z = en.run(raw, a, b, [name], cols, {name: options}, split_cfg.cv_folds, progress)
    return make_result(
        z,
        name,
        a,
        cols,
        json.dumps(options, ensure_ascii=False),
        run_id,
        perf_counter() - start,
        options["seeds"][0],
    )


def bundle(results, summary):
    import io, zipfile

    f = io.BytesIO()
    with zipfile.ZipFile(f, "w", zipfile.ZIP_DEFLATED) as out:

        def put(name, d):
            out.writestr(name + ".csv", d.to_csv(index=False).encode("utf-8-sig"))

        put("模型比較", summary)
        for r in results:
            put(r.model_name, r.eval_df)
            if len(r.cv_fold_metrics):
                put(r.model_name + "_驗證", r.cv_fold_metrics)
            if r.curves is not None and len(r.curves):
                put(r.model_name + "_曲線", r.curves)
    return f.getvalue()

def fit_workbench(df, split_cfg, model_cfg, run_id, options, progress, *,
                  cache, quick=False, reuse=True):
    """Only reuse deterministic Hist results within this Streamlit session."""
    from dataclasses import replace
    from datetime import timezone, timedelta
    from joblib import hash as digest
    from copy import deepcopy
    if model_cfg.model_name != "HistGradientBoosting":
        return fit(df, split_cfg, model_cfg, run_id, options, progress)
    start = perf_counter()
    if quick:
        model_cfg = replace(model_cfg, n_estimators=50)
    key = (ml.BASELINE_VERSION, digest(df), split_cfg, model_cfg)
    if reuse and key in cache:
        r = deepcopy(cache[key])
        r.run_id = run_id
        r.timestamp = datetime.now(timezone(timedelta(hours=8))).strftime("%H:%M:%S")
        r.duration_sec = perf_counter() - start
        r.hyperparams_summary += "（沿用相同設定的結果）"
        progress("HistGradientBoosting 已沿用相同設定的結果")
        return r
    progress(f"HistGradientBoosting 訓練中，max_iter={model_cfg.n_estimators}")
    # Shared cloud CPUs can stall when OpenMP workers outnumber the CPU quota.
    from threadpoolctl import threadpool_limits
    with threadpool_limits(limits=1, user_api="openmp"):
        r = fit(df, split_cfg, model_cfg, run_id, options, progress)
    if len(cache) >= 3 and key not in cache:
        cache.pop(next(iter(cache)))
    cache[key] = deepcopy(r)
    return r
