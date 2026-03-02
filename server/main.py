import asyncio
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from supabase import create_client, Client

from prompt import build_recommendation
from rf_recommendation import predict_recommendation
from weather import fetch_weather_data

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
WEB_DIR = BASE_DIR.parent / "web"

HOST = "127.0.0.1"
PORT = 8000
OPENAI_MODEL = "gpt-5-mini"
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
DEFAULT_WEATHER_LATITUDE = 42.3601
DEFAULT_WEATHER_LONGITUDE = -71.0589
READINGS_LOG_PATH = BASE_DIR / "readings.ndjson"

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")
supabase: Optional[Client] = None
if SUPABASE_URL and SUPABASE_KEY:
    try:
        supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
        print("Connected to Supabase")
    except Exception as e:
        print(f"Failed to connect to Supabase: {e}")


class SensorReading(BaseModel):
    type: str = "reading"
    timestamp: Optional[str] = None
    temperature_c: float
    humidity_pct: float
    light_pct: float


class ControlRequest(BaseModel):
    mode: Optional[str] = None
    latitude: float
    longitude: float


class AgentRecommendResponse(BaseModel):
    vent_command: str
    shade_command: str
    water_ml: int = 0
    notes: str
    explanation: str
    risks: str
    confidence: float


class ActuatorRequest(BaseModel):
    command: str


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


VALID_COMMANDS = {"open vent", "close vent", "open shade", "close shade", "water"}


def normalize_agent_command(raw: Any) -> Optional[str]:
    text = str(raw).strip().lower().replace("_", " ").replace("-", " ")
    text = " ".join(text.split())
    if text in VALID_COMMANDS:
        return text
    return None


def normalize_local_recommendation(raw: Dict[str, Any], actuator_states: Dict[str, str]) -> Dict[str, Any]:
    raw_command = str(raw.get("command", ""))
    raw_command = " ".join(raw_command.split())

    vent_command = "none"
    shade_command = "none"
    water_ml = 0

    if raw_command in {"open vent", "close vent"}:
        desired_vent = "open" if raw_command == "open vent" else "closed"
        if actuator_states.get("vent") != desired_vent:
            vent_command = raw_command
    elif raw_command in {"open shade", "close shade"}:
        desired_shade = "open" if raw_command == "open shade" else "closed"
        if actuator_states.get("shade") != desired_shade:
            shade_command = raw_command
    elif raw_command in {"water needed", "water"}:
        water_ml = 100

    confidence = raw.get("confidence", 0.5)

    return {
        "vent_command": vent_command,
        "shade_command": shade_command,
        "water_ml": int(water_ml),
        "notes": str(raw.get("notes")),
        "explanation": str(raw.get("explanation")),
        "risks": str(raw.get("risks")),
        "confidence": confidence,
    }


def create_default_state() -> Dict[str, Any]:
    return {
        "mode": "online",
        "latest_reading": None,
        "latest_recommendation": None,
        "pending_commands": [],
        "latest_motor_command": None,
        "actuator_states": {"vent": "closed", "shade": "open"},
        "water_recommended_ml": 0,
        "subscribers": [],
        "weather": {
            "latitude": DEFAULT_WEATHER_LATITUDE,
            "longitude": DEFAULT_WEATHER_LONGITUDE,
            "cache_key": None,
            "cache_expires": 0.0,
            "cache_data": None,
        },
        "log_path": READINGS_LOG_PATH,
    }


def reset_state(app: FastAPI) -> None:
    app.state.store = create_default_state()


def append_log(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as file_handle:
        file_handle.write(json.dumps(payload) + "\n")


def build_status(app: FastAPI) -> Dict[str, Any]:
    store = app.state.store
    latest_reading = store["latest_reading"]
    if not latest_reading:
        latest_reading = {
            "type": "reading",
            "timestamp": now_iso(),
            "temperature_c": 5.0,
            "humidity_pct": 20.0,
            "light_pct": 45.0,
        }
    return {
        "timestamp": now_iso(),
        "mode": store["mode"],
        "latestReading": latest_reading,
        "latestRecommendation": store.get("latest_recommendation"),
        "latestMotorCommand": store.get("latest_motor_command"),
        "actuatorStates": store.get("actuator_states", {"vent": "closed", "shade": "open"}),
        "waterRecommendedMl": store.get("water_recommended_ml", 0),
        "weather": fetch_weather_data(store),
    }


async def broadcast_status(app: FastAPI) -> None:
    payload = build_status(app)
    dead: List[asyncio.Queue] = []
    for queue in app.state.store["subscribers"]:
        try:
            queue.put_nowait(payload)
        except asyncio.QueueFull:
            dead.append(queue)
    for queue in dead:
        if queue in app.state.store["subscribers"]:
            app.state.store["subscribers"].remove(queue)


app = FastAPI(title="Greenhouse Agent")
app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")
reset_state(app)

@app.get("/")
async def root() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")

@app.post("/api/ingest")
async def ingest(reading: SensorReading) -> Dict[str, Any]:
    store = app.state.store
    payload = reading.model_dump()

    timestamp = payload.get("timestamp")
    if not timestamp or not str(timestamp).startswith("20"):
        payload["timestamp"] = now_iso()

    store["latest_reading"] = payload
    append_log(store["log_path"], payload)

    # Supabase Integrations
    if supabase:
        try:
            # Insert new reading
            supabase.table("sensor_readings").insert({
                "timestamp": payload["timestamp"],
                "temperature_c": payload["temperature_c"],
                "humidity_pct": payload["humidity_pct"],
                "light_pct": payload["light_pct"],
            }).execute()

            # Delete data older than 24 hours
            yesterday = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
            supabase.table("sensor_readings").delete().lt("timestamp", yesterday).execute()
        except Exception as e:
            print(f"Supabase ingest error: {e}")

    await broadcast_status(app)
    return {"ok": True}

@app.get("/api/status")
async def get_status() -> Dict[str, Any]:
    return build_status(app)

@app.get("/api/weather")
async def get_weather() -> Dict[str, Any]:
    return fetch_weather_data(app.state.store)

@app.post("/api/control")
async def control(req: ControlRequest) -> Dict[str, Any]:
    store = app.state.store

    if req.mode:
        if req.mode not in {"online", "local"}:
            raise HTTPException(status_code=400, detail="mode must be 'online' or 'local'")
        store["mode"] = req.mode

    if req.latitude is not None:
        store["weather"]["latitude"] = req.latitude
        store["weather"]["cache_expires"] = 0
    if req.longitude is not None:
        store["weather"]["longitude"] = req.longitude
        store["weather"]["cache_expires"] = 0

    await broadcast_status(app)
    return {
        "ok": True,
        "mode": store["mode"],
        "weather": fetch_weather_data(store),
    }

@app.post("/api/agent/recommend", response_model=AgentRecommendResponse)
async def agent_recommend() -> Dict[str, Any]:
    store = app.state.store
    latest_reading = store["latest_reading"]
    if not latest_reading:
        latest_reading = {
            "type": "reading",
            "timestamp": now_iso(),
            "temperature_c": 5.0,
            "humidity_pct": 20.0,
            "light_pct": 45.0,
        }

    weather = fetch_weather_data(store)
    mode = str(store.get("mode", ""))
    if mode == "local":
        local_recommendation = predict_recommendation(
            latest_reading=latest_reading,
            weather=weather,
        )
        recommendation = normalize_local_recommendation(
            raw=local_recommendation,
            actuator_states=store["actuator_states"],
        )
    else:
        recommendation = build_recommendation(
            actuator_states=store["actuator_states"],
            latest_reading=latest_reading,
            weather=weather,
            mode=store["mode"],
            api_key=OPENAI_API_KEY,
            model=OPENAI_MODEL,
        )

    store["latest_recommendation"] = recommendation
    
    vent_cmd = normalize_agent_command(recommendation.get("vent_command"))
    shade_cmd = normalize_agent_command(recommendation.get("shade_command"))

    # Track water recommendation
    store["water_recommended_ml"] = int(recommendation.get("water_ml", 0))

    if "pending_commands" not in store:
        store["pending_commands"] = []

    # Queue vent command
    if vent_cmd:
        store["pending_commands"].append(vent_cmd)
        store["latest_motor_command"] = {
            "command": vent_cmd,
            "timestamp": now_iso(),
        }
        if vent_cmd == "open vent":
            store["actuator_states"]["vent"] = "open"
        elif vent_cmd == "close vent":
            store["actuator_states"]["vent"] = "closed"

    # Queue shade command
    if shade_cmd:
        store["pending_commands"].append(shade_cmd)
        store["latest_motor_command"] = {
            "command": shade_cmd,
            "timestamp": now_iso(),
        }
        if shade_cmd == "open shade":
            store["actuator_states"]["shade"] = "open"
        elif shade_cmd == "close shade":
            store["actuator_states"]["shade"] = "closed"

    if supabase:
        try:
            supabase.table("agent_logs").insert({
                "timestamp": now_iso(),
                "model_type": store["mode"],
                "vent_command": recommendation.get("vent_command", "none"),
                "shade_command": recommendation.get("shade_command", "none"),
                "water_ml": store["water_recommended_ml"],
                "notes": recommendation.get("notes", ""),
                "explanation": recommendation.get("explanation", "")
            }).execute()
            
            # Cleanup old agent logs
            yesterday = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
            supabase.table("agent_logs").delete().lt("timestamp", yesterday).execute()
        except Exception as e:
            print(f"Supabase logging error: {e}")

    await broadcast_status(app)
    return recommendation


@app.get("/api/relay/command")
async def relay_command() -> Dict[str, Optional[str]]:
    store = app.state.store
    commands = store.get("pending_commands", [])
    if commands:
        command = commands.pop(0)
    else:
        # Fallback to check pending_command just in case of old state
        command = store.get("pending_command")
        store["pending_command"] = None
    return {"command": command}

@app.post("/api/actuator")
async def actuator_control(req: ActuatorRequest) -> Dict[str, Any]:
    store = app.state.store
    command = normalize_agent_command(req.command)
    if not command:
        return {"ok": False, "error": f"Unknown command: {req.command}"}

    if "pending_commands" not in store:
        store["pending_commands"] = []
    
    store["pending_commands"].append(command)
    store["latest_motor_command"] = {
        "command": command,
        "timestamp": now_iso(),
    }

    if command == "open vent":
        store["actuator_states"]["vent"] = "open"
    elif command == "close vent":
        store["actuator_states"]["vent"] = "closed"
    elif command == "open shade":
        store["actuator_states"]["shade"] = "open"
    elif command == "close shade":
        store["actuator_states"]["shade"] = "closed"

    await broadcast_status(app)
    return {"ok": True, "command": command}

@app.get("/api/stream")
async def stream(request: Request) -> StreamingResponse:
    queue = asyncio.Queue(maxsize=10)
    app.state.store["subscribers"].append(queue)

    async def gen():
        try:
            yield f"data: {json.dumps(build_status(app))}\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    payload = await asyncio.wait_for(queue.get(), timeout=15)
                    yield f"data: {json.dumps(payload)}\n\n"
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            if queue in app.state.store["subscribers"]:
                app.state.store["subscribers"].remove(queue)

    return StreamingResponse(gen(), media_type="text/event-stream")

@app.get("/api/logs")
async def get_logs() -> Dict[str, Any]:
    if not supabase:
        return {"sensor_readings": [], "agent_logs": []}
    
    try:
        # Fetch last 5 sensor readings
        readings_response = supabase.table("sensor_readings").select("*").order("timestamp", desc=True).limit(5).execute()
        # Fetch last 5 agent logs
        agent_logs_response = supabase.table("agent_logs").select("*").order("timestamp", desc=True).limit(5).execute()
        
        return {
            "sensor_readings": readings_response.data,
            "agent_logs": agent_logs_response.data
        }
    except Exception as e:
        print(f"Supabase fetch error: {e}")
        return {"sensor_readings": [], "agent_logs": [], "error": str(e)}


if __name__ == "__main__":
    uvicorn.run("main:app", host=HOST, port=PORT, reload=False)