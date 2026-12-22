"""集成學習核心模組。

提供三個 scikit-learn 經典分類資料集的載入、基準模型與六種集成模型的
建立、訓練評估、單一樣本投票預測、PCA 二維決策邊界運算，以及群眾智慧
（多數決）準確率模擬，供教學應用程式與單元測試共用。
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, ClassifierMixin
from sklearn.decomposition import PCA
from sklearn.datasets import (
    load_breast_cancer,
    load_iris,
    load_wine,
)
from sklearn.ensemble import (
    AdaBoostClassifier,
    BaggingClassifier,
    GradientBoostingClassifier,
    RandomForestClassifier,
    StackingClassifier,
    VotingClassifier,
)
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

__all__ = [
    "DATASET_KEYS",
    "DATASET_DISPLAY_NAMES",
    "MODEL_NAMES",
    "MODEL_DESCRIPTIONS",
    "DatasetBundle",
    "EvaluationResult",
    "BaseLearnerPrediction",
    "VotePrediction",
    "BoundaryData",
    "list_datasets",
    "load_dataset",
    "create_model",
    "get_feature_importances",
    "evaluate_model",
    "evaluate_all_models",
    "evaluate_all_for_dataset",
    "results_to_dataframe",
    "predict_single_sample",
    "train_and_predict_single_sample",
    "compute_pca_2d_decision_boundary",
    "crowd_wisdom_accuracy",
    "majority_vote_accuracy",
    "crowd_wisdom_curve",
    "compute_crowd_wisdom_curve",
]

DATASET_KEYS: list[str] = ["iris", "wine", "breast_cancer"]

DATASET_DISPLAY_NAMES: dict[str, str] = {
    "iris": "鳶尾花（Iris）",
    "wine": "葡萄酒（Wine）",
    "breast_cancer": "乳癌診斷（Breast Cancer）",
}

MODEL_NAMES: list[str] = [
    "Decision Tree",
    "Bagging",
    "Random Forest",
    "AdaBoost",
    "Gradient Boosting",
    "Voting (Soft)",
    "Stacking",
]

MODEL_DESCRIPTIONS: dict[str, str] = {
    "Decision Tree": "基準模型：單一決策樹，規則直觀但容易過擬合。",
    "Bagging": "平行 Bootstrap 抽樣訓練多棵決策樹，再以平均／投票合併，降低變異。",
    "Random Forest": "Bagging 的增強版，訓練時另加入特徵隨機性，樹之間更具多樣性。",
    "AdaBoost": "序列式提升：後續弱學習器專注修正前一個模型犯錯的樣本，降低偏差。",
    "Gradient Boosting": "以梯度下降逐步修正殘差，序列式建立樹模型，降低偏差。",
    "Voting (Soft)": "異質模型以機率平均（軟投票）合併，取平均機率最大者為預測。",
    "Stacking": "以交叉驗證產生基礎模型預測，再訓練 Meta-learner 學習如何合併。",
}


@dataclass
class DatasetBundle:
    """單一資料集的結構化包裝。"""

    name: str
    display_name: str
    description: str
    features: pd.DataFrame
    target: np.ndarray
    target_names: np.ndarray
    feature_names: list[str]
    feature_descriptions: dict[str, str] = field(default_factory=dict)

    @property
    def n_samples(self) -> int:
        """樣本筆數。"""
        return int(self.features.shape[0])

    @property
    def n_features(self) -> int:
        """特徵欄位數。"""
        return int(self.features.shape[1])

    @property
    def n_classes(self) -> int:
        """類別數。"""
        return int(len(self.target_names))

    @property
    def class_names(self) -> list[str]:
        """類別名稱列表。"""
        return [str(name) for name in self.target_names]


def list_datasets() -> list[str]:
    """回傳支援的資料集鍵值列表。"""
    return list(DATASET_KEYS)


def _breast_cancer_feature_descriptions(feature_names: Sequence[str]) -> dict[str, str]:
    """由乳癌特徵命名規則產生繁體中文說明。"""
    mapping = {
        "radius": "細胞核半徑", "texture": "細胞核紋理", "perimeter": "細胞核周長",
        "area": "細胞核面積", "smoothness": "細胞核平滑度",
        "compactness": "細胞核緊密度", "concavity": "細胞核凹陷程度",
        "concave points": "細胞核凹陷點數量", "symmetry": "細胞核對稱性",
        "fractal dimension": "分形維度",
    }
    result: dict[str, str] = {}
    for feature in feature_names:
        parts = feature.split()
        prefix = parts[0] if parts else ""
        base = " ".join(parts[1:]) if len(parts) > 1 else feature
        qualifier = {"mean": "平均值", "se": "測量誤差（標準誤）", "worst": "最差值（平均前三高）"}.get(prefix, prefix)
        result[feature] = f"腫瘤細胞核{qualifier}：{mapping.get(base, base)}。"
    return result


def load_dataset(name: str) -> DatasetBundle:
    """載入指定資料集。

    參數:
        name: ``iris``、``wine`` 或 ``breast_cancer``。

    回傳:
        含中文顯示名稱、簡介、特徵 DataFrame、目標陣列與類別名稱的
        :class:`DatasetBundle`。
    """
    key = str(name).strip().lower()
    if key == "iris":
        raw = load_iris()
        descriptions = {
            "sepal length (cm)": "花萼長度（公分）。",
            "sepal width (cm)": "花萼寬度（公分）。",
            "petal length (cm)": "花瓣長度（公分）。",
            "petal width (cm)": "花瓣寬度（公分）。",
        }
        return DatasetBundle(
            name=key, display_name=DATASET_DISPLAY_NAMES[key],
            description="Fisher 經典鳶尾花資料集：150 朵花的花萼與花瓣量測值，"
                        "分為 Setosa、Versicolor 與 Virginica 三個品種。",
            features=pd.DataFrame(raw.data, columns=list(raw.feature_names)),
            target=np.asarray(raw.target), target_names=np.asarray(raw.target_names),
            feature_names=list(raw.feature_names), feature_descriptions=descriptions,
        )
    if key == "wine":
        raw = load_wine()
        descriptions = {
            "Alcohol": "酒精濃度。", "Malic acid": "蘋果酸含量。",
            "Ash": "灰分含量。", "Alcalinity of ash": "灰分鹼度。",
            "Magnesium": "鎂含量。", "Total phenols": "總酚含量。",
            "Flavanoids": "黃酮類含量。", "Nonflavanoid phenols": "非黃酮類酚含量。",
            "Proanthocyanins": "原花青素含量。", "Color intensity": "顏色強度。",
            "Hue": "色調。", "OD280/OD315 of diluted wines": "稀釋酒在 280/315nm 的光密度比。",
            "Proline": "脯胺酸含量。",
        }
        return DatasetBundle(
            name=key, display_name=DATASET_DISPLAY_NAMES[key],
            description="義大利葡萄酒化學成分資料集：178 個樣本的 13 項化學指標，"
                        "分為三個葡萄品種（Cultivar 1、2、3）。",
            features=pd.DataFrame(raw.data, columns=list(raw.feature_names)),
            target=np.asarray(raw.target), target_names=np.asarray(raw.target_names),
            feature_names=list(raw.feature_names), feature_descriptions=descriptions,
        )
    if key == "breast_cancer":
        raw = load_breast_cancer()
        feature_names = list(raw.feature_names)
        return DatasetBundle(
            name=key, display_name=DATASET_DISPLAY_NAMES[key],
            description="威斯康辛乳癌診斷資料集：569 個腫瘤細胞核影像特徵，"
                        "目標為良性（malignant，惡性）或惡性（benign，良性）診斷。",
            features=pd.DataFrame(raw.data, columns=feature_names),
            target=np.asarray(raw.target), target_names=np.asarray(raw.target_names),
            feature_names=feature_names,
            feature_descriptions=_breast_cancer_feature_descriptions(feature_names),
        )
    raise ValueError(f"不支援的資料集：{name!r}，請選擇 {DATASET_KEYS} 之一。")


def _logistic_pipeline(random_state: int) -> Pipeline:
    """建立標準化＋邏輯回歸的管線（Voting / Stacking 的基礎模型）。"""
    return Pipeline([
        ("scaler", StandardScaler()),
        ("clf", LogisticRegression(max_iter=1000, random_state=random_state)),
    ])


def create_model(
    model_name: str,
    *,
    n_estimators: int = 100,
    max_depth: int | None = None,
    learning_rate: float = 0.1,
    random_state: int = 42,
) -> BaseEstimator:
    """依名稱建立（尚未訓練）分類模型。

    參數:
        model_name: :data:`MODEL_NAMES` 之一。
        n_estimators: 集成模型中的基礎學習器數量（對單一決策樹無作用）。
        max_depth: 樹的最大深度，``None`` 表示不限深度。
        learning_rate: AdaBoost / Gradient Boosting 的學習率。
        random_state: 隨機種子。
    """
    name = str(model_name).strip()
    if name == "Decision Tree":
        return DecisionTreeClassifier(max_depth=max_depth, random_state=random_state)
    if name == "Bagging":
        return BaggingClassifier(
            estimator=DecisionTreeClassifier(max_depth=max_depth, random_state=random_state),
            n_estimators=n_estimators, random_state=random_state,
        )
    if name == "Random Forest":
        return RandomForestClassifier(
            n_estimators=n_estimators, max_depth=max_depth,
            random_state=random_state, n_jobs=-1,
        )
    if name == "AdaBoost":
        return AdaBoostClassifier(
            estimator=DecisionTreeClassifier(
                max_depth=1 if max_depth is None else max_depth, random_state=random_state),
            n_estimators=n_estimators, learning_rate=learning_rate, random_state=random_state,
        )
    if name == "Gradient Boosting":
        return GradientBoostingClassifier(
            n_estimators=n_estimators, learning_rate=learning_rate,
            max_depth=3 if max_depth is None else max_depth, random_state=random_state,
        )
    if name == "Voting (Soft)":
        return VotingClassifier(
            estimators=[
                ("logistic", _logistic_pipeline(random_state)),
                ("tree", DecisionTreeClassifier(max_depth=max_depth, random_state=random_state)),
                ("forest", RandomForestClassifier(
                    n_estimators=n_estimators, max_depth=max_depth,
                    random_state=random_state, n_jobs=-1)),
            ],
            voting="soft",
        )
    if name == "Stacking":
        return StackingClassifier(
            estimators=[
                ("logistic", _logistic_pipeline(random_state)),
                ("forest", RandomForestClassifier(
                    n_estimators=n_estimators, max_depth=max_depth,
                    random_state=random_state, n_jobs=-1)),
                ("gradient", GradientBoostingClassifier(
                    n_estimators=n_estimators, learning_rate=learning_rate,
                    max_depth=3 if max_depth is None else max_depth,
                    random_state=random_state)),
            ],
            final_estimator=_logistic_pipeline(random_state),
            cv=3, stack_method="predict_proba",
        )
    raise ValueError(f"不支援的模型：{model_name!r}，請選擇 {MODEL_NAMES} 之一。")


def get_feature_importances(
    model: BaseEstimator,
    feature_names: Sequence[str],
) -> dict[str, float] | None:
    """取得模型特徵重要性；不支援時回傳 ``None``。

    支援直接提供 ``feature_importances_`` 的樹模型，以及 Bagging
    （取各基礎樹平均）。Voting / Stacking 為異質合併，不提供單一重要性。
    """
    direct = getattr(model, "feature_importances_", None)
    if direct is not None:
        return {
            str(name): float(value)
            for name, value in sorted(
                zip(feature_names, np.asarray(direct, dtype=float)),
                key=lambda pair: pair[1], reverse=True,
            )
        }
    # Voting / Stacking 的 estimators_ 為 (名稱, 估計器) 元組，不取平均。
    if isinstance(model, BaggingClassifier):
        importances = [
            np.asarray(getattr(est, "feature_importances_"), dtype=float)
            for est in model.estimators_ if hasattr(est, "feature_importances_")
        ]
        if importances:
            mean_importance = np.mean(importances, axis=0)
            return {
                str(name): float(value)
                for name, value in sorted(
                    zip(feature_names, mean_importance),
                    key=lambda pair: pair[1], reverse=True,
                )
            }
    return None


@dataclass
class EvaluationResult:
    """單一模型的結構化評估結果。"""

    model_name: str
    train_accuracy: float
    test_accuracy: float
    macro_f1: float
    cv_mean: float
    cv_std: float
    confusion_matrix: np.ndarray
    class_names: list[str]
    feature_importances: dict[str, float] | None
    fitted_model: BaseEstimator
    X_train: Any
    X_test: Any
    y_train: np.ndarray
    y_test: np.ndarray


def evaluate_model(
    model_name: str,
    X: Any,
    y: Any,
    *,
    test_size: float = 0.2,
    n_estimators: int = 100,
    max_depth: int | None = None,
    learning_rate: float = 0.1,
    random_state: int = 42,
) -> EvaluationResult:
    """訓練並評估單一模型，回傳結構化結果。

    使用分層切分（stratified split）劃分訓練／測試集，並以 5-fold
    分層交叉驗證估計泛化表現。
    """
    X_array = np.asarray(X, dtype=float)
    y_array = np.asarray(y)
    if X_array.shape[0] != y_array.shape[0]:
        raise ValueError("X 與 y 的樣本數不一致。")
    X_train, X_test, y_train, y_test = train_test_split(
        X_array, y_array, test_size=test_size, random_state=random_state,
        stratify=y_array,
    )
    model = create_model(
        model_name, n_estimators=n_estimators, max_depth=max_depth,
        learning_rate=learning_rate, random_state=random_state,
    )
    model.fit(X_train, y_train)
    feature_names = list(getattr(X, "columns", [])) if hasattr(X, "columns") else [
        f"feature_{index}" for index in range(X_array.shape[1])
    ]
    class_names = [str(value) for value in getattr(model, "classes_", np.unique(y_array))]
    cv_scores = cross_val_score(
        create_model(
            model_name, n_estimators=n_estimators, max_depth=max_depth,
            learning_rate=learning_rate, random_state=random_state,
        ),
        X_array, y_array,
        cv=StratifiedKFold(n_splits=5, shuffle=True, random_state=random_state),
        scoring="accuracy",
    )
    return EvaluationResult(
        model_name=model_name,
        train_accuracy=float(accuracy_score(y_train, model.predict(X_train))),
        test_accuracy=float(accuracy_score(y_test, model.predict(X_test))),
        macro_f1=float(f1_score(y_test, model.predict(X_test), average="macro", zero_division=0)),
        cv_mean=float(np.mean(cv_scores)), cv_std=float(np.std(cv_scores)),
        confusion_matrix=np.asarray(confusion_matrix(y_test, model.predict(X_test))),
        class_names=class_names,
        feature_importances=get_feature_importances(model, feature_names),
        fitted_model=model, X_train=X_train, X_test=X_test,
        y_train=np.asarray(y_train), y_test=np.asarray(y_test),
    )


def evaluate_all_models(
    X: Any,
    y: Any,
    *,
    test_size: float = 0.2,
    n_estimators: int = 100,
    max_depth: int | None = None,
    learning_rate: float = 0.1,
    random_state: int = 42,
) -> dict[str, EvaluationResult]:
    """依 :data:`MODEL_NAMES` 順序評估全部 7 個模型。"""
    return {
        name: evaluate_model(
            name, X, y, test_size=test_size, n_estimators=n_estimators,
            max_depth=max_depth, learning_rate=learning_rate,
            random_state=random_state,
        )
        for name in MODEL_NAMES
    }


def evaluate_all_for_dataset(
    dataset_name: str,
    *,
    test_size: float = 0.2,
    n_estimators: int = 100,
    max_depth: int | None = None,
    learning_rate: float = 0.1,
    random_state: int = 42,
) -> dict[str, EvaluationResult]:
    """載入資料集後評估全部 7 個模型。"""
    bundle = load_dataset(dataset_name)
    return evaluate_all_models(
        bundle.features, bundle.target, test_size=test_size,
        n_estimators=n_estimators, max_depth=max_depth,
        learning_rate=learning_rate, random_state=random_state,
    )


def results_to_dataframe(
    results: Mapping[str, EvaluationResult] | Sequence[EvaluationResult],
) -> pd.DataFrame:
    """將評估結果轉為方便展示的 DataFrame。"""
    values = list(results.values()) if isinstance(results, Mapping) else list(results)
    return pd.DataFrame([
        {
            "模型": result.model_name,
            "Train Accuracy": round(result.train_accuracy, 4),
            "Test Accuracy": round(result.test_accuracy, 4),
            "Macro F1": round(result.macro_f1, 4),
            "CV Mean": round(result.cv_mean, 4),
            "CV Std": round(result.cv_std, 4),
        }
        for result in values
    ])


@dataclass
class BaseLearnerPrediction:
    """單一基礎學習器對某樣本的預測。"""

    name: str
    predicted_class: int
    predicted_class_name: str
    probabilities: np.ndarray


@dataclass
class VotePrediction:
    """集成模型對單一樣本的投票預測結果。"""

    model_name: str
    base_learners: list[BaseLearnerPrediction]
    final_predicted_class: int
    final_predicted_class_name: str
    final_probabilities: np.ndarray
    class_names: list[str]


_BASE_DISPLAY_NAMES: dict[str, str] = {
    "logistic": "邏輯回歸", "tree": "決策樹", "forest": "隨機森林",
    "gradient": "梯度提升", "final_estimator": "Meta-learner（最終估計器）",
}


def _as_2d_sample(sample: Any) -> np.ndarray:
    """將一維樣本轉為形狀 ``(1, n_features)`` 的二維陣列。"""
    array = np.asarray(sample, dtype=float)
    return array.reshape(1, -1) if array.ndim == 1 else array


def _align_probabilities(
    probabilities: np.ndarray,
    source_classes: Sequence[Any],
    target_classes: Sequence[Any],
) -> np.ndarray:
    """將基礎模型機率欄位對齊到完整類別空間（缺失類別補 0）。"""
    aligned = np.zeros(len(target_classes), dtype=float)
    for position, cls in enumerate(source_classes):
        if cls in target_classes:
            aligned[target_classes.index(cls)] = float(probabilities[position])
    total = float(np.sum(aligned))
    return aligned / total if total > 0 else aligned


def _single_prediction(
    name: str,
    estimator: Any,
    sample_2d: np.ndarray,
    full_classes: list[Any],
    class_names: list[str],
) -> BaseLearnerPrediction:
    """計算單一基礎學習器的預測類別與機率。"""
    predicted = int(np.asarray(estimator.predict(sample_2d)).reshape(-1)[0])
    if hasattr(estimator, "predict_proba"):
        raw = np.asarray(estimator.predict_proba(sample_2d), dtype=float).reshape(-1)
        probabilities = _align_probabilities(
            raw, list(getattr(estimator, "classes_", full_classes)), full_classes)
    else:
        probabilities = np.array(
            [1.0 if cls == predicted else 0.0 for cls in full_classes], dtype=float)
    index = full_classes.index(predicted) if predicted in full_classes else predicted
    return BaseLearnerPrediction(
        name=name, predicted_class=predicted,
        predicted_class_name=class_names[index] if index < len(class_names) else str(predicted),
        probabilities=probabilities,
    )


def _base_learners(model: BaseEstimator) -> list[tuple[str, Any]]:
    """展開已訓練集成模型中的基礎學習器（名稱、估計器）。"""
    if isinstance(model, (RandomForestClassifier, BaggingClassifier)):
        return [(f"決策樹 #{i + 1}", est) for i, est in enumerate(model.estimators_)]
    if isinstance(model, AdaBoostClassifier):
        return [(f"弱學習器 #{i + 1}", est) for i, est in enumerate(model.estimators_)]
    if isinstance(model, GradientBoostingClassifier):
        pairs: list[tuple[str, Any]] = []
        for stage, stage_estimators in enumerate(model.estimators_):
            for class_index, est in enumerate(np.atleast_1d(stage_estimators)):
                pairs.append((f"第 {stage + 1} 階段樹（類別 {class_index}）", est))
        return pairs
    if isinstance(model, VotingClassifier):
        return [
            (_BASE_DISPLAY_NAMES.get(key, key), est)
            for key, est in model.named_estimators_.items()
        ]
    if isinstance(model, StackingClassifier):
        pairs = [
            (_BASE_DISPLAY_NAMES.get(key, key), est)
            for key, est in model.named_estimators_.items()
        ]
        pairs.append(("Meta-learner（最終估計器）", model.final_estimator_))
        return pairs
    return [("決策樹", model)]


def predict_single_sample(
    model: BaseEstimator,
    sample: Any,
    class_names: Sequence[str] | None = None,
) -> VotePrediction:
    """對已訓練模型進行單一樣本投票預測。

    參數:
        model: 已訓練的分類模型（基準或集成模型皆可）。
        sample: 一筆樣本（可為一維陣列、Series 或 DataFrame 列）。
        class_names: 類別名稱；未提供時使用模型的 ``classes_``。
    """
    if hasattr(sample, "to_numpy"):
        sample = sample.to_numpy()
    sample_2d = _as_2d_sample(sample)
    full_classes = list(getattr(model, "classes_", np.unique(sample_2d)))
    if class_names is None:
        names = [str(cls) for cls in full_classes]
    else:
        names = [str(value) for value in class_names]
    final_predicted = int(np.asarray(model.predict(sample_2d)).reshape(-1)[0])
    if hasattr(model, "predict_proba"):
        final_probabilities = np.asarray(
            model.predict_proba(sample_2d), dtype=float).reshape(-1)
        final_probabilities = _align_probabilities(
            final_probabilities, full_classes, full_classes)
    else:
        final_probabilities = np.array(
            [1.0 if cls == final_predicted else 0.0 for cls in full_classes], dtype=float)
    index = full_classes.index(final_predicted) if final_predicted in full_classes else final_predicted
    return VotePrediction(
        model_name=str(type(model).__name__),
        base_learners=[
            _single_prediction(name, estimator, sample_2d, full_classes, names)
            for name, estimator in _base_learners(model)
        ],
        final_predicted_class=final_predicted,
        final_predicted_class_name=names[index] if index < len(names) else str(final_predicted),
        final_probabilities=final_probabilities, class_names=names,
    )


def train_and_predict_single_sample(
    model_name: str,
    X: Any,
    y: Any,
    sample: Any,
    class_names: Sequence[str] | None = None,
    *,
    n_estimators: int = 100,
    max_depth: int | None = None,
    learning_rate: float = 0.1,
    random_state: int = 42,
) -> VotePrediction:
    """訓練指定模型後，對單一樣本進行投票預測。"""
    model = create_model(
        model_name, n_estimators=n_estimators, max_depth=max_depth,
        learning_rate=learning_rate, random_state=random_state,
    )
    model.fit(np.asarray(X, dtype=float), np.asarray(y))
    result = predict_single_sample(model, sample, class_names=class_names)
    return VotePrediction(
        model_name=model_name, base_learners=result.base_learners,
        final_predicted_class=result.final_predicted_class,
        final_predicted_class_name=result.final_predicted_class_name,
        final_probabilities=result.final_probabilities, class_names=result.class_names,
    )


@dataclass
class BoundaryData:
    """PCA 二維投影點與兩模型決策邊界網格資料。"""

    model_a_name: str
    model_b_name: str
    train_points: pd.DataFrame
    test_points: pd.DataFrame
    grid: pd.DataFrame
    explained_variance_ratio: np.ndarray
    components: np.ndarray


def compute_pca_2d_decision_boundary(
    X: Any,
    y: Any,
    *,
    model_a_name: str = "Decision Tree",
    model_b_name: str = "Random Forest",
    test_size: float = 0.2,
    n_estimators: int = 100,
    max_depth: int | None = None,
    learning_rate: float = 0.1,
    random_state: int = 42,
    grid_resolution: int = 40,
    class_names: Sequence[str] | None = None,
) -> BoundaryData:
    """計算 PCA 2D 投影點與兩模型決策邊界網格。

    在訓練集上擬合 PCA 與兩模型，再將投影平面上的網格點反轉回原始
    特徵空間逐點預測，得到可直接繪圖的邊界資料。
    """
    X_array = np.asarray(X, dtype=float)
    y_array = np.asarray(y)
    X_train, X_test, y_train, y_test = train_test_split(
        X_array, y_array, test_size=test_size, random_state=random_state,
        stratify=y_array,
    )
    pca = PCA(n_components=2, random_state=random_state).fit(X_train)
    train_2d = pca.transform(X_train)
    test_2d = pca.transform(X_test)
    if class_names is None:
        names = [str(value) for value in np.unique(y_array)]
    else:
        names = [str(value) for value in class_names]

    def _label(value: Any) -> str:
        return names[int(value)] if int(value) < len(names) else str(value)

    train_points = pd.DataFrame({
        "pc1": train_2d[:, 0], "pc2": train_2d[:, 1],
        "target": y_train, "class_name": [_label(v) for v in y_train],
        "split": "train",
    })
    test_points = pd.DataFrame({
        "pc1": test_2d[:, 0], "pc2": test_2d[:, 1],
        "target": y_test, "class_name": [_label(v) for v in y_test],
        "split": "test",
    })
    model_a = create_model(
        model_a_name, n_estimators=n_estimators, max_depth=max_depth,
        learning_rate=learning_rate, random_state=random_state).fit(X_train, y_train)
    model_b = create_model(
        model_b_name, n_estimators=n_estimators, max_depth=max_depth,
        learning_rate=learning_rate, random_state=random_state).fit(X_train, y_train)
    padding = np.array([
        0.05 * (train_2d[:, 0].max() - train_2d[:, 0].min() + 1e-9),
        0.05 * (train_2d[:, 1].max() - train_2d[:, 1].min() + 1e-9),
    ])
    axis1 = np.linspace(train_2d[:, 0].min() - padding[0], train_2d[:, 0].max() + padding[0], grid_resolution)
    axis2 = np.linspace(train_2d[:, 1].min() - padding[1], train_2d[:, 1].max() + padding[1], grid_resolution)
    mesh1, mesh2 = np.meshgrid(axis1, axis2)
    grid_2d = np.column_stack([mesh1.ravel(), mesh2.ravel()])
    grid_original = pca.inverse_transform(grid_2d)
    grid = pd.DataFrame({
        "pc1": grid_2d[:, 0], "pc2": grid_2d[:, 1],
        "pred_a": np.asarray(model_a.predict(grid_original)),
        "pred_b": np.asarray(model_b.predict(grid_original)),
    })
    return BoundaryData(
        model_a_name=model_a_name, model_b_name=model_b_name,
        train_points=train_points, test_points=test_points, grid=grid,
        explained_variance_ratio=np.asarray(pca.explained_variance_ratio_, dtype=float),
        components=np.asarray(pca.components_, dtype=float),
    )


def crowd_wisdom_accuracy(p: float, n: int) -> float:
    """計算多數決準確率（Condorcet 陪審團定理）。

    假設 ``n`` 個分類器相互獨立、各自準確率皆為 ``p``，多數決正確
    當且僅當正確票數嚴格大於半數，以二項分布（``math.comb``）求和。

    參數:
        p: 單一分類器的準確率，必須介於 0 與 1 之間。
        n: 分類器數量，必須為正整數。
    """
    if isinstance(n, bool) or int(n) != n or int(n) <= 0:
        raise ValueError("n 必須為正整數。")
    if not 0.0 <= float(p) <= 1.0:
        raise ValueError("p 必須介於 0 與 1 之間。")
    count = int(n)
    threshold = count // 2 + 1
    return float(sum(
        math.comb(count, k) * (float(p) ** k) * ((1.0 - float(p)) ** (count - k))
        for k in range(threshold, count + 1)
    ))


def majority_vote_accuracy(p: float, n: int) -> float:
    """``crowd_wisdom_accuracy`` 的別名。"""
    return crowd_wisdom_accuracy(p, n)


def crowd_wisdom_curve(p: float, max_n: int, *, step: int = 1) -> pd.DataFrame:
    """回傳不同分類器數量 ``n`` 的多數決準確率曲線資料。"""
    if int(step) <= 0:
        raise ValueError("step 必須為正整數。")
    rows = [
        {"n": n, "accuracy": crowd_wisdom_accuracy(p, n)}
        for n in range(1, int(max_n) + 1, int(step))
    ]
    return pd.DataFrame(rows)


def compute_crowd_wisdom_curve(p: float, max_n: int, *, step: int = 1) -> pd.DataFrame:
    """``crowd_wisdom_curve`` 的別名。"""
    return crowd_wisdom_curve(p, max_n, step=step)
