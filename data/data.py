import pandas as pd

df = pd.read_csv("greenhouse_data.csv", sep=";")

df = df[["greenhouse_temperature_celsius", "greenhouse_humidity_percentage", "greenhouse_illuminance_lux", "online_temperature_celsius", "online_humidity_percentage"]]

df = df.replace(',', '.', regex=True)
df = df.astype(float)

df.rename(columns={
    "greenhouse_temperature_celsius": "temperature",
    "greenhouse_humidity_percentage": "humidity",
    "greenhouse_illuminance_lux": "illumination",
    "online_temperature_celsius": "outside_temperature",
    "online_humidity_percentage": "outside_humidity"
}, inplace=True)

# remove top 5 and bottom 5 percentiles to filter out outliers
df = df[(df.quantile(0.05) <= df).all(axis=1) & (df <= df.quantile(0.95)).all(axis=1)]

max_lux = df["illumination"].max()
df["illumination"] = (df["illumination"] / max_lux) * 100

df.to_csv("greenhouse_data_clean.csv", index=False)