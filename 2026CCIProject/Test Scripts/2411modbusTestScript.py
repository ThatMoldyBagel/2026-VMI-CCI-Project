from pymodbus.client import ModbusTcpClient
from pymodbus.exceptions import ModbusException

# --- Configuration ---
HOST = "192.168.0.2"
PORT = 502

REGISTERS = {
    "OUT101": {"type": "coil", "address": 0},
    "OUT102": {"type": "coil", "address": 1},
    "OUT103": {"type": "coil", "address": 2},
    "RB01":   {"type": "coil", "address": 35},
    "RB02":   {"type": "coil", "address": 36},
}

def read_registers(client: ModbusTcpClient):
    for name, cfg in REGISTERS.items():
        try:
            if cfg["type"] == "holding":
                result = client.read_holding_registers(cfg["address"], count=1)
                value = result.registers[0] if not result.isError() else "ERROR"

            elif cfg["type"] == "input":
                result = client.read_input_registers(cfg["address"], count=1)
                value = result.registers[0] if not result.isError() else "ERROR"

            elif cfg["type"] == "discrete":
                result = client.read_discrete_inputs(cfg["address"], count=8)
                value = result.bits[:8] if not result.isError() else "ERROR"

            elif cfg["type"] == "coil":
                result = client.read_coils(cfg["address"], count=1)
                value = result.bits[0] if not result.isError() else "ERROR"

            print(f"  {name:<20}: {value}")

        except ModbusException as e:
            print(f"  {name:<20}: EXCEPTION - {e}")

def main():
    client = ModbusTcpClient(host=HOST, port=PORT, timeout=5)

    if not client.connect():
        print(f"[ERROR] Could not connect to {HOST}:{PORT}")
        input("\nPress Enter to exit...")
        return

    print(f"[OK] Connected to {HOST}:{PORT}\n")

    try:
        read_registers(client)
    finally:
        client.close()
        print("\n[OK] Connection closed.")

    input("\nPress Enter to exit...")

if __name__ == "__main__":
    main()
