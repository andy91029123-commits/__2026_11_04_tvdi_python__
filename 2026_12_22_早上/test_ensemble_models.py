"""集成學習核心模組的單元測試。

執行方式：
    uv run python -m unittest discover -s 2026_12_22_早上 -p "test_*.py" -v
"""

from __future__ import annotations

import unittest

import numpy as np
import pandas as pd

from ensemble_models import (
    DATASET_KEYS,
    MODEL_NAMES,
    crowd_wisdom_accuracy,
    crowd_wisdom_curve,
    compute_pca_2d_decision_boundary,
    evaluate_all_models,
    load_dataset,
    train_and_predict_single_sample,
)


class TestDatasetLoading(unittest.TestCase):
    """三個經典資料集皆可正確載入。"""

    def test_all_datasets_load(self) -> None:
        self.assertEqual(DATASET_KEYS, ["iris", "wine", "breast_cancer"])
        expected_shapes = {"iris": (150, 4), "wine": (178, 13), "breast_cancer": (569, 30)}
        for key, shape in expected_shapes.items():
            with self.subTest(dataset=key):
                bundle = load_dataset(key)
                self.assertEqual(bundle.name, key)
                self.assertTrue(bundle.display_name)
                self.assertTrue(bundle.description)
                self.assertIsInstance(bundle.features, pd.DataFrame)
                self.assertEqual(bundle.features.shape, shape)
                self.assertEqual(bundle.feature_names, list(bundle.features.columns))
                self.assertEqual(len(bundle.target), shape[0])
                self.assertEqual(len(bundle.target_names), bundle.n_classes)
                self.assertGreaterEqual(bundle.n_classes, 2)
                self.assertEqual(bundle.class_names, [str(v) for v in bundle.target_names])
                self.assertEqual(len(bundle.feature_descriptions), shape[1])

    def test_iris_class_names(self) -> None:
        self.assertEqual(load_dataset("iris").class_names, ["setosa", "versicolor", "virginica"])

    def test_unknown_dataset_raises(self) -> None:
        with self.assertRaises(ValueError):
            load_dataset("unknown_dataset")


class TestModelEvaluation(unittest.TestCase):
    """全部 7 個模型可訓練評估且 Test Accuracy > 0.75。"""

    @classmethod
    def setUpClass(cls) -> None:
        bundle = load_dataset("iris")
        cls.results = evaluate_all_models(
            bundle.features, bundle.target, test_size=0.2,
            n_estimators=30, random_state=42,
        )

    def test_all_seven_models_present(self) -> None:
        self.assertEqual(list(self.results), MODEL_NAMES)
        self.assertEqual(len(self.results), 7)

    def test_metrics_in_valid_range(self) -> None:
        for name, result in self.results.items():
            with self.subTest(model=name):
                self.assertEqual(result.model_name, name)
                for value in (result.train_accuracy, result.test_accuracy,
                              result.macro_f1, result.cv_mean):
                    self.assertGreaterEqual(value, 0.0)
                    self.assertLessEqual(value, 1.0)
                self.assertGreaterEqual(result.cv_std, 0.0)
                self.assertGreater(result.test_accuracy, 0.75)

    def test_confusion_matrix_shape_and_total(self) -> None:
        for name, result in self.results.items():
            with self.subTest(model=name):
                self.assertEqual(
                    result.confusion_matrix.shape,
                    (len(result.class_names), len(result.class_names)),
                )
                self.assertEqual(int(result.confusion_matrix.sum()), len(result.y_test))

    def test_tree_feature_importances(self) -> None:
        for name in ("Decision Tree", "Bagging", "Random Forest"):
            with self.subTest(model=name):
                importances = self.results[name].feature_importances
                self.assertIsNotNone(importances)
                assert importances is not None
                self.assertEqual(len(importances), 4)
                self.assertAlmostEqual(sum(importances.values()), 1.0, places=6)
        self.assertIsNone(self.results["Voting (Soft)"].feature_importances)


class TestSingleSampleVoting(unittest.TestCase):
    """單一樣本投票預測格式與機率加總。"""

    def test_voting_soft_prediction(self) -> None:
        bundle = load_dataset("iris")
        result = train_and_predict_single_sample(
            "Voting (Soft)", bundle.features, bundle.target,
            bundle.features.iloc[0], class_names=bundle.class_names,
            n_estimators=20, random_state=42,
        )
        self.assertEqual(result.model_name, "Voting (Soft)")
        self.assertGreaterEqual(len(result.base_learners), 3)
        self.assertEqual(len(result.final_probabilities), len(bundle.class_names))
        self.assertAlmostEqual(float(result.final_probabilities.sum()), 1.0, places=6)
        self.assertIn(result.final_predicted_class, range(len(bundle.class_names)))
        self.assertIn(result.final_predicted_class_name, bundle.class_names)
        for learner in result.base_learners:
            with self.subTest(learner=learner.name):
                self.assertAlmostEqual(float(learner.probabilities.sum()), 1.0, places=6)
                self.assertEqual(len(learner.probabilities), len(bundle.class_names))
                self.assertIn(learner.predicted_class, range(len(bundle.class_names)))

    def test_random_forest_base_learner_count(self) -> None:
        bundle = load_dataset("iris")
        result = train_and_predict_single_sample(
            "Random Forest", bundle.features, bundle.target,
            bundle.features.iloc[1], class_names=bundle.class_names,
            n_estimators=12, random_state=42,
        )
        self.assertEqual(len(result.base_learners), 12)
        self.assertAlmostEqual(float(result.final_probabilities.sum()), 1.0, places=6)


class TestPcaDecisionBoundary(unittest.TestCase):
    """PCA 2D 決策邊界網格形狀一致且無 NaN。"""

    def test_boundary_data(self) -> None:
        bundle = load_dataset("iris")
        data = compute_pca_2d_decision_boundary(
            bundle.features, bundle.target,
            model_a_name="Decision Tree", model_b_name="Random Forest",
            n_estimators=20, random_state=42, grid_resolution=10,
            class_names=bundle.class_names,
        )
        self.assertEqual(data.model_a_name, "Decision Tree")
        self.assertEqual(data.model_b_name, "Random Forest")
        self.assertEqual(len(data.train_points) + len(data.test_points), len(bundle.target))
        self.assertEqual(len(data.grid), 100)
        self.assertEqual(list(data.grid.columns), ["pc1", "pc2", "pred_a", "pred_b"])
        self.assertFalse(data.grid.isna().any().any())
        self.assertFalse(data.train_points[["pc1", "pc2"]].isna().any().any())
        self.assertFalse(data.test_points[["pc1", "pc2"]].isna().any().any())
        for column in ("pred_a", "pred_b"):
            self.assertTrue(set(data.grid[column].unique()).issubset(range(len(bundle.class_names))))
        self.assertEqual(len(data.explained_variance_ratio), 2)
        self.assertGreater(float(np.sum(data.explained_variance_ratio)), 0.0)
        self.assertLessEqual(float(np.sum(data.explained_variance_ratio)), 1.0)


class TestCrowdWisdom(unittest.TestCase):
    """群眾智慧多數決準確率數值正確。"""

    def test_single_classifier(self) -> None:
        self.assertAlmostEqual(crowd_wisdom_accuracy(0.7, 1), 0.7, places=10)
        self.assertAlmostEqual(crowd_wisdom_accuracy(0.5, 1), 0.5, places=10)

    def test_coin_flip_stays_at_half(self) -> None:
        for n in (1, 3, 5, 11):
            with self.subTest(n=n):
                self.assertAlmostEqual(crowd_wisdom_accuracy(0.5, n), 0.5, places=10)

    def test_monotonic_and_tends_to_one_for_odd_n(self) -> None:
        values = [crowd_wisdom_accuracy(0.7, n) for n in range(1, 32, 2)]
        for previous, current in zip(values, values[1:]):
            self.assertLess(previous, current)
        self.assertGreater(crowd_wisdom_accuracy(0.7, 101), 0.99)

    def test_below_half_tends_to_zero(self) -> None:
        self.assertLess(crowd_wisdom_accuracy(0.3, 101), 0.01)

    def test_curve(self) -> None:
        curve = crowd_wisdom_curve(0.7, 5)
        self.assertEqual(list(curve.columns), ["n", "accuracy"])
        self.assertEqual(list(curve["n"]), [1, 2, 3, 4, 5])
        self.assertAlmostEqual(float(curve.iloc[0]["accuracy"]), 0.7, places=10)

    def test_invalid_inputs(self) -> None:
        with self.assertRaises(ValueError):
            crowd_wisdom_accuracy(1.2, 3)
        with self.assertRaises(ValueError):
            crowd_wisdom_accuracy(0.7, 0)


if __name__ == "__main__":
    unittest.main()
