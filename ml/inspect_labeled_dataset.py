import pandas as pd

path = "data/telemetry_labeled.csv"
df = pd.read_csv(path)

print("РОЗМІР НАБОРУ:", df.shape)

print("\nКОЛОНКИ:")
print(df.columns.tolist())

print("\nТИПИ ДАНИХ:")
print(df.dtypes)

print("\nРОЗПОДІЛ ЗА ПОХОДЖЕННЯМ:")
if "source" in df.columns:
    print(df["source"].value_counts(dropna=False))

print("\nРОЗПОДІЛ ЗА МІТКАМИ АНОМАЛІЙ:")
if "is_anomaly" in df.columns:
    print(df["is_anomaly"].value_counts(dropna=False))

print("\nТИПИ АНОМАЛІЙ:")
if "anomaly_type" in df.columns:
    print(df["anomaly_type"].value_counts(dropna=False))

print("\nСИНТЕТИЧНІ ЗАПИСИ:")
if "source" in df.columns:
    synthetic = df[df["source"] == "synthetic"]
    print(synthetic.head(10).to_string(index=False))

print("\nКІЛЬКІСТЬ СЦЕНАРІЇВ:")
if "scenario_id" in df.columns:
    print(df["scenario_id"].value_counts(dropna=False))

print("\nПЕРШІ РЯДКИ НАБОРУ:")
print(df.head(5).to_string(index=False))
