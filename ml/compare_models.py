from pathlib import Path

import joblib
import pandas as pd

from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import OneClassSVM
from sklearn.metrics import (
    precision_score,
    recall_score,
    f1_score,
    confusion_matrix
)


PROJECT_DIR = Path(__file__).resolve().parent.parent

TRAIN_FILE = PROJECT_DIR / "data" / "ml_training_features.csv"
EVAL_FILE = PROJECT_DIR / "data" / "ml_evaluation_features.csv"

IF_MODEL_FILE = PROJECT_DIR / "models" / "isolation_forest_pipeline.joblib"
SVM_MODEL_FILE = PROJECT_DIR / "models" / "one_class_svm_pipeline.joblib"

REPORT_FILE = PROJECT_DIR / "reports" / "model_comparison.csv"


def main():
    # Завантаження навчальної та перевірочної вибірок
    train_df = pd.read_csv(TRAIN_FILE)
    eval_df = pd.read_csv(EVAL_FILE)

    # Колонки, які не використовуються як ознаки моделі
    metadata_columns = {
        "timestamp_utc",
        "session_id",
        "is_anomaly",
        "scenario_id",
        "anomaly_score",
        "prediction"
    }

    feature_columns = [
        column for column in train_df.columns
        if column not in metadata_columns
    ]

    if len(feature_columns) != 30:
        raise ValueError(
            f"Очікувалося 30 ознак, отримано {len(feature_columns)}"
        )

    if not set(feature_columns).issubset(eval_df.columns):
        raise ValueError("У перевірочній вибірці відсутні деякі ознаки")

    X_train = train_df[feature_columns].astype(float)
    X_eval = eval_df[feature_columns].astype(float)

    y_true = eval_df["is_anomaly"].astype(int)

    if X_train.isna().any().any() or X_eval.isna().any().any():
        raise ValueError("У даних виявлено пропущені значення")

    print("НАБОРИ ДАНИХ")
    print(f"Навчальних вікон: {len(X_train)}")
    print(f"Перевірочних вікон: {len(X_eval)}")
    print(f"Кількість ознак: {len(feature_columns)}")
    print(f"Нормальних вікон: {(y_true == 0).sum()}")
    print(f"Аномальних вікон: {(y_true == 1).sum()}")

    # Завантаження раніше навченої моделі Isolation Forest
    if_model = joblib.load(IF_MODEL_FILE)

    # Навчання другої моделі One-Class SVM
    svm_model = Pipeline([
        ("scaler", StandardScaler()),
        ("model", OneClassSVM(
            kernel="rbf",
            nu=0.02,
            gamma="scale"
        ))
    ])

    svm_model.fit(X_train)

    # Збереження другої моделі
    joblib.dump(svm_model, SVM_MODEL_FILE)

    # Перетворення прогнозів: -1 — аномалія, 1 — норма
    if_predictions = (if_model.predict(X_eval) == -1).astype(int)
    svm_predictions = (svm_model.predict(X_eval) == -1).astype(int)

    models = {
        "Isolation Forest": if_predictions,
        "One-Class SVM": svm_predictions
    }

    results = []

    for model_name, predictions in models.items():
        precision = precision_score(
            y_true, predictions, zero_division=0
        )
        recall = recall_score(
            y_true, predictions, zero_division=0
        )
        f1 = f1_score(
            y_true, predictions, zero_division=0
        )

        tn, fp, fn, tp = confusion_matrix(
            y_true, predictions, labels=[0, 1]
        ).ravel()

        results.append({
            "model": model_name,
            "precision": precision,
            "recall": recall,
            "f1_score": f1,
            "TN": tn,
            "FP": fp,
            "FN": fn,
            "TP": tp
        })

    results_df = pd.DataFrame(results)

    REPORT_FILE.parent.mkdir(parents=True, exist_ok=True)
    results_df.to_csv(REPORT_FILE, index=False, float_format="%.6f")

    print("\nПОРІВНЯННЯ МОДЕЛЕЙ")
    print(results_df.to_string(index=False))

    best_model = results_df.loc[
        results_df["f1_score"].idxmax()
    ]

    print("\nКРАЩА МОДЕЛЬ ЗА F1-SCORE:")
    print(best_model["model"])
    print(f"F1-score: {best_model['f1_score']:.4f}")

    print("\nЗБЕРЕЖЕНО:")
    print(REPORT_FILE.relative_to(PROJECT_DIR))
    print(SVM_MODEL_FILE.relative_to(PROJECT_DIR))


if __name__ == "__main__":
    main()
