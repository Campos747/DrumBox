import json
import socket
import matplotlib.animation as animation
import matplotlib.pyplot as plt

# --- CONFIGURAÇÕES DE REDE ---
UDP_IP = "0.0.0.0"
UDP_PORT = 5005
NUM_PIEZOS = 6  # Altere para 8 se estiver a usar multiplexador

# Configurar Socket UDP em modo não-bloqueante (essencial para o gráfico não congelar)
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind((UDP_IP, UDP_PORT))
sock.setblocking(False)

# --- CONFIGURAÇÃO DO GRÁFICO ---
fig, ax = plt.subplots(figsize=(9, 5))
fig.canvas.manager.set_window_title("Monitor de Sensores Piezoelétricos")

labels = [f"Piezo {i}" for i in range(NUM_PIEZOS)]
values = [0] * NUM_PIEZOS

bars = ax.bar(
    labels, values, color="#2b8cbe", edgecolor="#045a8d", linewidth=1.2
)

# O ADC do ESP32 lê valores entre 0 e 4095
ax.set_ylim(0, 4150)
ax.set_ylabel("Intensidade do Impacto (ADC)")
ax.set_title("Leitura em Tempo Real dos Sensores Piezo (ESP32)")
ax.grid(axis="y", linestyle="--", alpha=0.5)

# Etiquetas numéricas no topo de cada barra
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


def update_graph(frame):
  global values

  # 1. Aplicar decaimento suave às barras para baixarem após o impacto
  values = [max(0, int(v * 0.75)) for v in values]

  # 2. Ler todos os pacotes UDP acumulados no buffer desde o último frame
  while True:
    try:
      data, _ = sock.recvfrom(1024)
      message = data.decode("utf-8").strip()
      sensor_data = json.loads(message)

      for i in range(NUM_PIEZOS):
        novo_valor = sensor_data.get(f"p{i}", 0)
        # Mantém o pico máximo registado neste intervalo
        if novo_valor > values[i]:
          values[i] = novo_valor

    except BlockingIOError:
      # Não há mais pacotes na fila de rede neste momento
      break
    except json.JSONDecodeError:
      pass

  # 3. Atualizar a altura, cor e texto de cada barra
  for i, bar in enumerate(bars):
    val = values[i]
    bar.set_height(val)

    # Muda a cor da barra consoante a força do impacto
    if val > 2800:
      bar.set_color("#e34a33")  # Vermelho (impacto forte)
    elif val > 1200:
      bar.set_color("#fdbb84")  # Laranja (impacto médio)
    else:
      bar.set_color("#2b8cbe")  # Azul (impacto leve / repouso)

    value_texts[i].set_y(val + 60)
    value_texts[i].set_text(str(val))

  return list(bars) + value_texts


# Atualiza o gráfico a cada 30ms (~33 FPS)
ani = animation.FuncAnimation(
    fig, update_graph, interval=30, blit=True, cache_frame_data=False
)

try:
  plt.tight_layout()
  plt.show()
except KeyboardInterrupt:
  pass
finally:
  sock.close()
