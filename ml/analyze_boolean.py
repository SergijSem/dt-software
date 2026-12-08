import pandas as pd

df = pd.read_csv("data/telemetry_raw.csv")

boolean_df = df[
    df["sensor_id"].isin(["SIG_BRK_07", "SIG_LCK_08"])
    & df["field"].eq("value_bool")
].copy()

boolean_df["value_bool"] = (
    boolean_df["value"].astype(str).str.lower()
)

result = []

for sensor, group in boolean_df.groupby("sensor_id"):
    counts = group["value_bool"].value_counts()
    total = len(group)

    result.append({
        "sensor_id": sensor,
        "count": total,
        "false_count": counts.get("false", 0),
        "true_count": counts.get("true", 0),
        "false_percent": round(counts.get("false", 0) / total * 100, 2),
        "true_percent": round(counts.get("true", 0) / total * 100, 2),
    })

result_df = pd.DataFrame(result)

result_df.to_csv(
    "reports/telemetry_boolean_statistics.csv",
    index=False
)

print(result_df.to_string(index=False))
print("\nФайл reports/telemetry_boolean_statistics.csv створено.")
