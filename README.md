# AI Greenhouse Blueprint

A compact greenhouse controller that reads sensors from an Arduino, stores readings, serves a small dashboard, and provides an AI-based recommendation engine. It supports both OpenAI-powered recommendations and a local Random Forest model for offline use.

## What it does

- Reads temperature, humidity and light from an Arduino (DHT + analog light sensor) via serial.
- A Python FastAPI server ingests the sensor stream, stores data, and serves a simple dashboard located at `web/`.
- An AI agent (OpenAI or a local Random Forest) can recommend actions like opening vents, moving shades, or watering.

## Quick start

1. Flash the Arduino sketch in `arduino/greenhouse_uno/greenhouse_uno.ino` to your board.
2. Create a `.env` file in the project root with the required keys (example below).
3. Install Python dependencies and start the server and the serial relay.

Example `.env`:

```
OPENAI_API_KEY=sk-...
SUPABASE_URL=https://...
SUPABASE_KEY=...
SERIAL_PORT=/dev/ttyUSB0
```

Install and run:

```bash
python -m pip install -r requirements.txt
python server/main.py
python server/serial_relay.py
```

Open the dashboard at `http://localhost:8000/static/`.

## Hardware

- Arduino Uno (or compatible)
- DHT temperature/humidity sensor
- Analog light sensor (photoresistor)
- 2× servo motors for vent and shade

## Notes

- Make sure the serial port is free when flashing firmware — don't run `serial_relay.py` during upload.
- A local model is included at `data/rf_model.joblib`; training scripts are in `data/train_random_forest.py`.
- The dashboard is intentionally simple and easy to customize.
