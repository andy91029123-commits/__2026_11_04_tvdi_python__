"""執行 python verify.py --train 可實際訓練七模型並完成五折。"""

import sys
from engine import *

raw, a, b = read()
assert (len(a), len(b)) == (3893, 952)
r = reference(a, b)
s = summary(r)
for k, vals in {
    "MAE": [36.489, 35.248, 35.247, 35.588, 35.037, 35.227, 34.369, 34.031],
    "RMSE": [55.19, 52.58, 52.57, 53.27, 51.62, 52.13, 53.35, 52.94],
    "R²": [0.1813, 0.2570, 0.2571, 0.2372, 0.2839, 0.2697, 0.2348, 0.2468],
    "驗證 MAE": [41.024, 40.688, 40.690, 44.652, 45.200, 45.483, 41.571, 41.870],
    "正確": [673, 678, 678, 680, 679, 673, 684, 684],
}.items():
    places = {"正確": 0, "R²": 4, "RMSE": 2}.get(k, 3)
    assert s[k].round(places).tolist() == vals, k
assert (s.有效 == 944).all() and (s.持平 == 8).all()
assert (s.DA * 100).round(2).tolist() == [
    71.29,
    71.82,
    71.82,
    72.03,
    71.93,
    71.29,
    72.46,
    72.46,
]
a2, b2 = split(raw, a, b, "2018-01-01")
assert (
    raw.日期.tolist().index(b2.日期.iloc[0]) - raw.日期.tolist().index(a2.日期.iloc[-1])
    >= 2
)
print("PASS: PPT, DA, dates")
if "--train" in sys.argv:
    import torch

    torch.set_num_threads(1)
    X = windows(raw, b, FEATURES, 20)
    for kind in DL:
        pp = []
        for seed in [42, 7, 2026]:
            ck = torch.load(
                ROOT / "weights" / f"{kind}_模型_{seed}.pt",
                map_location="cpu",
                weights_only=True,
            )
            model = net(kind, 3, 32, 0.2)
            model.load_state_dict(ck["weights"])
            model.eval()
            with torch.no_grad():
                u = torch.tensor((X - ck["mu"]) / ck["sd"], dtype=torch.float32)
                pp.append(
                    model[1](model[0](u)[0][:, -1]).flatten().numpy() * ck["scale"]
                    + ck["avg"]
                )
        np.testing.assert_allclose(np.mean(pp, axis=0), r["preds"][kind], atol=0.001)
    print("PASS: six saved networks")
    cfg = defaults()
    for name in DL:
        cfg[name].update(hidden=8, epochs=2, batch=128, width=10, seeds=[7])
    z = run(raw, a, b, MODELS, FEATURES, cfg, 5)
    assert len(z["cv"]) == 40 and len(z["curves"]) == 4 and len(z["preds"]) == 8
    assert np.isfinite(summary(z).DA).all()
    print(summary(z).to_string(index=False))
    print("PASS: seven model training, 5 folds, curves")
