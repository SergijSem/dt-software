from pathlib import Path

import joblib
import pandas as pd


PROJECT_DIR = Path(__file__).resolve().parent.parent

MODEL_FILE = PROJECT_DIR / "models" / "isolation_forest_pipeline.joblib"
EVALUATION_FILE = PROJECT_DIR / "data" / "ml_evaluation_features.csv"


def main():
    # Завантажуємо збережену модель.
    pipeline = joblib.load(MODEL_FILE)

    # Завантажуємо перевірочні ознаки.
    evaluation = pd.read_csv(EVALUATION_FILE)

    # Відокремлюємо ознаки від службових колонок і міток.
    metadata_columns = {
        "timestamp_utc",
        "session_id",
        "is_anomaly",
        "scenario_id",
        "prediction",
        "anomaly_score",
        "source",
        "anomaly_type",
        "sensor_id",
        "name",
        "field",
        "unit",
        "original_value",
    }

    feature_columns = [
        column
        for column in evaluation.columns
        if column not in metadata_columns
    ]

    X = evaluation[feature_columns].apply(
        pd.to_numeric,
        errors="coerce",
    )

    if X.isna().any().any():
        raise ValueError("У перевірочних ознаках є пропущені значення.")

    print("ОЧІКУВАНА КІЛЬКІСТЬ ОЗНАК:", pipeline.n_features_in_)
    print("ФАКТИЧНА КІЛЬКІСТЬ ОЗНАК:", X.shape[1])
    print("\nКОЛОНКИ ПЕРЕВІРОЧНОГО НАБОРУ:")
    print(evaluation.columns.tolist())
    print("\nВИБРАНІ ОЗНАКИ:")
    print(feature_columns)

    if X.shape[1] != pipeline.n_features_in_:
        raise ValueError("Кількість ознак не відповідає навченій моделі.")

    # Повторно виконуємо прогнозування.
    predictions = pipeline.predict(X)

    print("ПЕРЕВІРКУ ЗБЕРЕЖЕНОЇ МОДЕЛІ ЗАВЕРШЕНО")
    print(f"Модель завантажено: {MODEL_FILE.name}")
    print(f"Кількість ознак: {X.shape[1]}")
    print(f"Кількість перевірених вікон: {len(X)}")

    print("\nРЕЗУЛЬТАТИ ПРОГНОЗУВАННЯ:")
    print(f"Нормальних вікон: {(predictions == 1).sum()}")
    print(f"Аномальних вікон: {(predictions == -1).sum()}")


if __name__ == "__main__":
    main()