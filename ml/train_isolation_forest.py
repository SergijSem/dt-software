"""
КП6. Крок 3. Навчання Isolation Forest для виявлення аномалій.

Навчання:
    Нормальні дані сеансів 1 і 2.

Перевірка:
    Нормальні дані сеансу 3 та 18 синтетичних сценаріїв.

Вхід:
    data/telemetry_raw.csv
    data/telemetry_labeled.csv

Вихід:
    models/isolation_forest_pipeline.joblib
    data/ml_training_features.csv
    data/ml_evaluation_features.csv
    reports/isolation_forest_scores.csv
"""

from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from sklearn.ensemble import IsolationForest
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


PROJECT_DIR = Path(__file__).resolve().parent.parent

RAW_FILE = PROJECT_DIR / "data" / "telemetry_raw.csv"
LABELED_FILE = PROJECT_DIR / "data" / "telemetry_labeled.csv"

MODEL_DIR = PROJECT_DIR / "models"
DATA_DIR = PROJECT_DIR / "data"
REPORT_DIR = PROJECT_DIR / "reports"

MODEL_FILE = MODEL_DIR / "isolation_forest_pipeline.joblib"
TRAIN_FILE = DATA_DIR / "ml_training_features.csv"
EVALUATION_FILE = DATA_DIR / "ml_evaluation_features.csv"
SCORES_FILE = REPORT_DIR / "isolation_forest_scores.csv"


SENSORS = [
    "SIG_VEL_01",
    "SIG_RPM_02",
    "SIG_TMP_05",
    "SIG_CUR_03",
    "SIG_VOL_04",
    "SIG_SOC_06",
]


def load_data():
    """Завантаження та первинна обробка телеметрії."""

    raw = pd.read_csv(RAW_FILE)
    labeled = pd.read_csv(LABELED_FILE)

    raw["timestamp_utc"] = pd.to_datetime(
        raw["timestamp_utc"], utc=True
    )
    labeled["timestamp_utc"] = pd.to_datetime(
        labeled["timestamp_utc"], utc=True
    )

    raw["session_id"] = pd.to_numeric(
        raw["session_id"], errors="coerce"
    )
    raw["value"] = pd.to_numeric(
        raw["value"], errors="coerce"
    )

    labeled["session_id"] = pd.to_numeric(
        labeled["session_id"], errors="coerce"
    )
    labeled["value"] = pd.to_numeric(
        labeled["value"], errors="coerce"
    )

    raw = raw[
        (raw["field"] == "value")
        & (raw["sensor_id"].isin(SENSORS))
    ].dropna(subset=["timestamp_utc", "value", "session_id"])

    labeled = labeled[
        (labeled["source"] == "synthetic")
        & (labeled["sensor_id"].isin(SENSORS))
    ].dropna(subset=["timestamp_utc", "value", "scenario_id"])

    return raw, labeled


def make_session_frame(rows):
    """
    Формування часової таблиці:
    рядки — секунди, стовпці — датчики.
    """

    pivot = rows.pivot_table(
        index="timestamp_utc",
        columns="sensor_id",
        values="value",
        aggfunc="mean",
    )

    pivot = pivot.sort_index().resample("1s").mean()

    pivot = pivot.reindex(columns=SENSORS)

    pivot = pivot.interpolate(
        method="time",
        limit=15,
        limit_area="inside",
    )

    return pivot


def make_features(frame):
    """Обчислення 30 ознак на основі 10-секундних вікон."""

    rolling = frame.rolling(
        window=10,
        min_periods=10,
    )

    features = pd.DataFrame(index=frame.index)

    for sensor in SENSORS:
        features[f"{sensor}_mean_10s"] = rolling[sensor].mean()
        features[f"{sensor}_std_10s"] = rolling[sensor].std()
        features[f"{sensor}_min_10s"] = rolling[sensor].min()
        features[f"{sensor}_max_10s"] = rolling[sensor].max()
        features[f"{sensor}_diff"] = frame[sensor].diff()

    return features.dropna()


def make_labels(feature_index, anomaly_times):
    """
    Позначає вікна, у яких присутні синтетичні аномальні вимірювання.
    """

    flags = pd.Series(0, index=feature_index)

    for timestamp in anomaly_times:
        if timestamp in flags.index:
            flags.loc[timestamp] = 1

    # Ознака охоплює попередні 10 секунд.
    return (
        flags.rolling(window=10, min_periods=1)
        .max()
        .astype(int)
    )


def main():
    for path in (RAW_FILE, LABELED_FILE):
        if not path.exists():
            raise FileNotFoundError(f"Не знайдено файл: {path}")

    MODEL_DIR.mkdir(exist_ok=True)
    DATA_DIR.mkdir(exist_ok=True)
    REPORT_DIR.mkdir(exist_ok=True)

    raw, synthetic = load_data()

    print("Реальних числових записів:", len(raw))
    print("Синтетичних записів:", len(synthetic))

    # Формуємо базові часові послідовності.
    sessions = {}

    for session_id in sorted(raw["session_id"].unique()):
        session_rows = raw[raw["session_id"] == session_id]
        sessions[int(session_id)] = make_session_frame(session_rows)

    # Навчальні ознаки: нормальні дані сеансів 1 і 2.
    training_parts = []

    for session_id in (1, 2):
        if session_id not in sessions:
            raise ValueError(f"Не знайдено сеанс {session_id}")

        features = make_features(sessions[session_id])

        features["session_id"] = session_id
        features["timestamp_utc"] = features.index

        training_parts.append(features)

    training = pd.concat(training_parts, ignore_index=True)

    feature_columns = [
        column
        for column in training.columns
        if column not in ("session_id", "timestamp_utc")
    ]

    X_train = training[feature_columns].astype(float)

    if len(X_train) < 20:
        raise ValueError(
            "Недостатньо навчальних вікон. Перевірте телеметрію."
        )

    # Масштабування та Isolation Forest в одному Pipeline.
    pipeline = Pipeline([
        ("scaler", StandardScaler()),
        (
            "model",
            IsolationForest(
                n_estimators=200,
                contamination=0.02,
                random_state=42,
                n_jobs=-1,
            ),
        ),
    ])

    pipeline.fit(X_train)

    # Зберігаємо навчальні ознаки.
    training.to_csv(TRAIN_FILE, index=False)

    # Нормальна перевірка: третій сеанс.
    evaluation_parts = []

    if 3 in sessions:
        normal_features = make_features(sessions[3])

        normal_features["is_anomaly"] = 0
        normal_features["scenario_id"] = "normal_session_3"
        normal_features["session_id"] = 3
        normal_features["timestamp_utc"] = normal_features.index

        evaluation_parts.append(normal_features)

    # Перевірка окремих синтетичних сценаріїв.
    base_session = sessions[2]

    for scenario_id in sorted(synthetic["scenario_id"].unique()):
        scenario_rows = synthetic[
            synthetic["scenario_id"] == scenario_id
        ].copy()

        scenario_frame = base_session.copy()
        anomaly_times = []

        sensor_id = scenario_rows["sensor_id"].iloc[0]

        for row in scenario_rows.itertuples():
            timestamp = row.timestamp_utc.floor("s")

            if timestamp in scenario_frame.index:
                scenario_frame.loc[timestamp, sensor_id] = row.value
                anomaly_times.append(timestamp)

        scenario_features = make_features(scenario_frame)

        scenario_features["is_anomaly"] = make_labels(
            scenario_features.index,
            anomaly_times,
        )

        scenario_features["scenario_id"] = scenario_id
        scenario_features["session_id"] = 2
        scenario_features["timestamp_utc"] = scenario_features.index

        evaluation_parts.append(scenario_features)

    if not evaluation_parts:
        raise ValueError("Не сформовано перевірочний набір.")

    evaluation = pd.concat(evaluation_parts, ignore_index=True)

    X_evaluation = evaluation[feature_columns].astype(float)

    # Отримуємо оцінку аномальності та прогноз моделі.
    evaluation["anomaly_score"] = -pipeline.decision_function(
        X_evaluation
    )

    evaluation["prediction"] = (
        pipeline.predict(X_evaluation) == -1
    ).astype(int)

    # Зберігаємо модель та результати.
    joblib.dump(pipeline, MODEL_FILE)

    evaluation.to_csv(EVALUATION_FILE, index=False)

    evaluation[
        [
            "timestamp_utc",
            "session_id",
            "scenario_id",
            "is_anomaly",
            "anomaly_score",
            "prediction",
        ]
    ].to_csv(SCORES_FILE, index=False)

    print("\nНАВЧАННЯ ЗАВЕРШЕНО")
    print("Кількість ознак:", len(feature_columns))
    print("Навчальних вікон:", len(training))
    print("Перевірочних вікон:", len(evaluation))
    print(
        "Нормальних вікон у перевірці:",
        int((evaluation["is_anomaly"] == 0).sum()),
    )
    print(
        "Аномальних вікон у перевірці:",
        int((evaluation["is_anomaly"] == 1).sum()),
    )

    print("\nПРОГНОЗИ МОДЕЛІ:")
    print(
        evaluation["prediction"]
        .value_counts()
        .rename(index={0: "Норма", 1: "Аномалія"})
        .to_string()
    )

    print("\nЗБЕРЕЖЕНО:")
    print(MODEL_FILE.relative_to(PROJECT_DIR))
    print(TRAIN_FILE.relative_to(PROJECT_DIR))
    print(EVALUATION_FILE.relative_to(PROJECT_DIR))
    print(SCORES_FILE.relative_to(PROJECT_DIR))


if __name__ == "__main__":
    main()
