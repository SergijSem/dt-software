from pathlib import Path

import pandas as pd
import matplotlib.pyplot as plt

DATA = Path("data/telemetry_raw.csv")
REPORTS = Path("reports")
REPORTS.mkdir(exist_ok=True)

SENSORS = [
    "SIG_VEL_01",
    "SIG_RPM_02",
    "SIG_TMP_05",
    "SIG_CUR_03",
    "SIG_VOL_04",
    "SIG_SOC_06",
]

# Завантаження телеметрії
df = pd.read_csv(DATA)

df["timestamp_utc"] = pd.to_datetime(
    df["timestamp_utc"], utc=True, errors="coerce"
)
df["value"] = pd.to_numeric(df["value"], errors="coerce")

df = df[
    df["sensor_id"].isin(SENSORS)
    & df["field"].eq("value")
].dropna(subset=["timestamp_utc", "value", "session_id"])

# Формування часових рядів окремо для кожного сеансу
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

    wide = wide.interpolate(
        method="time",
        limit=15,
        limit_area="inside",
    )

    wide["session_id"] = session_id
    sessions.append(wide)

if len(sessions) < 3:
    raise RuntimeError(
        f"Очікувалося 3 сеанси телеметрії, отримано {len(sessions)}."
    )

# Використовуємо тільки другий і третій сеанси
selected_sessions = sessions[1:3]

# Побудова графіка
fig, axes = plt.subplots(3, 2, figsize=(13, 10))
axes = axes.flatten()

for ax, sensor in zip(axes, SENSORS):
    for session in selected_sessions:
        session_id = session["session_id"].iloc[0]

        ax.plot(
            session.index,
            session[sensor],
            linewidth=0.8,
            label=f"Сеанс {session_id}",
        )

    ax.set_title(sensor)
    ax.set_xlabel("Час")
    ax.set_ylabel("Значення")
    ax.tick_params(axis="x", rotation=25)

axes[0].legend(title="Сеанси", fontsize=8)

fig.suptitle(
    "Часова динаміка телеметричних сигналів (2-й і 3-й сеанси)"
)
fig.tight_layout()

output = REPORTS / "telemetry_timeseries_2_sessions.png"
fig.savefig(output, dpi=150)
plt.close(fig)

print("Графік успішно створено:", output)
print("Використано сеансів:", len(selected_sessions))
