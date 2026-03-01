import time
from datetime import datetime, timezone
from typing import Any, Dict

import requests


WEATHER_CACHE_SECONDS = 600
OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _default_weather(latitude: float, longitude: float, source: str) -> Dict[str, Any]:
    return {
        "outsideTempC": None,
        "outsideHumidityPct": None,
        "cloudCoverPct": None,
        "precipProbNext3hPct": None,
        "source": source,
        "latitude": latitude,
        "longitude": longitude,
        "fetchedAt": now_iso(),
    }


def fetch_weather_data(store: Dict[str, Any]) -> Dict[str, Any]:
    weather_state = store.get("weather", {})
    latitude = float(weather_state.get("latitude", 0) or 0)
    longitude = float(weather_state.get("longitude", 0) or 0)
    cache_key = (latitude, longitude)
    now = time.time()

    if (
        weather_state.get("cache_data")
        and weather_state.get("cache_key") == cache_key
        and now < float(weather_state.get("cache_expires", 0) or 0)
    ):
        return weather_state["cache_data"]

    try:
        response = requests.get(
            OPEN_METEO_URL,
            params={
                "latitude": latitude,
                "longitude": longitude,
                "current": "temperature_2m,relative_humidity_2m,cloud_cover",
                "hourly": "precipitation_probability",
                "forecast_days": 1,
                "timezone": "auto",
            },
            timeout=8,
        )
        response.raise_for_status()
        payload = response.json()

        current = payload.get("current", {})
        precipitation_series = payload.get("hourly", {}).get("precipitation_probability", [])
        next_three = precipitation_series[:3] if precipitation_series else []

        weather = {
            "outsideTempC": current.get("temperature_2m"),
            "outsideHumidityPct": current.get("relative_humidity_2m"),
            "cloudCoverPct": current.get("cloud_cover"),
            "precipProbNext3hPct": max(next_three) if next_three else None,
            "source": "open-meteo",
            "latitude": latitude,
            "longitude": longitude,
            "fetchedAt": now_iso(),
        }
    except Exception:
        if weather_state.get("cache_data"):
            return weather_state["cache_data"]
        weather = _default_weather(latitude=latitude, longitude=longitude, source="unavailable")

    weather_state["cache_key"] = cache_key
    weather_state["cache_expires"] = now + WEATHER_CACHE_SECONDS
    weather_state["cache_data"] = weather
    return weather

if __name__ == "__main__":
    store = {"weather": {"latitude": 40.7128, "longitude": -74.0060}}
    weather = fetch_weather_data(store)
    print(weather)