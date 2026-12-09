from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error


DATA_PATH = Path("data/telemetry_raw.csv")
MODEL_PATH = Path("models/temperature_forecast.joblib")
METRICS_PATH = Path("reports/temperature_forecast_metrics.csv")
PREDICTIONS_PATH = Path("reports/temperature_forecast_test.csv")

SENSOR_ID = "SIG_TMP_05"
HORIZON = 1
THRESHOLD = 90.0

FEATURES = [
    "temp_now",
    "lag_1",
    "lag_2",
    "lag_3",
    "mean_3",
    "mean_5",
    "std_5",
    "slope_3",
]


def prepare_session(data):
    data = data.copy()
    data["timestamp_utc"] = pd.to_datetime(
        data["timestamp_utc"], utc=True
    )
    data["value"] = pd.to_numeric(data["value"], errors="coerce")
    data = data.dropna(subset=["timestamp_utc", "value"])

    series = (
        data.set_index("timestamp_utc")["value"]
        .sort_index()
        .resample("10s")
        .mean()
    )

    frame = pd.DataFrame(index=series.index)
    frame["temp_now"] = series
    frame["lag_1"] = series.shift(1)
    frame["lag_2"] = series.shift(2)
    frame["lag_3"] = series.shift(3)
    frame["mean_3"] = series.rolling(3).mean()
    frame["mean_5"] = series.rolling(5).mean()
    frame["std_5"] = series.rolling(5).std()
    frame["slope_3"] = (series - series.shift(3)) / 3

    # Наступне вимірювання приблизно через 10 секунд.
    frame["target"] = series.shift(-HORIZON)
    frame["timestamp_utc"] = frame.index

    return frame.dropna(subset=FEATURES + ["target"])


def main():
    data = pd.read_csv(DATA_PATH)

    temperature = data[data["sensor_id"] == SENSOR_ID].copy()

    if temperature.empty:
        raise ValueError(f"Датчик {SENSOR_ID} не знайдено")

    sessions = {}
    for session_id, group in temperature.groupby("session_id"):
        prepared = prepare_session(group)
        if len(prepared) > 10:
            sessions[int(session_id)] = prepared

    print("Підготовлені вікна:")
    for session_id, frame in sessions.items():
        print(f"  Сесія {session_id}: {len(frame)}")

    if 2 not in sessions or 3 not in sessions:
        raise ValueError("Очікуються сесії 2 та 3")

    train_data = pd.concat(
        [sessions[2]]
    ).reset_index(drop=True).sort_values("timestamp_utc")

    test_data = sessions[3]

    # Останні 20% навчальних даних використовуємо
    # для оцінки похибки прогнозного інтервалу.
    split = int(len(train_data) * 0.8)
    fit_data = train_data.iloc[:split]
    calibration_data = train_data.iloc[split:]

    model = RandomForestRegressor(
        n_estimators=200,
        max_depth=8,
        min_samples_leaf=3,
        random_state=42,
        n_jobs=-1,
    )

    model.fit(fit_data[FEATURES], fit_data["target"])

    calibration_predictions = model.predict(
        calibration_data[FEATURES]
    )
    calibration_errors = np.abs(
        calibration_data["target"].to_numpy()
        - calibration_predictions
    )

    # Емпіричний 90% прогнозний інтервал.
    interval_error = float(
        np.quantile(calibration_errors, 0.90)
    )

    predictions = model.predict(test_data[FEATURES])
    actual = test_data["target"].to_numpy()

    mae = mean_absolute_error(actual, predictions)
    rmse = np.sqrt(mean_squared_error(actual, predictions))

    result = pd.DataFrame({
        "timestamp_utc": test_data["timestamp_utc"].astype(str),
        "actual_temperature": actual,
        "predicted_temperature": predictions,
        "lower_90": predictions - interval_error,
        "upper_90": predictions + interval_error,
    })

    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    METRICS_PATH.parent.mkdir(parents=True, exist_ok=True)

    joblib.dump({
        "model": model,
        "feature_columns": FEATURES,
        "horizon_seconds": HORIZON * 10,
        "interval_error": interval_error,
        "threshold_c": THRESHOLD,
        "sensor_id": SENSOR_ID,
    }, MODEL_PATH)

    result.to_csv(PREDICTIONS_PATH, index=False)

    metrics = pd.DataFrame([{
        "model": "Random Forest Regressor",
        "sensor": SENSOR_ID,
        "horizon_seconds": HORIZON * 10,
        "train_sessions": "2",
        "test_session": 3,
        "MAE": mae,
        "RMSE": rmse,
        "interval_error_90": interval_error,
        "threshold_c": THRESHOLD,
    }])
    metrics.to_csv(METRICS_PATH, index=False)

    print("\n===== РЕЗУЛЬТАТИ =====")
    print(f"MAE: {mae:.4f} °C")
    print(f"RMSE: {rmse:.4f} °C")
    print(f"90% інтервал: ±{interval_error:.4f} °C")
    print(f"Поріг: {THRESHOLD} °C")
    print(f"Модель: {MODEL_PATH}")
    print(f"Метрики: {METRICS_PATH}")
    print(f"Прогнози: {PREDICTIONS_PATH}")


if __name__ == "__main__":
    main()
