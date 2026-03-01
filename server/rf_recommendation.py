import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Tuple

import joblib
import pandas as pd


BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR.parent / "data" / "rf_model.joblib"
META_PATH = BASE_DIR.parent / "data" / "rf_meta.json"


@lru_cache(maxsize=1)
def load_model_bundle() -> Tuple[Any, Dict[str, Any]]:
    model = joblib.load(MODEL_PATH)
    with META_PATH.open("r", encoding="utf-8") as handle:
        meta = json.load(handle)
    return model, meta


def _feature_row(latest_reading: Dict[str, Any], weather: Dict[str, Any], feature_names: List[str]) -> pd.DataFrame:
    raw_values = {
        "temperature": float(latest_reading.get("temperature_c", 0)),
        "humidity": float(latest_reading.get("humidity_pct", 0)),
        "illumination": float(latest_reading.get("light_pct", 0)),
        "outside_temperature": float(weather.get("outsideTempC", 0)),
        "outside_humidity": float(weather.get("outsideHumidityPct", 0)),
    }
    ordered = {name: raw_values.get(name, 0.0) for name in feature_names}
    return pd.DataFrame([ordered])


def predict_recommendation(latest_reading: Dict[str, Any], weather: Dict[str, Any]) -> Dict[str, Any]:
    model, meta = load_model_bundle()
    features = list(meta.get("features", []))
    if not features:
        raise ValueError("Model metadata is missing features")

    x = _feature_row(latest_reading, weather, features)
    predicted = str(model.predict(x)[0])

    confidence = 0.5
    if hasattr(model, "predict_proba"):
        proba = model.predict_proba(x)
        if len(proba) > 0:
            confidence = float(max(proba[0]))

    return {
        "command": predicted,
        "notes": "Local Random Forest recommendation.",
        "explanation": "Prediction generated from current greenhouse and weather features.",
        "risks": "No risk analysis in local model mode.",
        "confidence": confidence,
    }
