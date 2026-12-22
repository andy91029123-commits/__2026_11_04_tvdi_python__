"""共用評分及時間序列實驗。所有預測以發出日對齊。"""

from pathlib import Path
import os

os.environ.setdefault("OMP_NUM_THREADS", "1")
import numpy as np
import pandas as pd
from sklearn.metrics import r2_score
from sklearn.model_selection import TimeSeriesSplit
from sklearn.inspection import permutation_importance
from ml_pipeline import (
    ModelConfig,
    build_pipeline,
    FEATURE_CANDIDATES,
    TARGET_COL_DEFAULT,
)

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
FEATURES = list(FEATURE_CANDIDATES)
Y = "y_next_range"
BASE = "MA20"
ML = [
    "Linear Regression",
    "Ridge",
    "Random Forest",
    "Gradient Boosting",
    "HistGradientBoosting",
]
DL = ["LSTM", "GRU"]
MODELS = ML + DL
NAMES = dict(
    zip(
        [BASE] + MODELS,
        [
            "MA20 基準",
            "線性迴歸",
            "嶺迴歸（Ridge）",
            "隨機森林",
            "梯度提升樹",
            "直方圖梯度提升樹",
            "LSTM",
            "GRU",
        ],
    )
)


def read():
    a, b = [
        pd.read_csv(ROOT / f"英鎊期貨_{i}集.csv").drop(
            columns="驗證折", errors="ignore"
        )
        for i in ("訓練", "測試")
    ]
    raw = pd.read_csv(ROOT / "特徵工程X3_建模資料.csv")
    if not raw.日期.is_unique or not raw.日期.is_monotonic_increasing:
        raise ValueError("原始日期順序異常")
    frame = pd.concat([a, b], ignore_index=True)
    idx = pd.Index(raw.日期).get_indexer(frame.日期)
    if idx.min() < 0 or not np.all(np.diff(idx) > 0):
        raise ValueError("日期無法對齊")
    np.testing.assert_allclose(
        raw.iloc[idx][FEATURES + [TARGET_COL_DEFAULT]], frame[FEATURES + [Y]]
    )
    np.testing.assert_allclose(raw[TARGET_COL_DEFAULT][:-1], raw.range_pts[1:])
    if idx[len(a)] - idx[len(a) - 1] < 2:
        raise ValueError("缺少跨期隔離")
    return raw, a, b


def detail(df, p):
    p = np.asarray(p, dtype=float)
    t = df.range_pts.to_numpy()
    y = df[Y].to_numpy()
    if p.shape != t.shape or not np.isfinite(p).all():
        raise ValueError("預測資料不完整")
    real = np.sign(y - t)
    guess = np.sign(p - t)
    lab = lambda x: np.select([x > 0, x < 0], ["擴大", "縮小"], default="持平")
    return pd.DataFrame(
        {
            "日期": df.日期.to_numpy(),
            **{k: df[k].to_numpy() for k in FEATURES},
            "實際振幅": y,
            "模型預測振幅": p,
            "模型殘差": y - p,
            "MA20 基準預測振幅": df.range_ma20.to_numpy(),
            "MA20 基準殘差": (df[Y] - df.range_ma20).to_numpy(),
            "實際方向": lab(real),
            "預測方向": lab(guess),
            "判斷": np.where(
                real == 0, "持平排除", np.where(real == guess, "正確", "錯誤")
            ),
        }
    )


def score(df, p):
    d = detail(df, p)
    e = d.模型殘差.to_numpy()
    n = int((d.判斷 != "持平排除").sum())
    hit = int((d.判斷 == "正確").sum())
    return dict(
        MAE=abs(e).mean(),
        RMSE=np.sqrt((e**2).mean()),
        **{"R²": r2_score(d.實際振幅, p) if len(e) > 1 else np.nan},
        DA=hit / n if n else np.nan,
        正確=hit,
        有效=n,
        持平=len(df) - n,
    )


def split(raw, a, b, cut=None, quality=None):
    if not cut and not quality:
        return a, b
    if quality:
        pool = raw.loc[
            raw.建議建模.eq(1) if quality["recommended"] else np.ones(len(raw), bool)
        ]
        for code in quality["skip"]:
            pool = pool[~pool.資料品質等級.str.startswith(code)]
        pool = pool.rename(columns={TARGET_COL_DEFAULT: Y})[["日期", *FEATURES, Y]]
    else:
        pool = pd.concat([a, b], ignore_index=True)
    cut = cut or b.日期.iloc[0]
    test = pool[pool.日期 >= cut]
    if len(test) < 2:
        raise ValueError("測試期至少要有兩筆。")
    pos = raw.index[raw.日期.eq(test.日期.iloc[0])][0]
    train = pool[pool.日期 < raw.日期.iloc[max(0, pos - 1)]]
    if len(train) < 100:
        raise ValueError("訓練資料不足 100 筆，請把切分日往後移。")
    return train.reset_index(drop=True), test.reset_index(drop=True)


def windows(raw, df, cols, width):
    ids = pd.Index(raw.日期).get_indexer(df.日期)
    if ids.min() < width - 1:
        raise ValueError("前段歷史不足，請縮短回看期或使用預設建模樣本。")
    x = raw[cols].to_numpy(float)[ids[:, None] + np.arange(1 - width, 1)]
    if not np.isfinite(x).all():
        raise ValueError("序列含缺失值。")
    return x


def net(kind, m, h, drop):
    from torch import nn

    return nn.ModuleList(
        [
            getattr(nn, kind)(m, h, batch_first=True),
            nn.Sequential(nn.Dropout(drop), nn.Linear(h, 1)),
        ]
    )


def neural(kind, x, y, q, cfg, seed, progress):
    import torch

    torch.set_num_threads(1)
    # 內層選輪只用外層訓練區段，預留一列隔離。
    k = int(0.85 * len(y))
    history = []

    def fit(n, valid, epochs):
        torch.manual_seed(seed)
        mu = x[:n].mean((0, 1))
        sd = x[:n].std((0, 1))
        sd[sd == 0] = 1
        avg = y[:n].mean()
        scale = y[:n].std() or 1.0
        tensor = lambda z: torch.tensor((z - mu) / sd, dtype=torch.float32)
        X = tensor(x)
        t = torch.tensor((y - avg) / scale, dtype=torch.float32)
        model = net(kind, x.shape[2], cfg["hidden"], cfg["dropout"])
        opt = torch.optim.Adam(model.parameters(), lr=cfg["lr"])

        def pred(v):
            return model[1](model[0](v)[0][:, -1]).flatten()

        best = np.inf
        stop = 1
        for epoch in range(1, epochs + 1):
            model.train()
            total = 0
            for j in torch.randperm(n).split(cfg["batch"]):
                opt.zero_grad()
                loss = (pred(X[j]) - t[j]).abs().mean()
                loss.backward()
                opt.step()
                total += loss.item() * len(j)
            model.eval()
            progress(
                f"{kind} · 種子 {seed} · {'選輪' if valid else '重訓'} {epoch}/{epochs}"
            )
            if valid:
                with torch.no_grad():
                    v = (pred(X[k:]) - t[k:]).abs().mean().item() * scale
                history.append(
                    dict(種子=seed, 輪次=epoch, 訓練MAE=total * scale / n, 驗證MAE=v)
                )
                if v < best:
                    best = v
                    stop = epoch
                if epoch - stop >= cfg["patience"]:
                    break
        if valid:
            return stop
        with torch.no_grad():
            return pred(tensor(q)).numpy().astype(float) * scale + avg

    epochs = fit(k - 1, True, cfg["epochs"])
    result = fit(len(y), False, epochs)
    for row in history:
        row["採用輪次"] = epochs
    return result, history


def defaults():
    return {
        k: dict(
            n_estimators=300 if k == "Random Forest" else 200,
            max_depth=8 if k == "Random Forest" else 4,
            learning_rate=0.05,
            min_samples_leaf=5,
            alpha=1.0,
            random_state=42,
        )
        for k in ML
    } | {
        k: dict(
            width=20,
            hidden=32,
            dropout=0.2,
            batch=32,
            epochs=10,
            patience=3,
            lr=0.001,
            seeds=[42],
        )
        for k in DL
    }


def classic(name, cfg):
    model = build_pipeline(ModelConfig(model_name=name, **cfg))
    if name == "Random Forest":
        model[-1].n_jobs = 2
    return model


def run(raw, a, b, names, cols, configs, folds=5, progress=lambda s: None):
    if not cols:
        raise ValueError("至少選一項特徵。")
    result = {BASE: b.range_ma20.to_numpy()}
    cv = []
    curves = []
    importance = {}
    sets = list(TimeSeriesSplit(n_splits=folds, gap=1).split(a)) if folds else []
    for i, (_, v) in enumerate(sets, 1):
        z = a.iloc[v]
        cv.append(
            dict(
                模型=BASE,
                折=i,
                起=z.日期.iloc[0],
                迄=z.日期.iloc[-1],
                **score(z, z.range_ma20),
            )
        )
    for name in names:
        cfg = configs[name]
        if name in DL:
            X = windows(raw, a, cols, cfg["width"])
            Q = windows(raw, b, cols, cfg["width"])
        for i, (t, v) in enumerate(sets + [(np.arange(len(a)), None)], 1):
            final = v is None
            tr = a.iloc[t]
            te = b if final else a.iloc[v]
            stage = "保留測試" if final else f"驗證 {i}/{folds}"
            progress(f"{NAMES[name]} · {stage}")
            if name in ML:
                model = classic(name, cfg).fit(tr[cols], tr[Y])
                p = model.predict(te[cols])
                if final:
                    imp = permutation_importance(
                        model,
                        te[cols],
                        te[Y],
                        scoring="neg_mean_absolute_error",
                        n_repeats=3,
                        random_state=42,
                    )
                    importance[name] = dict(zip(cols, imp.importances_mean))
            else:
                pp = []
                for seed in cfg["seeds"]:
                    pred, hist = neural(
                        name,
                        X[t],
                        tr[Y].to_numpy(float),
                        Q if final else X[v],
                        cfg,
                        seed,
                        lambda s: progress(stage + " · " + s),
                    )
                    pp.append(pred)
                    if final:
                        curves.extend(dict(模型=name, **r) for r in hist)
                p = np.mean(pp, axis=0)
            if final:
                result[name] = p
            else:
                cv.append(
                    dict(
                        模型=name,
                        折=i,
                        起=te.日期.iloc[0],
                        迄=te.日期.iloc[-1],
                        **score(te, p),
                    )
                )
    return dict(
        test=b,
        preds=result,
        cv=pd.DataFrame(cv),
        curves=pd.DataFrame(curves),
        importance=importance,
    )


def reference(a, b):
    preds = pd.read_csv(DATA / "test_predictions.csv")
    if not preds.日期.equals(b.日期):
        raise ValueError("展示預測與測試日期不符")
    cv = pd.read_csv(DATA / "folds.csv")
    curves = []
    for kind in DL:
        for seed in (42, 7, 2026):
            h = pd.read_csv(ROOT / "weights" / f"{kind}_學習曲線_{seed}.csv")
            curves.append(
                h.assign(模型=kind, 種子=seed, 採用輪次=int(h.驗證MAE.idxmin() + 1))
            )
    return dict(
        test=b,
        preds={k: preds[k].to_numpy() for k in [BASE] + MODELS},
        cv=cv,
        curves=pd.concat(curves),
        importance=pd.read_csv(DATA / "importance.csv", index_col=0).to_dict(),
        reference=True,
    )


def summary(r):
    rows = []
    cv = r["cv"]
    b = r["test"]
    base = score(b, b.range_ma20)["MAE"]
    for k, p in r["preds"].items():
        m = score(b, p)
        row = {
            "模型": NAMES[k],
            **m,
            "MAE 降幅": 1 - m["MAE"] / base if base else np.nan,
        }
        if len(cv):
            sub = cv[cv.模型 == k]
            row["驗證 MAE"] = sub.MAE.mean()
            row["驗證 DA"] = sub.DA.mean()
        rows.append(row)
    return pd.DataFrame(rows)
