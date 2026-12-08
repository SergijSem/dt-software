import pandas as pd

df = pd.read_csv("data/telemetry_raw.csv")
df["timestamp_utc"] = pd.to_datetime(df["timestamp_utc"], utc=True)
df["value"] = pd.to_numeric(df["value"], errors="coerce")

sensors = [
    "SIG_VEL_01", "SIG_RPM_02", "SIG_TMP_05",
    "SIG_CUR_03", "SIG_VOL_04", "SIG_SOC_06"
]

df = df[df["sensor_id"].isin(sensors) & (df["field"] == "value")]

results = []

for session_id, part in df.groupby("session_id"):
    wide = part.pivot_table(
        index="timestamp_utc",
        columns="sensor_id",
        values="value",
        aggfunc="mean"
    ).reindex(columns=sensors).sort_index()

    wide = wide.resample("1s").mean()
    wide = wide.interpolate(method="time", limit=15, limit_area="inside")

    for sensor in sensors:
        for lag in [1, 5, 10, 30]:
            results.append({
                "session_id": session_id,
                "sensor_id": sensor,
                "lag_seconds": lag,
                "autocorrelation": wide[sensor].autocorr(lag=lag)
            })

result = pd.DataFrame(results)
result.to_csv("reports/telemetry_autocorrelation.csv", index=False)

print(result.to_string(index=False))
print("\nФайл reports/telemetry_autocorrelation.csv створено.")
