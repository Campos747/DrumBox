import json
import socket
import time
import mido

# --- CONFIGURAÇÕES DE REDE ---
UDP_IP = "0.0.0.0"
UDP_PORT = 5005
NUM_PIEZOS = 7  # Altere para 8 se estiver a usar multiplexador

# --- MAPEAMENTO DE NOTAS MIDI (Padrão General MIDI Percussion) ---
# 36 = Bumbo (Kick), 38 = Tarola (Snare), 42 = Prato de Choque (Closed Hi-Hat),
# 45 = Timbalão Grave, 48 = Timbalão Médio, 49 = Prato Crash, 51 = Prato Ride, 39 = Palma
MIDI_NOTES = [36, 38, 42, 45, 48, 49, 51, 39]
MIDI_CHANNEL = 9  # Em Python (mido), os canais vão de 0 a 15 (9 = Canal 10 MIDI)

# Sensibilidade e limiares
ADC_MIN = 150  # Mesmo threshold configurado no ESP32
ADC_MAX = 3800  # Valor máximo esperado para atingir velocity 127
NOTE_DURATION = 0.05  # Duração de 50ms antes de enviar Note Off

# --- INICIAR PORTA MIDI VIRTUAL ---
# virtual=True cria uma porta MIDI visível em qualquer software de áudio no Raspberry Pi
midi_out = mido.open_output("ESP32_Piezo_Drum", virtual=True)
print("Porta MIDI Virtual 'ESP32_Piezo_Drum' criada com sucesso!")

# Configurar Socket UDP
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind((UDP_IP, UDP_PORT))
sock.setblocking(False)

# Controlo de notas ativas para envio automático de Note Off
active_notes = {}  # {nota_midi: timestamp_desligar}


def adc_to_velocity(adc_val):
  """Converte a leitura analógica do ESP32 (ADC_MIN..ADC_MAX) em Velocity MIDI (1..127)."""
  if adc_val < ADC_MIN:
    return 0
  clamped = min(max(adc_val, ADC_MIN), ADC_MAX)
  velocity = int(((clamped - ADC_MIN) / (ADC_MAX - ADC_MIN)) * 126) + 1
  return velocity


print(f"À escuta de impactos na porta UDP {UDP_PORT}... (Prima Ctrl+C para sair)")

try:
  while True:
    now = time.time()

    # 1. Ler pacotes UDP recebidos do ESP32
    while True:
      try:
        data, _ = sock.recvfrom(1024)
        message = data.decode("utf-8").strip()
        sensor_data = json.loads(message)

        for i in range(NUM_PIEZOS):
          val = sensor_data.get(f"p{i}", 0)
          velocity = adc_to_velocity(val)

          if velocity > 0:
            note = MIDI_NOTES[i]

            # Se a nota já estiver a soar, envia Note Off primeiro para re-disparar limpo
            if note in active_notes:
              midi_out.send(
                  mido.Message("note_off", channel=MIDI_CHANNEL, note=note)
              )

            # Envia Note On com a dinâmica proporcional à força do toque
            midi_out.send(
                mido.Message(
                    "note_on",
                    channel=MIDI_CHANNEL,
                    note=note,
                    velocity=velocity,
                )
            )
            active_notes[note] = now + NOTE_DURATION
            print(f"Piezo {i} -> Nota MIDI {note} | Velocity: {velocity}")

      except BlockingIOError:
        break
      except json.JSONDecodeError:
        pass

    # 2. Desligar notas cuja duração já terminou (Note Off sem bloquear o loop)
    for note in list(active_notes.keys()):
      if now >= active_notes[note]:
        midi_out.send(mido.Message("note_off", channel=MIDI_CHANNEL, note=note))
        del active_notes[note]

    # Pequena pausa de 1ms para não sobrecarregar o CPU do Raspberry Pi
    time.sleep(0.001)

except KeyboardInterrupt:
  print("\nA encerrar interface MIDI...")
finally:
  # Garante que todas as notas ficam desligadas ao sair
  for note in active_notes:
    midi_out.send(mido.Message("note_off", channel=MIDI_CHANNEL, note=note))
  midi_out.close()
  sock.close()
