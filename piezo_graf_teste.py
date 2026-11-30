import json
import random
import socket
import matplotlib.animation as animation
import matplotlib.pyplot as plt

# --- CONFIGURAÇÕES GERAIS ---
SIMULATION_MODE = (
    True  # True = Simula impactos | False = Recebe dados reais do ESP32
)
NUM_PIEZOS = 7  # Altere para 8 se preferir simular 8 sensores

# --- CONFIGURAÇÕES DE REDE (Usado apenas se SIMULATION_MODE = False) ---
UDP_IP = "0.0.0.0"
UDP_PORT = 5005

if not SIMULATION_MODE:
  sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
  sock.bind((UDP_IP, UDP_PORT))
  sock.setblocking(False)

# --- CONFIGURAÇÃO DO GRÁFICO ---
fig, ax = plt.subplots(figsize=(9, 5))
titulo_janela = (
    "Monitor Piezoelétrico [MODO SIMULAÇÃO]"
    if SIMULATION_MODE
    else "Monitor Piezoelétrico [ESP32 LIVE]"
)
fig.canvas.manager.set_window_title(titulo_janela)

labels = [f"Piezo {i}" for i in range(NUM_PIEZOS)]
values = [0] * NUM_PIEZOS

bars = ax.bar(
    labels, values, color="#2b8cbe", edgecolor="#045a8d", linewidth=1.2
)

ax.set_ylim(0, 4150)
ax.set_ylabel("Intensidade do Impacto (ADC)")
ax.set_title(
    "Simulação de Sensores Piezo em Tempo Real"
    if SIMULATION_MODE
    else "Leitura em Tempo Real dos Sensores Piezo (ESP32)"
)
ax.grid(axis="y", linestyle="--", alpha=0.5)

value_texts = [
    ax.text(
        bar.get_x() + bar.get_width() / 2,
        50,
        "0",
        ha="center",
        va="bottom",
        fontsize=10,
        fontweight="bold",
    )
    for bar in bars
]


def gerar_dados_simulados():
  """Simula impactos aleatórios semelhantes ao JSON enviado pelo ESP32."""
  dados = {}
  # ~15% de probabilidade de ocorrer um impacto a cada frame (~4 a 5 impactos por segundo)
  if random.random() < 0.15:
    # Escolhe 1 ou 2 sensores para serem atingidos em simultâneo
    sensores_atingidos = random.sample(
        range(NUM_PIEZOS), k=random.choice([1, 1, 2])
    )
    for idx in sensores_atingidos:
      dados[f"p{idx}"] = random.randint(400, 4095)
  return dados


def update_graph(frame):
  global values

  # 1. Decaimento suave das barras
  values = [max(0, int(v * 0.75)) for v in values]

  # 2. Obter dados (Simulados ou via Rede UDP)
  if SIMULATION_MODE:
    sensor_data = gerar_dados_simulados()
    for i in range(NUM_PIEZOS):
      novo_valor = sensor_data.get(f"p{i}", 0)
      if novo_valor > values[i]:
        values[i] = novo_valor
  else:
    while True:
      try:
        data, _ = sock.recvfrom(1024)
        message = data.decode("utf-8").strip()
        sensor_data = json.loads(message)

        for i in range(NUM_PIEZOS):
          novo_valor = sensor_data.get(f"p{i}", 0)
          if novo_valor > values[i]:
            values[i] = novo_valor

      except BlockingIOError:
        break
      except json.JSONDecodeError:
        pass

  # 3. Atualizar visualmente as barras
  for i, bar in enumerate(bars):
    val = values[i]
    bar.set_height(val)

    if val > 2800:
      bar.set_color("#e34a33")  # Vermelho (forte)
    elif val > 1200:
      bar.set_color("#fdbb84")  # Laranja (médio)
    else:
      bar.set_color("#2b8cbe")  # Azul (leve / repouso)

    value_texts[i].set_y(val + 60)
    value_texts[i].set_text(str(val))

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
  if not SIMULATION_MODE:
    sock.close()
