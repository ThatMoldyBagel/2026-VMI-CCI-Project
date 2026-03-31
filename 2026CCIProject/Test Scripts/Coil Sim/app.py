import threading
import time
from flask import Flask, jsonify, render_template, request
from pymodbus.client import ModbusTcpClient
from pymodbus.exceptions import ModbusException
import serial
import json

# Add this near the top with other imports
try:
    arduino = serial.Serial('COM3', 9600, timeout=1)  # Windows
    # arduino = serial.Serial('/dev/ttyUSB0', 9600, timeout=1)  # Linux
    # arduino = serial.Serial('/dev/tty.usbmodem14101', 9600, timeout=1)  # macOS
    ARDUINO_CONNECTED = True
except:
    ARDUINO_CONNECTED = False
    arduino = None

# Add this function
def send_to_arduino():
    if ARDUINO_CONNECTED and arduino:
        try:
            pump_on = coil_states["RB01"].get("value", False)
            data = f"TEMP:{reactor['temperature']:.1f},STATUS:{reactor['status']},MELTDOWN:{1 if reactor['meltdown'] else 0},PUMP:{1 if pump_on else 0}\n"
            arduino.write(data.encode())
        except Exception as e:
            print(f"Arduino communication error: {e}")

# --- Configuration ---
HOST = "192.168.0.2"
PORT = 502
POLL_INTERVAL = 1  # seconds

COILS = {
    "OUT101": {"address": 0,  "writable": False},
    "OUT102": {"address": 1,  "writable": False},
    "OUT103": {"address": 2,  "writable": False},
    "RB01":   {"address": 35, "writable": True},
    "RB02":   {"address": 36, "writable": True},
}

# --- Reactor Simulation State ---
TEMP_NORMAL      = 285.0   # °C — target operating temp
TEMP_WARNING     = 450.0   # °C
TEMP_CRITICAL    = 700.0   # °C
TEMP_MELTDOWN    = 1200.0  # °C
TEMP_RISE_RATE   = 8.0     # °C per second when pump is off
TEMP_FALL_RATE   = 5.0     # °C per second when pump is on
TEMP_FLUCTUATION = 0.5     # small random noise

reactor = {
    "temperature": TEMP_NORMAL,
    "status": "NORMAL",
    "meltdown": False,
}

app = Flask(__name__)

coil_states = {
    name: {"value": None, "error": None, "writable": cfg["writable"]}
    for name, cfg in COILS.items()
}


# --- Modbus Polling Thread ---
def poll_modbus():
    while True:
        try:
            client = ModbusTcpClient(host=HOST, port=PORT, timeout=5)
            if client.connect():
                for name, cfg in COILS.items():
                    try:
                        result = client.read_coils(cfg["address"], count=1)
                        if result.isError():
                            coil_states[name].update({"value": None, "error": "Read error"})
                        else:
                            coil_states[name].update({"value": result.bits[0], "error": None})
                    except ModbusException as e:
                        coil_states[name].update({"value": None, "error": str(e)})
                client.close()
            else:
                for name in COILS:
                    coil_states[name].update({"value": None, "error": "Could not connect"})
        except Exception as e:
            for name in COILS:
                coil_states[name].update({"value": None, "error": str(e)})

        time.sleep(POLL_INTERVAL)


# --- Reactor Simulation Thread ---
def simulate_reactor():
    import random

    while True:
        if not reactor["meltdown"]:
            pump_on = coil_states["RB01"].get("value", False)
            noise = random.uniform(-TEMP_FLUCTUATION, TEMP_FLUCTUATION)

            if pump_on:
                if reactor["temperature"] > TEMP_NORMAL:
                    reactor["temperature"] -= TEMP_FALL_RATE
                else:
                    reactor["temperature"] = TEMP_NORMAL + noise
            else:
                reactor["temperature"] += TEMP_RISE_RATE + noise

            temp = reactor["temperature"]

            if temp >= TEMP_MELTDOWN:
                reactor["temperature"] = TEMP_MELTDOWN
                reactor["meltdown"] = True
                reactor["status"] = "MELTDOWN"
            elif temp >= TEMP_CRITICAL:
                reactor["status"] = "CRITICAL"
            elif temp >= TEMP_WARNING:
                reactor["status"] = "WARNING"
            else:
                reactor["status"] = "NORMAL"

        # Send data to Arduino
        send_to_arduino()
        time.sleep(1)


# --- Routes ---
@app.route("/")
def index():
    return render_template("index.html", coil_names=list(COILS.keys()))


@app.route("/reactor")
def reactor_page():
    return render_template("reactor.html")


@app.route("/status")
def status():
    return jsonify(coil_states)


@app.route("/reactor-status")
def reactor_status():
    pump_on = coil_states["RB01"].get("value", False)
    return jsonify({
        "temperature": round(reactor["temperature"], 1),
        "status": reactor["status"],
        "meltdown": reactor["meltdown"],
        "pump": pump_on,
        "temp_normal": TEMP_NORMAL,
        "temp_warning": TEMP_WARNING,
        "temp_critical": TEMP_CRITICAL,
        "temp_meltdown": TEMP_MELTDOWN,
    })


@app.route("/reactor-reset", methods=["POST"])
def reactor_reset():
    reactor["temperature"] = TEMP_NORMAL
    reactor["status"] = "NORMAL"
    reactor["meltdown"] = False
    return jsonify({"success": True})


@app.route("/write", methods=["POST"])
def write():
    data = request.get_json()
    name = data.get("name")
    value = data.get("value")

    if name not in COILS:
        return jsonify({"success": False, "error": "Unknown coil"}), 400
    if not COILS[name]["writable"]:
        return jsonify({"success": False, "error": f"{name} is read-only"}), 403

    try:
        client = ModbusTcpClient(host=HOST, port=PORT, timeout=5)
        if not client.connect():
            return jsonify({"success": False, "error": "Could not connect"}), 500

        result = client.write_coil(COILS[name]["address"], value)
        client.close()

        if result.isError():
            return jsonify({"success": False, "error": "Write failed"}), 500

        return jsonify({"success": True})

    except ModbusException as e:
        return jsonify({"success": False, "error": str(e)}), 500


if __name__ == "__main__":
    threading.Thread(target=poll_modbus, daemon=True).start()
    threading.Thread(target=simulate_reactor, daemon=True).start()
    app.run(debug=False, port=5000)
