import json
from typing import Any, Dict

from openai import OpenAI


def parse_agent_json(text: str) -> Dict[str, Any]:
    text = text.strip()
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end < 0 or end <= start:
        raise ValueError("Agent output did not contain JSON object")
    return json.loads(text[start : end + 1])


def build_mock_recommendation(
    latest_reading: Dict[str, Any],
    weather: Dict[str, Any],
    mode: str,
    actuator_states: Dict[str, str],
) -> Dict[str, Any]:
    temperature_c = float(latest_reading.get("temperature_c", 0) or 0)
    humidity_pct = float(latest_reading.get("humidity_pct", 0) or 0)
    light_pct = float(latest_reading.get("light_pct", 0) or 0)
    cloud_cover_pct = float(weather.get("cloudCoverPct", 0) or 0)

    explanation = [
        f"Air temperature is {temperature_c:.1f}C and humidity is {humidity_pct:.0f}%.",
        f"Light is {light_pct:.0f}% with cloud cover {cloud_cover_pct:.0f}%.",
    ]

    risks = []
    water_ml = 0

    if temperature_c >= 32:
        risks.append("Air temperature is high; add ventilation or shade.")
    if humidity_pct >= 85:
        risks.append("Humidity is high; mold risk may increase.")

    vent_command = "none"
    shade_command = "none"

    if light_pct > 70 and actuator_states.get("shade") != "closed":
        shade_command = "close shade"
    elif light_pct < 30 and cloud_cover_pct > 60 and actuator_states.get("shade") != "open":
        shade_command = "open shade"

    if temperature_c >= 30 and actuator_states.get("vent") != "open":
        vent_command = "open vent"
    elif temperature_c <= 15 and actuator_states.get("vent") != "closed":
        vent_command = "close vent"
    elif humidity_pct >= 70 and actuator_states.get("vent") != "open":
        vent_command = "open vent"
    else:
        vent_command = "none"

    # Mock water recommendation based on temperature + humidity
    if temperature_c > 25 and humidity_pct < 50:
        water_ml = 150
    elif temperature_c > 20 and humidity_pct < 40:
        water_ml = 100

    return {
        "vent_command": vent_command,
        "shade_command": shade_command,
        "water_ml": water_ml,
        "notes": "Sensor-based recommendation (no API key).",
        "explanation": explanation,
        "risks": risks,
        "confidence": 0.72,
    }


def call_openai_recommendation(
    latest_reading: Dict[str, Any],
    weather: Dict[str, Any],
    mode: str,
    api_key: str,
    model: str,
    actuator_states: Dict[str, str],
) -> Dict[str, Any]:
    if not api_key:
        return build_mock_recommendation(latest_reading, weather, mode, actuator_states)

    # Clean up reading to avoid confusing the agent with 0 fields like soil_moisture
    clean_reading = {
        "temperature_c": latest_reading.get("temperature_c"),
        "humidity_pct": latest_reading.get("humidity_pct"),
        "light_pct": latest_reading.get("light_pct"),
    }

    prompt_payload = {
        "goal": "Give practical greenhouse guidance using sensor and weather data.",
        "environment": "This is an indoor greenhouse, so typical humidity might just be your room's baseline (e.g. 15-20%).",
        "current_sensors": clean_reading,
        "current_actuator_state": actuator_states,
        "weather": weather,
        "mode": mode,
        "constraints": [
            "Return strict JSON only.",
            "Keep all text fields to 1-2 sentences.",
            "The 'vent_command' MUST be 'open vent', 'close vent', or 'none' if no change needed.",
            "The 'shade_command' MUST be 'open shade', 'close shade', or 'none' if no change needed.",
            "The 'water_ml' field is an integer (milliliters). Set to 0 if not watering.",
            "Consider light level for shade control (open if light is low, close if light is too high).",
        ],
        "output_schema": {
            "vent_command": "open vent | close vent | none",
            "shade_command": "open shade | close shade | none",
            "water_ml": "integer",
            "notes": "string",
            "explanation": "string",
            "risks": "string",
            "confidence": "number 0 to 1",
        },
    }

    client = OpenAI(api_key=api_key)
    response = client.chat.completions.create(
        model=model,
        temperature=1,
        messages=[
            {
                "role": "system",
                "content": "You are a practical greenhouse assistant. You control shade, ventilation, and watering. Reply with strict JSON only.",
            },
            {"role": "user", "content": json.dumps(prompt_payload)},
        ],
    )

    content = response.choices[0].message.content or ""
    data = parse_agent_json(content)
    normalized = {
        "vent_command": str(data.get("vent_command", "none")),
        "shade_command": str(data.get("shade_command", "none")),
        "water_ml": int(data.get("water_ml", 0)),
        "notes": str(data.get("notes", "")),
        "explanation": str(data.get("explanation", "")),
        "risks": str(data.get("risks", "")),
        "confidence": float(data.get("confidence", 0.5)),
    }
    # print(f"Model response: {normalized}")
    return normalized


def build_recommendation(
    latest_reading: Dict[str, Any],
    weather: Dict[str, Any],
    mode: str,
    api_key: str,
    model: str,
    actuator_states: Dict[str, str],
) -> Dict[str, Any]:
    try:
        return call_openai_recommendation(latest_reading, weather, mode, api_key, model, actuator_states)
    except Exception as exc:
        fallback = build_mock_recommendation(latest_reading, weather, mode, actuator_states)
        fallback["notes"] = "Fallback recommendation used because model output was invalid/unavailable."
        fallback["risks"] = list(fallback.get("risks", [])) + [f"model fallback used: {exc}"]
        return fallback
