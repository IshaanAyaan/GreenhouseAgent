import argparse
import json
import time
from typing import Any, Dict, Optional

import requests
import serial
from serial.tools import list_ports


def guess_port() -> Optional[str]:
    ports = list(list_ports.comports())
    if not ports:
        return None

    for port_info in ports:
        text = f"{port_info.device} {port_info.description}".lower()
        if "usb" in text or "arduino" in text or "wch" in text:
            return port_info.device
    return ports[0].device


def post_json(url: str, payload: Dict[str, Any]) -> None:
    try:
        requests.post(url, json=payload, timeout=5)
    except requests.RequestException as exc:
        print(f"[relay] post failed -> {url}: {exc}")


def fetch_command(server_url: str) -> Optional[str]:
    try:
        response = requests.get(f"{server_url}/api/relay/command", timeout=5)
        response.raise_for_status()
        payload = response.json()
    except requests.RequestException as exc:
        print(f"[relay] command fetch failed: {exc}")
        return None

    command = payload.get("command")
    if not command:
        return None
    return str(command)


def run_relay(port: str, baud: int, server_url: str) -> None:
    print(f"[relay] opening serial {port} @ {baud}")
    print(f"[relay] forwarding readings and commands with {server_url}")

    while True:
        try:
            with serial.Serial(port, baud, timeout=0.5) as ser:
                print("[relay] serial connected")
                last_command_poll = 0.0

                while True:
                    now = time.monotonic()
                    if now - last_command_poll >= 1.0:
                        last_command_poll = now
                        command = fetch_command(server_url)
                        if command:
                            ser.write((command + "\n").encode("utf-8"))
                            ser.flush()
                            print(f"[relay] sent command -> {command}")

                    line = ser.readline().decode("utf-8", errors="ignore").strip()
                    if not line:
                        continue

                    print(f"[serial] {line}")
                    try:
                        msg = json.loads(line)
                    except json.JSONDecodeError:
                        print("[relay] skipped non-json serial line")
                        continue

                    if msg.get("type") == "reading":
                        post_json(f"{server_url}/api/ingest", msg)

        except serial.SerialException as exc:
            print(f"[relay] serial connection lost: {exc}")
            print("[relay] retrying in 2 seconds...")
            time.sleep(2)


def main():
    parser = argparse.ArgumentParser(description="Arduino serial to FastAPI relay")
    parser.add_argument("--port", help="Serial port (e.g. COM5 or /dev/tty.usbmodemXXXX)")
    parser.add_argument("--baud", type=int, default=115200)
    parser.add_argument("--server", default="http://127.0.0.1:8000")
    args = parser.parse_args()

    port = args.port or guess_port()
    if not port:
        raise SystemExit("No serial port found. Pass --port manually.")

    run_relay(port=port, baud=args.baud, server_url=args.server.rstrip("/"))


if __name__ == "__main__":
    main()