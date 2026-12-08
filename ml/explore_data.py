from pathlib import Path

import pandas as pd
import matplotlib.pyplot as plt
from sklearn.preprocessing import StandardScaler

# Шляхи до файлів
DATA = Path("data/telemetry_raw.csv")
REPORTS = Path("reports")
REPORTS.mkdir(exist_ok=True)

# Числові сигнали електроскутера
SENSORS = [
    "SIG_VEL_01",
    "SIG_RPM_02",
    "SIG_TMP_05",
    "SIG_CUR_03",
    "SIG_VOL_04",
    "SIG_SOC_06",
]

# --------------------------------------------------
# 1. Завантаження та підготовка початкових даних
# --------------------------------------------------

df = pd.read_csv(DATA)

df["timestamp_utc"] = pd.to_datetime(
    df["timestamp_utc"], utc=True, errors="coerce"
)
df["value"] = pd.to_numeric(df["value"], errors="coerce")

df = df[
    df["sensor_id"].isin(SENSORS)
    & df["field"].eq("value")
].dropna(subset=["timestamp_utc", "value", "session_id"])

print("Початкові числові записи:", len(df))
print("Кількість сеансів:", df["session_id"].nunique())

# --------------------------------------------------
# 2. Статистичний аналіз
# --------------------------------------------------

stats = (
    df.groupby("sensor_id")["value"]
    .agg(["count", "mean", "std", "min", "median", "max"])
    .round(3)
)

stats.to_csv(REPORTS / "telemetry_statistics.csv")
print("\nСтатистичні характеристики:")
print(stats)

# --------------------------------------------------
# 3. Розподіли значень
# --------------------------------------------------

fig, axes = plt.subplots(3, 2, figsize=(12, 10))
axes = axes.flatten()

for ax, sensor in zip(axes, SENSORS):
    values = df.loc[df["sensor_id"] == sensor, "value"]
    ax.hist(values, bins=25, edgecolor="black")
    ax.set_title(sensor)
    ax.set_xlabel("Значення")
    ax.set_ylabel("Кількість")

fig.suptitle("Розподіли значень числових сигналів")
fig.tight_layout()
fig.savefig(REPORTS / "telemetry_distributions.png", dpi=150)
plt.close(fig)

# --------------------------------------------------
# 4. Формування часових рядів із кроком 1 секунда
#    Кожен сеанс обробляється окремо
# --------------------------------------------------

sessions = []

for session_id, part in df.groupby("session_id"):
    wide = part.pivot_table(
        index="timestamp_utc",
        columns="sensor_id",
        values="value",
        aggfunc="mean",
    )

    wide = wide.reindex(columns=SENSORS)
    wide = wide.sort_index().resample("1s").mean()

    # Заповнюємо лише короткі внутрішні проміжки,
    # не екстраполюючи значення на початку та в кінці сеансу.
    wide = wide.interpolate(
        method="time",
        limit=15,
        limit_area="inside",
    )

    wide["session_id"] = session_id
    sessions.append(wide)

if not sessions:
    raise RuntimeError("Не вдалося сформувати часові ряди.")

# --------------------------------------------------
# 5. Кореляційний аналіз
# --------------------------------------------------

aligned = pd.concat(sessions)
correlations = aligned[SENSORS].corr().round(3)

correlations.to_csv(REPORTS / "telemetry_correlation.csv")

fig, ax = plt.subplots(figsize=(9, 7))
image = ax.imshow(correlations, cmap="coolwarm", vmin=-1, vmax=1)

ax.set_xticks(range(len(SENSORS)))
ax.set_yticks(range(len(SENSORS)))
ax.set_xticklabels(SENSORS, rotation=45, ha="right")
ax.set_yticklabels(SENSORS)

for i in range(len(SENSORS)):
    for j in range(len(SENSORS)):
        value = correlations.iloc[i, j]
        label = f"{value:.2f}" if pd.notna(value) else "—"
        ax.text(j, i, label, ha="center", va="center")

ax.set_title("Кореляція між числовими сигналами")
fig.colorbar(image, ax=ax, label="Коефіцієнт кореляції")
fig.tight_layout()
fig.savefig(REPORTS / "telemetry_correlation.png", dpi=150)
plt.close(fig)

# --------------------------------------------------
# 6. Часова динаміка сигналів
# --------------------------------------------------

fig, axes = plt.subplots(3, 2, figsize=(13, 10))
axes = axes.flatten()

for ax, sensor in zip(axes, SENSORS):
    for session in sessions:
        ax.plot(
            session.index,
            session[sensor],
            linewidth=0.8,
            label=str(session["session_id"].iloc[0]),
        )

    ax.set_title(sensor)
    ax.set_xlabel("Час")
    ax.set_ylabel("Значення")
    ax.tick_params(axis="x", rotation=25)

axes[0].legend(title="Сеанс", fontsize=8)
fig.suptitle("Часова динаміка телеметричних сигналів")
fig.tight_layout()
fig.savefig(REPORTS / "telemetry_timeseries.png", dpi=150)
plt.close(fig)

# --------------------------------------------------
# 7. Формування ковзних вікон та агрегованих ознак
# --------------------------------------------------

feature_frames = []

for session_id, wide in zip(
    [s["session_id"].iloc[0] for s in sessions],
    sessions,
):
    data = wide[SENSORS].copy()
    features = pd.DataFrame(index=data.index)

    for sensor in SENSORS:
        series = data[sensor]

        features[f"{sensor}_mean_10s"] = (
            series.rolling(10, min_periods=3).mean()
        )
        features[f"{sensor}_std_10s"] = (
            series.rolling(10, min_periods=3).std()
        )
        features[f"{sensor}_min_10s"] = (
            series.rolling(10, min_periods=3).min()
        )
        features[f"{sensor}_max_10s"] = (
            series.rolling(10, min_periods=3).max()
        )
        features[f"{sensor}_diff"] = series.diff()

    features["session_id"] = session_id
    features["timestamp_utc"] = features.index
    feature_frames.append(features)

features_df = pd.concat(feature_frames, ignore_index=True)
features_df = features_df.dropna()

# Зберігаємо ознаки до нормалізації
features_df.to_csv(
    "data/telemetry_features.csv",
    index=False,
)

# --------------------------------------------------
# 8. Нормалізація ознак
# --------------------------------------------------

metadata = features_df[["timestamp_utc", "session_id"]].copy()

feature_columns = [
    column for column in features_df.columns
    if column not in ("timestamp_utc", "session_id")
]

scaler = StandardScaler()
scaled_values = scaler.fit_transform(features_df[feature_columns])

scaled_df = pd.DataFrame(
    scaled_values,
    columns=feature_columns,
)

scaled_df.insert(0, "session_id", metadata["session_id"].values)
scaled_df.insert(0, "timestamp_utc", metadata["timestamp_utc"].values)

scaled_df.to_csv(
    "data/telemetry_features_scaled.csv",
    index=False,
)

# --------------------------------------------------
# 9. Підсумок
# --------------------------------------------------

print("\nАналіз завершено.")
print("Кількість сформованих вікон:", len(features_df))
print("Кількість ознак:", len(feature_columns))
print("\nСтворені файли:")
print("- reports/telemetry_statistics.csv")
print("- reports/telemetry_distributions.png")
print("- reports/telemetry_correlation.csv")
print("- reports/telemetry_correlation.png")
print("- reports/telemetry_timeseries.png")
print("- data/telemetry_features.csv")
print("- data/telemetry_features_scaled.csv")
