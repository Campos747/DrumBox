import json
import random
import socket
import threading
import time
import matplotlib.animation as animation
import matplotlib.pyplot as plt
import mido

# --- CONFIGURAÇÕES GERAIS ---
SIMULATION_MODE = (
    False  # True = Simula impactos | False = Recebe dados reais do ESP32
)
NUM_PIEZOS = 7  # Altere para 8 se estiver a usar multiplexador

# --- CONFIGURAÇÕES DE REDE ---
#UDP_IP = "0.0.0.0"
UDP_IP = "192.168.4.2"
UDP_PORT = 5005

# --- CONFIGURAÇÕES MIDI (Padrão General MIDI Percussion) ---
# 36 = Bumbo, 38 = Tarola, 42 = Hi-Hat, 45 = Timbalão Grave, 48 = Timbalão Médio, 49 = Crash, 51 = Ride, 39 = Palma
MIDI_NOTES = [36, 38, 42, 45, 48, 49, 51, 39]
NOTE_NAMES = [
    "Bumbo",
    "Tarola",
    "Hi-Hat",
    "Timb. 1",
    "Timb. 2",
    "Crash",
    "Ride",
    "Palma",
]
MIDI_CHANNEL = 9  # Canal 10 MIDI (0-15)

ADC_MIN = 150
ADC_MAX = 3800
NOTE_DURATION = 0.05  # 50ms antes de Note Off

# --- VARIÁVEIS PARTILHADAS ENTRE THREADS ---
shared_values = [0] * NUM_PIEZOS
data_lock = threading.Lock()
running = True

# --- INICIAR PORTA MIDI VIRTUAL ---
midi_out = mido.open_output("ESP32_Piezo_Drum", virtual=True)
print("Porta MIDI Virtual 'ESP32_Piezo_Drum' iniciada!")


def adc_to_velocity(adc_val):
  """Converte leitura ADC (ADC_MIN..ADC_MAX) em Velocity MIDI (1..127)."""
  if adc_val < ADC_MIN:
    return 0
  clamped = min(max(adc_val, ADC_MIN), ADC_MAX)
  return int(((clamped - ADC_MIN) / (ADC_MAX - ADC_MIN)) * 126) + 1


def midi_worker():
  """Thread dedicada à receção rápida de dados e disparo MIDI de baixa latência."""
  global shared_values, running

  sock = None
  if not SIMULATION_MODE:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((UDP_IP, UDP_PORT))
    sock.setblocking(False)
    print(f"À escuta do ESP32 na porta UDP {UDP_PORT}...")
  else:
    print("Modo de Simulação ativo: a gerar impactos MIDI e gráficos...")

  active_notes = {}  # {nota_midi: timestamp_desligar}
  last_sim_time = time.time()

  try:
    while running:
      now = time.time()
      incoming_packets = []

      # 1. Obter dados (Simulação ou Rede UDP)
      if SIMULATION_MODE:
        # Simula um impacto a cada ~350ms em média
        if now - last_sim_time >= 0.35:
          last_sim_time = now
          if random.random() < 0.7:
            sim_data = {}
            atingidos = random.sample(
                range(NUM_PIEZOS), k=random.choice([1, 1, 2])
            )
            for idx in atingidos:
              sim_data[f"p{idx}"] = random.randint(400, 4095)
            incoming_packets.append(sim_data)
      else:
        while True:
          try:
            data, _ = sock.recvfrom(1024)
            message = data.decode("utf-8").strip()
            incoming_packets.append(json.loads(message))
          except BlockingIOError:
            break
          except json.JSONDecodeError:
            pass

      # 2. Processar impactos -> Disparar MIDI + Atualizar valores para o gráfico
      for sensor_data in incoming_packets:
        with data_lock:
          for i in range(NUM_PIEZOS):
            val = sensor_data.get(f"p{i}", 0)
            velocity = adc_to_velocity(val)

            if velocity > 0:
              note = MIDI_NOTES[i]

              # Re-disparo limpo se a nota já estiver ativa
              if note in active_notes:
                midi_out.send(
                    mido.Message("note_off", channel=MIDI_CHANNEL, note=note)
                )

              midi_out.send(
                  mido.Message(
                      "note_on",
                      channel=MIDI_CHANNEL,
                      note=note,
                      velocity=velocity,
                  )
              )
              active_notes[note] = now + NOTE_DURATION

              # Atualiza o pico máximo para o gráfico exibir
              if val > shared_values[i]:
                shared_values[i] = val

      # 3. Enviar Note Off para notas que terminaram
      for note in list(active_notes.keys()):
        if now >= active_notes[note]:
          midi_out.send(
              mido.Message("note_off", channel=MIDI_CHANNEL, note=note)
          )
          del active_notes[note]

      time.sleep(0.001)  # Ciclo de 1ms para resposta MIDI imediata

  finally:
    for note in active_notes:
      midi_out.send(mido.Message("note_off", channel=MIDI_CHANNEL, note=note))
    midi_out.close()
    if sock:
      sock.close()


# Arrancar a thread MIDI em segundo plano
worker_thread = threading.Thread(target=midi_worker, daemon=True)
worker_thread.start()

# --- CONFIGURAÇÃO DO DISPLAY GRÁFICO (THREAD PRINCIPAL) ---
fig, ax = plt.subplots(figsize=(10, 5.5))
modo_txt = "SIMULAÇÃO" if SIMULATION_MODE else "ESP32 LIVE"
fig.canvas.manager.set_window_title(
    f"Interface MIDI & Monitor Piezo [{modo_txt}]"
)

labels = [
    f"Piezo {i}\n({NOTE_NAMES[i]} - N{MIDI_NOTES[i]})" for i in range(NUM_PIEZOS)
]
display_values = [0] * NUM_PIEZOS

bars = ax.bar(
    labels, display_values, color="#2b8cbe", edgecolor="#045a8d", linewidth=1.2
)

#ax.set_ylim(0, 4250)
ax.set_ylim(0, 4000)
ax.set_ylabel("Intensidade ADC (0 - 4095)")
ax.set_title(f"ESP32 Piezo Drum MIDI — [{modo_txt}]")
ax.grid(axis="y", linestyle="--", alpha=0.5)

# Texto no topo das barras mostrando ADC e Velocity MIDI
value_texts = [
    ax.text(
        bar.get_x() + bar.get_width() / 2,
        60,
        "0\n(Vel: 0)",
        ha="center",
        va="bottom",
        fontsize=9,
        fontweight="bold",
    )
    for bar in bars
]


def update_graph(frame):
  global display_values, shared_values

  # Decaimento visual suave das barras no gráfico
  display_values = [max(0, int(v * 0.75)) for v in display_values]

  # Lê os picos capturados pela thread MIDI e limpa o buffer partilhado
  with data_lock:
    for i in range(NUM_PIEZOS):
      if shared_values[i] > display_values[i]:
        display_values[i] = shared_values[i]
      shared_values[i] = 0

  # Atualiza barras, cores e etiquetas (ADC + Velocity)
  for i, bar in enumerate(bars):
    val = display_values[i]
    vel = adc_to_velocity(val)
    bar.set_height(val)

    if val > 2800:
      bar.set_color("#e34a33")  # Vermelho (forte)
    elif val > 1200:
      bar.set_color("#fdbb84")  # Laranja (médio)
    else:
      bar.set_color("#2b8cbe")  # Azul (leve / repouso)

    value_texts[i].set_y(val + 60)
    value_texts[i].set_text(f"{val}\n(Vel: {vel})")

  return list(bars) + value_texts


ani = animation.FuncAnimation(
    fig, update_graph, interval=30, blit=True, cache_frame_data=False
)

try:
  plt.tight_layout()
  plt.show()
except KeyboardInterrupt:
  pass
finally:
  running = False
  worker_thread.join(timeout=1.0)
  print("Programa encerrado.")
