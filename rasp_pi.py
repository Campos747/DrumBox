import json
import socket

UDP_IP = "0.0.0.0"
UDP_PORT = 5005

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind((UDP_IP, UDP_PORT))

print(
    f"À escuta na rede do ESP32 (Porta {UDP_PORT}). À espera de impactos..."
)

try:
  while True:
    data, addr = sock.recvfrom(1024)
    message = data.decode("utf-8").strip()

    try:
      sensor_data = json.loads(message)
      print(f"\n--- Impacto Detetado (Origem: {addr[0]}) ---")
      for i in range(8):
        print(f"Piezo {i}: {sensor_data.get(f'p{i}', 0)}")

    except json.JSONDecodeError:
      pass

except KeyboardInterrupt:
  print("\nPrograma terminado.")
finally:
  sock.close()
