import json
import random
from pathlib import Path

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report
from sklearn.model_selection import train_test_split


FEATURES = [
    "temperature",
    "humidity",
    "illumination",
    "outside_temperature",
    "outside_humidity",
]

CLASS_NAMES = [
    "open vent",
    "close vent",
    "open shade",
    "close shade",
    "water needed",
]

THRESHOLDS = {
    "high_temp": 28.0,
    "low_temp": 18.0,
    "high_light": 75.0,
    "low_light": 25.0,
    "dry_humidity": 45.0,
}


def derive_label(row):
    dry_humidity = THRESHOLDS["dry_humidity"] * random.uniform(0.9, 1.1)
    high_light = THRESHOLDS["high_light"] * random.uniform(0.9, 1.1)
    low_light = THRESHOLDS["low_light"] * random.uniform(0.9, 1.1)
    high_temp = THRESHOLDS["high_temp"] * random.uniform(0.9, 1.1)
    
    if row["humidity"] < dry_humidity:
        return "water needed"
    if row["illumination"] > high_light:
        return "open shade"
    if row["illumination"] < low_light:
        return "close shade"
    if row["temperature"] > high_temp:
        return "open vent"
    return "close vent"


def main():
    data_dir = Path(__file__).resolve().parent
    csv_path = data_dir / "greenhouse_data_clean.csv"

    df = pd.read_csv(csv_path)

    df["action"] = df.apply(derive_label, axis=1)

    x = df[FEATURES]
    y = df["action"]

    x_train, x_test, y_train, y_test = train_test_split(
        x,
        y,
        test_size=0.2,
        random_state=42,
        stratify=y,
    )

    model = RandomForestClassifier(n_estimators=200, random_state=42)
    model.fit(x_train, y_train)

    y_pred = model.predict(x_test)
    print(f"Accuracy: {accuracy_score(y_test, y_pred):.4f}")
    print(classification_report(y_test, y_pred, labels=CLASS_NAMES, zero_division=0))

    model_path = data_dir / "rf_model.joblib"
    meta_path = data_dir / "rf_meta.json"
    labeled_path = data_dir / "greenhouse_data_labeled.csv"

    joblib.dump(model, model_path)
    with meta_path.open("w", encoding="utf-8") as handle:
        json.dump(
            {
                "features": FEATURES,
                "class_names": CLASS_NAMES,
                "thresholds": THRESHOLDS,
            },
            handle,
            indent=2,
        )

    df.to_csv(labeled_path, index=False)

    print(f"Saved model to: {model_path}")
    print(f"Saved metadata to: {meta_path}")
    print(f"Saved labeled data to: {labeled_path}")


if __name__ == "__main__":
    main()