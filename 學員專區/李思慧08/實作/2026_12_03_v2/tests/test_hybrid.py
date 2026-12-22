from pathlib import Path
import unittest, sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import ml_pipeline as ml
import hybrid
import pandas as pd
from streamlit.testing.v1 import AppTest


class HybridTests(unittest.TestCase):
    def test_directions(self):
        d = ml.directions([3, 1, 2, 3], [3, 1, 4, 2], [2] * 4)
        self.assertAlmostEqual(ml.accuracy(d), 200 / 3)
        self.assertIsNone(ml.accuracy(ml.directions([1], [1], [1])))

    def test_reference(self):
        r = hybrid.showcase()
        self.assertEqual(len(r), 7)
        self.assertEqual(
            [round(v.da, 2) for v in r.values()],
            [71.82, 71.82, 72.03, 71.93, 71.29, 72.46, 72.46],
        )
        for v in r.values():
            self.assertEqual(len(v.cv_fold_metrics), 5)
            self.assertEqual((v.eval_df.判斷 == "持平排除").sum(), 8)
        h = ml.train_and_evaluate(
            ml.load_modeling_data(),
            ml.SplitConfig(),
            ml.build_model_config_for_model("HistGradientBoosting"),
        )
        self.assertTrue(
            (
                h.eval_df.模型預測振幅
                == pd.read_csv(ROOT / "data/Hist_online.csv").模型預測振幅
            ).all()
        )

    def test_seven(self):
        at = AppTest.from_file(
            str(ROOT / "streamlit_app.py"), default_timeout=200
        ).run()
        at.switch_page("app_pages/model_config.py").run()
        at.selectbox(key="model_name").select("GRU").run()
        for k, n in [("epochs", 1), ("width", 10), ("hidden", 8), ("batch", 128)]:
            at.number_input(key="net_" + k).set_value(n).run()
        at.button(key="train_btn").click().run()
        self.assertFalse(at.exception)
        self.assertEqual(at.session_state["latest_result"].model_name, "GRU")
        at.button(key="compare_seven").click().run()
        self.assertFalse(at.exception)
        self.assertEqual(at.session_state["comparison_errors"], {})
        results = at.session_state["comparison_results"]
        self.assertEqual(len(results), 7)
        for r in results.values():
            self.assertEqual(r.test_count, 952)
            self.assertEqual(len(r.cv_fold_metrics), 5)
            self.assertIsNotNone(r.cv_da)
        at.switch_page("app_pages/evaluation_results.py").run()
        self.assertFalse(at.exception)
        self.assertEqual(at.radio(key="display_mode").value, "自訂實驗")
        best = ml.rank_comparison_results(list(results.values()))[0]
        card = next(m for m in at.metric if m.label == "振幅方向準確率 DA")
        self.assertEqual(card.value, f"{best.da:.2f}%")
        self.assertEqual(card.delta, f"CV DA {best.cv_da:.2f}%")
        at.selectbox(key="single_eval_source").select("批次比較 #1：LSTM").run()
        self.assertFalse(at.exception)
        self.assertEqual(at.metric[4].value, f"{results['LSTM'].da:.2f}%")
        at.radio(key="display_mode").set_value("七模型展示結果").run()
        self.assertFalse(at.exception)
        self.assertEqual(at.metric[4].value, "72.46%")
        self.assertEqual([(m.value, m.delta) for m in at.metric[-4:]], [
            ("GRU", "7 種模型比較"), ("34.03 點", "MA20 基準 36.49 點"),
            ("72.46%", "CV DA 73.53%"), ("6.74%", "改善 2.46 點"),
        ])
