"""2026_12_03 ML 建模管線與 Streamlit 三頁工作台測試。"""

from __future__ import annotations

import io
import math
import sys
import unittest
from datetime import date
from pathlib import Path

import pandas as pd
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
from streamlit.testing.v1 import AppTest

APP_DIR = Path(__file__).resolve().parents[1]
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from ml_pipeline import (  # noqa: E402
    BASELINE_COL,
    BASELINE_PRED_EXPORT_COL,
    BASELINE_RESIDUAL_EXPORT_COL,
    BASELINE_SOURCE_COL,
    BASELINE_VERSION,
    COMPARISON_MODELS,
    FEATURE_CANDIDATES,
    SUPPORTED_MODELS,
    TARGET_COL_DEFAULT,
    TEST_DATASET_PATH,
    TRAIN_DATASET_PATH,
    ModelConfig,
    SplitConfig,
    TrainingResult,
    build_comparison_export_df,
    build_comparison_summary_paragraphs,
    build_comparison_table_df,
    build_model_config_for_model,
    compute_baseline_improvement,
    compute_dataset_overview,
    compute_equal_scale_scatter_config,
    get_feature_candidates,
    load_modeling_data,
    rank_comparison_results,
    split_train_test,
    train_and_evaluate,
)


class TestMLPipeline(unittest.TestCase):
    """驗證雙來源 CSV 載入、MA20 基準計算、切分、CV 與多模型評估邏輯。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.df = load_modeling_data(TRAIN_DATASET_PATH, TEST_DATASET_PATH)

    def test_load_and_overview(self) -> None:
        self.assertEqual(self.df.shape, (4845, 6))
        self.assertTrue(self.df["日期"].is_monotonic_increasing)
        self.assertNotIn("2019-12-31", set(self.df["日期"]))
        for removed_col in ("資料品質等級", "建議建模", "預測Y（公式）"):
            self.assertNotIn(removed_col, self.df.columns)

        overview = compute_dataset_overview(self.df, TARGET_COL_DEFAULT)
        self.assertEqual(overview.row_count, 4845)
        self.assertEqual(overview.col_count, 6)
        self.assertEqual(overview.derived_col_count, 1)
        self.assertEqual(overview.date_min, "2003-12-31")
        self.assertEqual(overview.date_max, "2023-10-19")
        self.assertEqual(overview.missing_col_count, 0)
        self.assertIsNotNone(overview.baseline_mae)
        self.assertAlmostEqual(float(overview.baseline_mae or 0.0), 41.039845, places=4)

        source_map = overview.source_files.set_index("檔名").to_dict(orient="index")
        self.assertIn("英鎊期貨_訓練集.csv", source_map)
        self.assertIn("英鎊期貨_測試集.csv", source_map)
        self.assertEqual(source_map["英鎊期貨_訓練集.csv"]["原始列數"], 3893)
        self.assertEqual(source_map["英鎊期貨_訓練集.csv"]["原始欄數"], 6)
        self.assertEqual(source_map["英鎊期貨_測試集.csv"]["原始列數"], 952)
        self.assertEqual(source_map["英鎊期貨_測試集.csv"]["原始欄數"], 5)

        split_counts = dict(zip(overview.split_summary["資料集"], overview.split_summary["筆數"]))
        self.assertEqual(split_counts["開發期(≤2019)"], 3893)
        self.assertEqual(split_counts["保留測試期(≥2020)"], 952)
        self.assertNotIn("建議建模=1", overview.split_summary.columns)
        split_files = dict(
            zip(overview.split_summary["資料集"], overview.split_summary["來源檔案"])
        )
        self.assertEqual(split_files["開發期(≤2019)"], "英鎊期貨_訓練集.csv")
        self.assertEqual(split_files["保留測試期(≥2020)"], "英鎊期貨_測試集.csv")

        role_text = " ".join(overview.column_roles["欄位"].astype(str).tolist())
        self.assertNotIn("資料品質等級", role_text)
        self.assertNotIn("建議建模", role_text)
        self.assertNotIn("預測Y（公式）", role_text)
        self.assertIn(BASELINE_COL, role_text)
        baseline_role = overview.column_roles.loc[
            overview.column_roles["欄位"] == BASELINE_COL, "角色"
        ].iloc[0]
        self.assertEqual(baseline_role, "衍生欄位／基準預測")

        corr_fields = overview.correlation_summary["欄位"].tolist()
        self.assertEqual(set(corr_fields), set(FEATURE_CANDIDATES))
        self.assertNotIn("預測Y（公式）", corr_fields)

    def test_ma20_baseline_and_gradient_boosting_acceptance(self) -> None:
        split_cfg = SplitConfig(mode="dataset_col", cv_folds=5)
        model_cfg = ModelConfig(
            model_name="Gradient Boosting",
            target_col=TARGET_COL_DEFAULT,
            feature_cols=FEATURE_CANDIDATES,
            n_estimators=200,
            learning_rate=0.05,
            max_depth=4,
            min_samples_leaf=5,
            random_state=42,
        )
        result = train_and_evaluate(
            self.df,
            split_cfg=split_cfg,
            model_cfg=model_cfg,
            run_id=1,
        )
        self.assertEqual(result.train_count, 3893)
        self.assertEqual(result.test_count, 952)
        self.assertEqual(result.baseline_version, BASELINE_VERSION)

        # MA20 基準模型驗收
        self.assertAlmostEqual(float(result.baseline_test_mae or 0.0), 36.488918, places=4)
        self.assertAlmostEqual(float(result.baseline_test_rmse or 0.0), 55.187328, places=4)
        self.assertAlmostEqual(float(result.baseline_test_r2 or 0.0), 0.181341, places=4)

        # Gradient Boosting 驗收
        self.assertAlmostEqual(result.test_mae, 35.036714, places=4)
        self.assertAlmostEqual(result.test_rmse, 51.616353, places=4)
        self.assertAlmostEqual(result.test_r2, 0.283858, places=4)

        # 改善幅度驗收
        imp = compute_baseline_improvement(result)
        self.assertAlmostEqual(float(imp["mae_improve"] or 0.0), 1.452204, places=4)
        self.assertAlmostEqual(float(imp["mae_improve_pct"] or 0.0), 3.979849, places=4)
        self.assertAlmostEqual(float(imp["rmse_improve"] or 0.0), 3.570975, places=4)
        self.assertAlmostEqual(float(imp["r2_improve"] or 0.0), 0.102517, places=4)

        # 第一筆測試資料核對與原始測試集 range_ma20 一致性驗證
        raw_test_df = pd.read_csv(TEST_DATASET_PATH, encoding="utf-8-sig")
        expected_base_mae = float(
            mean_absolute_error(raw_test_df["y_next_range"], raw_test_df["range_ma20"])
        )
        expected_base_rmse = float(
            root_mean_squared_error(raw_test_df["y_next_range"], raw_test_df["range_ma20"])
        )
        expected_base_r2 = float(r2_score(raw_test_df["y_next_range"], raw_test_df["range_ma20"]))
        self.assertAlmostEqual(float(result.baseline_test_mae or 0.0), expected_base_mae, places=10)
        self.assertAlmostEqual(float(result.baseline_test_rmse or 0.0), expected_base_rmse, places=10)
        self.assertAlmostEqual(float(result.baseline_test_r2 or 0.0), expected_base_r2, places=10)

        first_row = result.eval_df.iloc[0]
        self.assertEqual(first_row["日期"], "2020-01-02")
        self.assertAlmostEqual(float(first_row["range_ma20"]), 114.85, places=4)
        self.assertAlmostEqual(float(first_row["實際振幅"]), 106.0, places=4)
        self.assertAlmostEqual(float(first_row[BASELINE_PRED_EXPORT_COL]), 114.85, places=4)
        self.assertAlmostEqual(float(first_row[BASELINE_RESIDUAL_EXPORT_COL]), -8.85, places=4)
        self.assertTrue(
            (
                result.eval_df[BASELINE_PRED_EXPORT_COL].round(6)
                == raw_test_df["range_ma20"].round(6)
            ).all()
        )

    def test_splits_and_custom_date(self) -> None:
        tr_df, te_df, _, _ = split_train_test(self.df, SplitConfig(mode="dataset_col"))
        self.assertEqual(len(tr_df), 3893)
        self.assertEqual(len(te_df), 952)

        custom_tr, custom_te, _, _ = split_train_test(
            self.df,
            SplitConfig(mode="custom_date", custom_split_date=date(2020, 1, 1)),
        )
        self.assertEqual(len(custom_tr), 3893)
        self.assertEqual(len(custom_te), 952)

        custom_res = train_and_evaluate(
            self.df,
            split_cfg=SplitConfig(mode="custom_date", custom_split_date=date(2018, 1, 1), cv_folds=5),
            model_cfg=ModelConfig(model_name="Ridge", feature_cols=FEATURE_CANDIDATES),
            run_id=99,
        )
        self.assertGreater(custom_res.train_count, 3000)
        self.assertGreater(custom_res.test_count, 1000)
        self.assertIsNotNone(custom_res.baseline_test_mae)

    def test_train_all_supported_models_and_csv_export(self) -> None:
        split_cfg = SplitConfig(mode="dataset_col", cv_folds=5)
        baseline_maes: list[float] = []
        baseline_rmses: list[float] = []
        baseline_r2s: list[float] = []

        for idx, model_name in enumerate(SUPPORTED_MODELS, start=1):
            with self.subTest(model_name=model_name):
                model_cfg = ModelConfig(
                    model_name=model_name,
                    target_col=TARGET_COL_DEFAULT,
                    feature_cols=FEATURE_CANDIDATES,
                    n_estimators=60,
                    max_depth=6,
                    min_samples_leaf=5,
                    random_state=42,
                )
                result = train_and_evaluate(
                    self.df,
                    split_cfg=split_cfg,
                    model_cfg=model_cfg,
                    run_id=idx,
                )
                self.assertEqual(result.train_count, 3893)
                self.assertEqual(result.test_count, 952)
                self.assertEqual(len(result.cv_fold_metrics), 5)
                self.assertIsNotNone(result.baseline_test_mae)
                baseline_maes.append(float(result.baseline_test_mae or 0.0))
                baseline_rmses.append(float(result.baseline_test_rmse or 0.0))
                baseline_r2s.append(float(result.baseline_test_r2 or 0.0))
                self.assertGreater(result.test_r2, 0.0)
                self.assertAlmostEqual(
                    float(result.importance_df["重要性"].sum()),
                    1.0,
                    places=5,
                )
                for col in (
                    "日期",
                    "實際振幅",
                    "模型預測振幅",
                    "模型殘差",
                    BASELINE_PRED_EXPORT_COL,
                    BASELINE_RESIDUAL_EXPORT_COL,
                ):
                    self.assertIn(col, result.eval_df.columns)
                for old_col in ("資料品質等級", "建議建模", "預測Y（公式）", "公式殘差"):
                    self.assertNotIn(old_col, result.eval_df.columns)

                # 驗證 UTF-8-SIG CSV 下載編碼與欄位
                csv_bytes = result.eval_df.to_csv(index=False, encoding="utf-8-sig").encode(
                    "utf-8-sig"
                )
                self.assertTrue(csv_bytes.startswith(b"\xef\xbb\xbf"))
                parsed = pd.read_csv(io.BytesIO(csv_bytes), encoding="utf-8-sig")
                self.assertEqual(len(parsed), 952)
                self.assertIn(BASELINE_PRED_EXPORT_COL, parsed.columns)
                self.assertIn(BASELINE_RESIDUAL_EXPORT_COL, parsed.columns)

        self.assertEqual(len({round(v, 8) for v in baseline_maes}), 1)
        self.assertEqual(len({round(v, 8) for v in baseline_rmses}), 1)
        self.assertEqual(len({round(v, 8) for v in baseline_r2s}), 1)

    def test_range_ma20_feature_and_unchecked_baseline(self) -> None:
        candidates = get_feature_candidates(self.df, TARGET_COL_DEFAULT)
        self.assertIn(BASELINE_SOURCE_COL, candidates)

        # 取消勾選 range_ma20 時，MA20 基準仍應獨立依 test_df['range_ma20'] 計算
        res_without_ma20 = train_and_evaluate(
            self.df,
            split_cfg=SplitConfig(mode="dataset_col", cv_folds=5),
            model_cfg=ModelConfig(
                model_name="Linear Regression",
                target_col=TARGET_COL_DEFAULT,
                feature_cols=("range_pts", "regime_post_2011"),
                random_state=42,
            ),
            run_id=7,
        )
        self.assertEqual(res_without_ma20.feature_cols, ["range_pts", "regime_post_2011"])
        self.assertAlmostEqual(float(res_without_ma20.baseline_test_mae or 0.0), 36.488918, places=4)
        self.assertAlmostEqual(
            float(res_without_ma20.baseline_test_rmse or 0.0), 55.187328, places=4
        )
        self.assertAlmostEqual(float(res_without_ma20.baseline_test_r2 or 0.0), 0.181341, places=4)
        self.assertIn(BASELINE_PRED_EXPORT_COL, res_without_ma20.eval_df.columns)
        self.assertAlmostEqual(
            float(res_without_ma20.eval_df.iloc[0][BASELINE_PRED_EXPORT_COL]), 114.85, places=4
        )

    def test_baseline_improvement_edge_cases(self) -> None:
        base_kwargs = dict(
            run_id=1,
            timestamp="00:00:00",
            model_name="Ridge",
            target_col=TARGET_COL_DEFAULT,
            feature_cols=list(FEATURE_CANDIDATES),
            train_count=100,
            test_count=20,
            train_label="dev",
            test_label="test",
            cv_folds=5,
            cv_mae_mean=10.0,
            cv_rmse_mean=12.0,
            cv_r2_mean=0.2,
            cv_fold_metrics=pd.DataFrame(),
            test_mae=10.0,
            test_rmse=12.0,
            test_r2=0.2,
            baseline_test_mae=0.0,
            baseline_test_rmse=10.0,
            baseline_test_r2=0.3,
            eval_df=pd.DataFrame(),
            importance_df=pd.DataFrame(),
            duration_sec=0.1,
            pipeline=None,  # type: ignore[arg-type]
        )
        zero_base = TrainingResult(**base_kwargs)
        imp_zero = compute_baseline_improvement(zero_base)
        self.assertEqual(imp_zero["mae_improve"], -10.0)
        self.assertIsNone(imp_zero["mae_improve_pct"])
        self.assertEqual(imp_zero["rmse_improve"], -2.0)
        self.assertAlmostEqual(float(imp_zero["r2_improve"] or 0.0), -0.1, places=8)

        nan_kwargs = dict(base_kwargs)
        nan_kwargs["baseline_test_mae"] = math.nan
        nan_kwargs["baseline_test_rmse"] = None
        nan_kwargs["baseline_test_r2"] = 0.2
        imp_nan = compute_baseline_improvement(TrainingResult(**nan_kwargs))
        self.assertIsNone(imp_nan["mae_improve"])
        self.assertIsNone(imp_nan["mae_improve_pct"])
        self.assertIsNone(imp_nan["rmse_improve"])
        self.assertEqual(imp_nan["r2_improve"], 0.0)

    def test_batch_comparison_consistency_ranking_and_export(self) -> None:
        split_cfg = SplitConfig(mode="dataset_col", cv_folds=5)
        batch_results: list[TrainingResult] = []
        for comp_model in COMPARISON_MODELS:
            cfg = build_model_config_for_model(comp_model)
            res = train_and_evaluate(self.df, split_cfg=split_cfg, model_cfg=cfg, run_id=1)
            batch_results.append(res)

        # 驗證各模型獨立使用正確預設超參數，不誤套其他模型參數
        by_name = {r.model_name: r for r in batch_results}
        self.assertAlmostEqual(by_name["Gradient Boosting"].test_mae, 35.036714, places=4)
        self.assertAlmostEqual(by_name["HistGradientBoosting"].test_mae, 35.227471, places=4)
        self.assertAlmostEqual(by_name["Ridge"].test_mae, 35.247108, places=4)
        self.assertAlmostEqual(by_name["Linear Regression"].test_mae, 35.247724, places=4)
        self.assertAlmostEqual(by_name["Random Forest"].test_mae, 35.587763, places=4)

        # 驗證五種模型共用同一批測試資料與完全一致的 MA20 基準指標
        self.assertEqual({r.test_count for r in batch_results}, {952})
        self.assertEqual({r.test_date_range for r in batch_results}, {"2020-01-02 ~ 2023-10-19"})
        self.assertEqual({round(float(r.baseline_test_mae or 0.0), 10) for r in batch_results}, {round(float(batch_results[0].baseline_test_mae or 0.0), 10)})
        self.assertEqual({round(float(r.baseline_test_rmse or 0.0), 10) for r in batch_results}, {round(float(batch_results[0].baseline_test_rmse or 0.0), 10)})
        self.assertEqual({round(float(r.baseline_test_r2 or 0.0), 10) for r in batch_results}, {round(float(batch_results[0].baseline_test_r2 or 0.0), 10)})

        # 驗證單一與批次模式在完全相同設定下完全一致（含五種模型）
        for comp_model in COMPARISON_MODELS:
            single_res = train_and_evaluate(
                self.df,
                split_cfg=split_cfg,
                model_cfg=build_model_config_for_model(comp_model),
                run_id=88,
            )
            self.assertEqual(single_res.test_mae, by_name[comp_model].test_mae)
            self.assertEqual(single_res.test_rmse, by_name[comp_model].test_rmse)
            self.assertEqual(single_res.test_r2, by_name[comp_model].test_r2)
            self.assertEqual(single_res.cv_mae_mean, by_name[comp_model].cv_mae_mean)

        # 驗證排名依未四捨五入測試 MAE 由小到大排序（區分 Ridge 與 Linear Regression）
        ranked = rank_comparison_results(batch_results)
        self.assertEqual(
            [r.model_name for r in ranked],
            [
                "Gradient Boosting",
                "HistGradientBoosting",
                "Ridge",
                "Linear Regression",
                "Random Forest",
            ],
        )

        # 驗證比較表含 5 模型 + 基準最後一列
        table_df = build_comparison_table_df(batch_results, include_baseline_row=True)
        self.assertEqual(len(table_df), 6)
        self.assertEqual(table_df.iloc[0]["排名"], "1")
        self.assertEqual(table_df.iloc[0]["模型名稱"], "Gradient Boosting")
        self.assertEqual(table_df.iloc[-1]["排名"], "基準")
        self.assertAlmostEqual(float(table_df.iloc[-1]["測試 MAE"]), 36.488918, places=4)

        # 驗證比較 CSV 匯出欄位與 UTF-8-SIG 編碼及完整精度
        export_df = build_comparison_export_df(
            batch_results, batch_run_id=1, batch_timestamp="15:00:00"
        )
        expected_cols = {
            "批次實驗編號",
            "實驗時間",
            "模型名稱",
            "排名",
            "預測目標",
            "特徵名稱",
            "訓練筆數",
            "測試筆數",
            "訓練日期區間",
            "測試日期區間",
            "交叉驗證折數",
            "模型超參數",
            "CV MAE",
            "測試 MAE",
            "測試 RMSE",
            "測試 R²",
            "MA20 基準 MAE",
            "MAE 改善點數",
            "MAE 改善率（%）",
            "random_state",
            "Scikit-learn 版本",
        }
        self.assertTrue(expected_cols.issubset(set(export_df.columns)))
        csv_bytes = export_df.to_csv(index=False, encoding="utf-8-sig").encode("utf-8-sig")
        self.assertTrue(csv_bytes.startswith(b"\xef\xbb\xbf"))
        parsed_export = pd.read_csv(io.BytesIO(csv_bytes), encoding="utf-8-sig")
        self.assertEqual(len(parsed_export), 5)
        self.assertAlmostEqual(float(parsed_export.iloc[0]["測試 MAE"]), 35.036714, places=5)

        # 驗證動態研究結果摘要（不含禁用用語，並支援負改善情境）
        p1, p2 = build_comparison_summary_paragraphs(batch_results)
        self.assertIn("Gradient Boosting", p1)
        self.assertIn("3,893", p1)
        self.assertIn("952", p1)
        self.assertIn("3.98%", p1)
        self.assertIn("僅代表指定資料期間的比較結果", p2)
        for forbidden in ("預測準確率96%", "保證獲利", "已證實未來有效", "絕對最佳模型"):
            self.assertNotIn(forbidden, p1 + p2)

        worse_res = TrainingResult(
            run_id=2,
            timestamp="15:01:00",
            model_name="Linear Regression",
            target_col=TARGET_COL_DEFAULT,
            feature_cols=list(FEATURE_CANDIDATES),
            train_count=100,
            test_count=20,
            train_label="dev",
            test_label="test",
            cv_folds=5,
            cv_mae_mean=40.0,
            cv_rmse_mean=50.0,
            cv_r2_mean=0.1,
            cv_fold_metrics=pd.DataFrame(),
            test_mae=40.0,
            test_rmse=50.0,
            test_r2=0.1,
            baseline_test_mae=36.0,
            baseline_test_rmse=48.0,
            baseline_test_r2=0.2,
            eval_df=pd.DataFrame(),
            importance_df=pd.DataFrame(),
            duration_sec=0.1,
            pipeline=None,  # type: ignore[arg-type]
        )
        worse_p1, _ = build_comparison_summary_paragraphs([worse_res])
        self.assertIn("高出 4.00 點", worse_p1)
        self.assertIn("-11.11%", worse_p1)

    def test_batch_comparison_custom_split_and_unchecked_ma20(self) -> None:
        split_cfg = SplitConfig(
            mode="custom_date",
            custom_split_date=date(2019, 1, 1),
            cv_folds=4,
        )
        results: list[TrainingResult] = []
        for comp_model in COMPARISON_MODELS:
            cfg = build_model_config_for_model(
                comp_model,
                target_col=TARGET_COL_DEFAULT,
                feature_cols=("range_pts", "regime_post_2011"),
            )
            results.append(train_and_evaluate(self.df, split_cfg=split_cfg, model_cfg=cfg, run_id=3))
        self.assertEqual(len({r.test_count for r in results}), 1)
        self.assertEqual(len({round(float(r.baseline_test_mae or 0.0), 10) for r in results}), 1)
        self.assertIsNotNone(results[0].baseline_test_mae)

    def test_validation_errors(self) -> None:
        with self.assertRaises(ValueError):
            train_and_evaluate(
                self.df,
                split_cfg=SplitConfig(),
                model_cfg=ModelConfig(feature_cols=()),
            )
        with self.assertRaises(ValueError):
            train_and_evaluate(
                self.df,
                split_cfg=SplitConfig(),
                model_cfg=ModelConfig(feature_cols=(TARGET_COL_DEFAULT,)),
            )
        with self.assertRaises(ValueError):
            train_and_evaluate(
                self.df,
                split_cfg=SplitConfig(mode="custom_date", custom_split_date=date(2003, 1, 1)),
                model_cfg=ModelConfig(),
            )

    def test_equal_scale_scatter_config(self) -> None:
        cfg = compute_equal_scale_scatter_config([37.0, 678.0], [67.98, 292.12])
        self.assertEqual(cfg["x_min"], 0.0)
        self.assertEqual(cfg["x_max"], 700.0)
        self.assertEqual(cfg["y_min"], 0.0)
        self.assertEqual(cfg["y_max"], 300.0)
        self.assertEqual(cfg["line_start"], 0.0)
        self.assertEqual(cfg["line_end"], 300.0)
        px_per_unit_x = float(cfg["grid_width"]) / (float(cfg["x_max"]) - float(cfg["x_min"]))
        px_per_unit_y = float(cfg["grid_height"]) / (float(cfg["y_max"]) - float(cfg["y_min"]))
        self.assertAlmostEqual(px_per_unit_x, px_per_unit_y, places=4)
        for entry in cfg["media"]:
            grid = entry["option"]["grid"]
            media_px_x = float(grid["width"]) / (float(cfg["x_max"]) - float(cfg["x_min"]))
            media_px_y = float(grid["height"]) / (float(cfg["y_max"]) - float(cfg["y_min"]))
            self.assertAlmostEqual(media_px_x, media_px_y, places=2)


class TestStreamlitWorkbench(unittest.TestCase):
    """使用 Streamlit AppTest 驗證側邊欄雙檔顯示、MA20 基準與 3 頁互動流程。"""

    def test_three_page_workflow(self) -> None:
        at = AppTest.from_file(str(APP_DIR / "streamlit_app.py"), default_timeout=45)
        # 模擬舊版本 Session State 殘留，驗證版本隔離同時保留使用者一般設定
        at.session_state["experiment_history"] = [{"實驗": "#0", "基準 MAE": 35.25}]
        at.session_state["cv_folds"] = 5
        at.run()
        self.assertFalse(at.exception, msg=f"Overview page failed: {at.exception}")
        self.assertEqual(at.session_state["baseline_version"], BASELINE_VERSION)
        self.assertEqual(at.session_state["experiment_history"], [])
        self.assertEqual(at.session_state["cv_folds"], 5)

        sidebar_text = "\n".join(
            [m.value for m in at.sidebar.markdown] + [c.value for c in at.sidebar.caption]
        )
        self.assertIn("英鎊期貨_訓練集.csv", sidebar_text)
        self.assertIn("英鎊期貨_測試集.csv", sidebar_text)

        self.assertEqual(
            [m.label for m in at.metric],
            ["總筆數", "建模資料欄位數", "日期區間", "缺值欄位"],
        )
        self.assertEqual(at.metric[0].value, "4,845")
        self.assertEqual(at.metric[1].value, "6")
        self.assertEqual(at.metric[1].delta, "另含1個衍生基準預測欄位")
        self.assertEqual(at.metric[2].value, "2003 – 2023")
        self.assertEqual(at.metric[2].delta, "2003-12-31 ~ 2023-10-19")
        self.assertEqual(at.metric[3].value, "0")

        # 驗證全體資料 MA20 基準統計與資料預覽衍生欄位
        stats_df = at.dataframe[-2].value
        self.assertIn("MA20 基準 MAE（全體資料）", stats_df["統計項目"].tolist())
        ma20_full_row = stats_df[stats_df["統計項目"] == "MA20 基準 MAE（全體資料）"].iloc[0]
        self.assertAlmostEqual(float(ma20_full_row["數值"]), 41.039845, places=4)

        preview_df = at.dataframe[-1].value
        self.assertEqual(len(preview_df), 6)
        self.assertIn(BASELINE_COL, preview_df.columns)
        self.assertTrue((preview_df[BASELINE_COL] == preview_df["range_ma20"]).all())
        self.assertNotIn("預測Y（公式）", preview_df.columns)

        # 切換資料預覽至測試集 CSV
        at.get("segmented_control")[0].set_value("英鎊期貨_測試集.csv").run()
        self.assertFalse(at.exception, msg=f"Preview switch failed: {at.exception}")
        test_preview_df = at.dataframe[-1].value
        self.assertEqual(len(test_preview_df), 5)
        self.assertEqual(set(test_preview_df["資料集"]), {"保留測試期(≥2020)"})

        # 訓練前進入第 3 頁：全體 MA20 基準 MAE 應為 41.04，其餘指標為 —
        at.switch_page("app_pages/evaluation_results.py").run()
        self.assertFalse(at.exception, msg=f"Eval pre-train failed: {at.exception}")
        # 新版預設展示已核實的七模型，切至自訂實驗後檢查原始空白狀態。
        self.assertEqual(at.metric[4].value, "72.46%")
        at.radio(key="display_mode").set_value("自訂實驗").run()
        self.assertEqual(at.metric[0].label, "基準 MAE（MA20，全體）")
        self.assertEqual(at.metric[0].value, "41.04")
        self.assertEqual(at.metric[1].value, "—")

        # 進入第 2 頁設定 Gradient Boosting 驗收參數並訓練
        at.switch_page("app_pages/model_config.py").run()
        self.assertFalse(at.exception, msg=f"Config page failed: {at.exception}")
        self.assertEqual([cb.label for cb in at.checkbox], list(FEATURE_CANDIDATES))
        self.assertTrue(all(cb.value for cb in at.checkbox))
        at.selectbox(key="model_name").select("Gradient Boosting").run()
        at.slider(key="gb_n_estimators").set_value(200).run()
        at.slider(key="gb_learning_rate").set_value(0.05).run()
        at.slider(key="gb_max_depth").set_value(4).run()
        at.slider(key="rf_min_samples_leaf").set_value(5).run()
        at.button(key="train_btn").click().run()
        self.assertFalse(at.exception, msg=f"Training failed: {at.exception}")
        self.assertIsNotNone(at.session_state["latest_result"])
        self.assertEqual(len(at.session_state["experiment_history"]), 1)

        # 切回第 3 頁驗證評估指標、改善幅度、開關文字與實驗紀錄
        at.switch_page("app_pages/evaluation_results.py").run()
        self.assertFalse(at.exception, msg=f"Eval post-train failed: {at.exception}")
        self.assertEqual(at.metric[0].label, "基準 MAE（MA20，測試期）")
        self.assertEqual(at.metric[0].value, "36.49")
        self.assertEqual(at.metric[1].value, "35.04")
        self.assertEqual(at.metric[1].delta, "改善 1.45 點（3.98%）")
        self.assertEqual(at.metric[2].value, "51.62")
        self.assertEqual(at.metric[2].delta, "改善 3.57 點")
        self.assertEqual(at.metric[3].value, "0.2839")
        self.assertEqual(at.metric[3].delta, "提升 +0.1025")
        self.assertEqual(at.toggle[0].label, "顯示 MA20 基準")
        self.assertTrue(at.toggle[0].value)
        hist_df = at.dataframe[-1].value
        self.assertIn("MA20 MAE", hist_df.columns)
        self.assertIn("MAE 改善率 (%)", hist_df.columns)

        # 切換關閉 MA20 基準開關，確認圖表不報錯
        at.toggle(key="show_baseline_ts").set_value(False).run()
        self.assertFalse(at.exception, msg=f"Toggle baseline failed: {at.exception}")
        self.assertFalse(at.toggle[0].value)

        # 切回第 2 頁取消勾選 range_ma20 後訓練，驗證基準 MAE 仍維持 36.49
        at.switch_page("app_pages/model_config.py").run()
        self.assertFalse(at.exception, msg=f"Return to config failed: {at.exception}")
        at.checkbox(key="feat_range_ma20").uncheck().run()
        at.selectbox(key="model_name").select("Linear Regression").run()
        at.button(key="train_btn").click().run()
        self.assertFalse(at.exception, msg=f"Train without range_ma20 failed: {at.exception}")
        self.assertEqual(len(at.session_state["experiment_history"]), 2)

        at.switch_page("app_pages/evaluation_results.py").run()
        self.assertFalse(at.exception, msg=f"Eval without range_ma20 failed: {at.exception}")
        self.assertEqual(at.metric[0].value, "36.49")
        self.assertFalse(at.toggle[0].value)

    def test_batch_five_models_comparison_ui(self) -> None:
        at = AppTest.from_file(str(APP_DIR / "streamlit_app.py"), default_timeout=90)
        at.run()
        self.assertFalse(at.exception)

        # 未比較前進入第 3 頁，應顯示引導訊息
        at.switch_page("app_pages/evaluation_results.py").run()
        self.assertFalse(at.exception)
        # 新版預設展示已核實的七模型，切至自訂實驗後檢查原始空白狀態。
        self.assertEqual(at.metric[4].value, "72.46%")
        at.radio(key="display_mode").set_value("自訂實驗").run()
        info_text = "\n".join(el.value for el in at.info)
        self.assertIn("一鍵比較五種模型", info_text)

        # 進入第 2 頁先執行單一訓練（Random Forest），確認後續批次比較不會覆蓋單一訓練結果
        at.switch_page("app_pages/model_config.py").run()
        self.assertFalse(at.exception)
        at.button(key="train_btn").click().run()
        self.assertFalse(at.exception, msg=f"Single RF train failed: {at.exception}")
        single_run_id = at.session_state["latest_result"].run_id
        self.assertEqual(len(at.session_state["experiment_history"]), 1)

        # 點擊「一鍵比較五種模型」
        at.button(key="compare_all_btn").click().run()
        self.assertFalse(at.exception, msg=f"Batch comparison failed: {at.exception}")
        self.assertTrue(at.session_state["comparison_is_complete"])
        self.assertEqual(len(at.session_state["comparison_results"]), 5)
        self.assertEqual(at.session_state["comparison_run_id"], 1)
        # 手動單一訓練結果與實驗紀錄不得被覆蓋
        self.assertEqual(at.session_state["latest_result"].run_id, single_run_id)
        self.assertEqual(len(at.session_state["experiment_history"]), 1)

        # 前往第 3 頁驗證兩個頁籤與比較結果指標／表格／圖表
        at.switch_page("app_pages/evaluation_results.py").run()
        self.assertFalse(at.exception, msg=f"Eval comparison tab failed: {at.exception}")
        metric_map = {m.label: m.value for m in at.metric}
        self.assertEqual(metric_map["測試 MAE 最低模型"], "Gradient Boosting")
        self.assertEqual(next(m.delta for m in at.metric if m.label == "最低測試 MAE"), "MA20 基準 36.49 點")
        self.assertEqual(metric_map["最低測試 MAE"], "35.04 點")
        self.assertEqual(metric_map["MAE 相對改善率"], "3.98%")

        # 單一模型頁籤透過下拉選單切換檢視 HistGradientBoosting（不重覆訓練）
        at.selectbox(key="single_eval_source").select("批次比較 #1：HistGradientBoosting").run()
        self.assertFalse(at.exception, msg=f"Switch single eval source failed: {at.exception}")
        self.assertEqual(at.session_state["comparison_run_id"], 1)
        self.assertEqual(at.session_state["run_counter"], 1)
        self.assertEqual(at.metric[1].value, "35.23")

        # 回到第 2 頁重複點擊一鍵比較五種模型，驗證無狀態/key 衝突
        at.switch_page("app_pages/model_config.py").run()
        self.assertFalse(at.exception)
        at.button(key="compare_all_btn").click().run()
        self.assertFalse(at.exception, msg=f"Second batch comparison failed: {at.exception}")
        self.assertEqual(at.session_state["comparison_run_id"], 2)
        self.assertEqual(len(at.session_state["comparison_results"]), 5)

        # 變更特徵設定後切回第 3 頁，應提示設定已變更；且模擬部分失敗時應清楚標示比較尚未完整
        at.checkbox(key="feat_range_ma20").uncheck().run()
        comp_results_copy = dict(at.session_state["comparison_results"])
        comp_results_copy.pop("Random Forest", None)
        at.session_state["comparison_results"] = comp_results_copy
        at.session_state["comparison_errors"] = {"Random Forest": "模擬訓練中斷"}
        at.session_state["comparison_is_complete"] = False
        at.switch_page("app_pages/evaluation_results.py").run()
        self.assertFalse(at.exception, msg=f"Partial failure / stale UI failed: {at.exception}")
        warning_texts = "\n".join(w.value for w in at.warning)
        self.assertIn("與本次批次比較不同", warning_texts)
        self.assertIn("尚未完整", warning_texts)
        self.assertIn("Random Forest", warning_texts)


if __name__ == "__main__":
    unittest.main()
