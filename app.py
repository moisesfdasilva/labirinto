import time
import threading
from collections import deque

import pandas as pd
import serial
from serial.tools import list_ports
import streamlit as st

import csv
from datetime import datetime
from pathlib import Path


st.set_page_config(
    page_title="Dashboard do Labirinto ESP32",
    page_icon="🎯",
    layout="wide",
)

COLUMNS = [
    "tempo_ms",
    "tempo_partida_ms",
    "x",
    "y",
    "alvoX",
    "alvoY",
    "posicaoAtualX",
    "posicaoAtualY",
    "estado",
]

DATA_DIR = Path(__file__).resolve().parent / "dados"


class SerialReader:
    """Lê as linhas CSV do ESP32 em uma thread separada."""

    def __init__(self, port: str, baudrate: int = 115200, max_points: int = 1200):
        self.port = port
        self.baudrate = baudrate
        self.data = deque(maxlen=max_points)
        self.lock = threading.Lock()
        self.stop_event = threading.Event()
        self.serial_conn = None
        self.thread = None
        self.error = None
        # Controle do arquivo CSV da partida atual
        self.arquivo_partida = None
        self.escritor_partida = None
        self.caminho_partida = None

    def start(self):
        try:
            self.serial_conn = serial.Serial(
                self.port,
                self.baudrate,
                timeout=1,
            )
            # Algumas placas reiniciam ao abrir a porta serial.
            time.sleep(2)
            self.serial_conn.reset_input_buffer()
            self.thread = threading.Thread(target=self._read_loop, daemon=True)
            self.thread.start()
            return True
        except Exception as exc:
            self.error = str(exc)
            self.close()
            return False

    def _read_loop(self):
        while not self.stop_event.is_set():
            try:
                raw = self.serial_conn.readline()
                if not raw:
                    continue

                line = raw.decode("utf-8", errors="ignore").strip()
                if not line or line.startswith("tempo_ms,"):
                    continue

                parts = line.split(",")
                if len(parts) != len(COLUMNS):
                    # Ignora mensagens de diagnóstico ou linhas incompletas.
                    continue

                try:
                    row = {
                        "tempo_ms": int(parts[0]),
                        "tempo_partida_ms": int(parts[1]),
                        "x": int(parts[2]),
                        "y": int(parts[3]),
                        "alvoX": int(parts[4]),
                        "alvoY": int(parts[5]),
                        "posicaoAtualX": float(parts[6]),
                        "posicaoAtualY": float(parts[7]),
                        "estado": parts[8],
                    }
                except ValueError:
                    continue

                with self.lock:
                    self.data.append(row)
                    
                try:
                    self.salvar_dados_partida(row)

                except Exception as exc:
                    self.error = f"Erro ao salvar os dados: {exc}"

            except Exception as exc:
                if not self.stop_event.is_set():
                    self.error = str(exc)
                break

    def get_data(self):
        with self.lock:
            return list(self.data)

    def close(self):
        self.stop_event.set()

        try:
            if self.serial_conn and self.serial_conn.is_open:
                self.serial_conn.close()
        except Exception:
            pass

        try:
            self.finalizar_arquivo_partida()
        except Exception as exc:
            self.error = f"Erro ao fechar o arquivo CSV: {exc}"

    def is_connected(self):
        return (
            self.serial_conn is not None
            and self.serial_conn.is_open
            and self.thread is not None
            and self.thread.is_alive()
            and self.error is None
        )
        
    def iniciar_arquivo_partida(self):
        """Cria um CSV novo para a partida."""

        DATA_DIR.mkdir(parents=True, exist_ok=True)

        data_hora = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        self.caminho_partida = DATA_DIR / f"partida_{data_hora}.csv"

        self.arquivo_partida = self.caminho_partida.open(
            "w",
            newline="",
            encoding="utf-8"
        )

        self.escritor_partida = csv.DictWriter(
            self.arquivo_partida,
            fieldnames=COLUMNS
        )

        self.escritor_partida.writeheader()

    def salvar_dados_partida(self, linha):
        """Salva os dados e fecha o arquivo ao terminar a partida."""

        estado = str(linha["estado"]).strip()

        if estado == "EM_ANDAMENTO":
            if self.arquivo_partida is None:
                self.iniciar_arquivo_partida()

            self.escritor_partida.writerow(linha)
            self.arquivo_partida.flush()

        elif self.arquivo_partida is not None:
            # Registra a primeira linha após a partida.
            self.escritor_partida.writerow(linha)
            self.arquivo_partida.flush()
            self.finalizar_arquivo_partida()

    def finalizar_arquivo_partida(self):
        """Fecha o CSV aberto, se existir."""

        if self.arquivo_partida is not None:
            self.arquivo_partida.flush()
            self.arquivo_partida.close()

        self.arquivo_partida = None
        self.escritor_partida = None
        self.caminho_partida = None


st.title("🎯 Dashboard do Labirinto — ESP32")
st.caption(
    "Monitoramento em tempo real dos comandos do Dabble e dos ângulos "
    "calculados para os servomotores."
)

if "serial_reader" not in st.session_state:
    st.session_state.serial_reader = None

with st.sidebar:
    st.header("Conexão serial")
    available_ports = [p.device for p in list_ports.comports()]

    if available_ports:
        default_port = st.selectbox("Porta do ESP32", available_ports)
    else:
        default_port = st.text_input(
            "Porta serial",
            value="/dev/ttyUSB0",
            help="Linux: por exemplo /dev/ttyUSB0 ou /dev/ttyACM0. "
                 "Windows: por exemplo COM3.",
        )

    baudrate = st.number_input(
        "Velocidade (baud)",
        min_value=1200,
        max_value=2000000,
        value=115200,
        step=1200,
    )

    col_connect, col_disconnect = st.columns(2)
    with col_connect:
        connect_clicked = st.button("Conectar", type="primary", use_container_width=True)
    with col_disconnect:
        disconnect_clicked = st.button("Desconectar", use_container_width=True)

    if connect_clicked:
        old_reader = st.session_state.serial_reader
        if old_reader is not None:
            old_reader.close()

        reader = SerialReader(default_port, int(baudrate))
        if reader.start():
            st.session_state.serial_reader = reader
            st.success(f"Conectado a {default_port}")
        else:
            st.session_state.serial_reader = None
            st.error(f"Não foi possível abrir a porta: {reader.error}")

    if disconnect_clicked:
        reader = st.session_state.serial_reader
        if reader is not None:
            reader.close()
        st.session_state.serial_reader = None
        st.info("Conexão encerrada.")

    st.divider()
    st.markdown("**Pré-requisitos**")
    st.markdown(
        "- ESP32 conectado ao computador por USB.\n"
        "- Dabble continua controlando o ESP32 por Bluetooth.\n"
        "- Monitor Serial da Arduino IDE fechado.\n"
        "- Velocidade serial configurada em 115200."
    )

reader = st.session_state.serial_reader

if reader is None:
    st.info(
        "Selecione a porta do ESP32 na barra lateral e clique em **Conectar**. "
        "Os dados só aparecerão quando o firmware enviar linhas CSV com as "
        "nove colunas esperadas."
    )
else:
    if reader.error:
        st.error(f"Problema na comunicação serial: {reader.error}")

    @st.fragment(run_every=0.5)
    def live_dashboard():
        rows = reader.get_data()
        if not rows:
            st.warning(
                "Conectado, aguardando dados válidos. Verifique se o ESP32 "
                "está executando o código integrado e enviando CSV."
            )
            return

        df = pd.DataFrame(rows, columns=COLUMNS)
        latest = df.iloc[-1]
        active = latest["estado"] == "EM_ANDAMENTO"

        status_col, elapsed_col, x_col, y_col = st.columns(4)
        status_col.metric("Estado da partida", str(latest["estado"]))
        elapsed_col.metric(
            "Tempo da partida",
            f'{latest["tempo_partida_ms"] / 1000:.2f} s',
        )
        x_col.metric("Comando X", int(latest["x"]))
        y_col.metric("Comando Y", int(latest["y"]))

        servo1, servo2, target1, target2 = st.columns(4)
        servo1.metric("Servo X — atual (estimado)", f'{latest["posicaoAtualX"]:.1f}°')
        servo2.metric("Servo Y — atual (estimado)", f'{latest["posicaoAtualY"]:.1f}°')
        target1.metric("Alvo X", f'{latest["alvoX"]}°')
        target2.metric("Alvo Y", f'{latest["alvoY"]}°')

        st.subheader("Ângulos dos servomotores")
        angle_df = df.set_index("tempo_ms")[["alvoX", "posicaoAtualX", "alvoY", "posicaoAtualY"]]
        st.line_chart(angle_df, height=300)

        st.subheader("Comandos do GamePad")
        axes_df = df.set_index("tempo_ms")[["x", "y"]]
        st.line_chart(axes_df, height=220)

        st.subheader("Dados recentes")
        st.dataframe(df.tail(20).iloc[::-1], use_container_width=True, hide_index=True)

        csv_data = df.to_csv(index=False).encode("utf-8")
        st.download_button(
            "Baixar dados coletados (CSV)",
            data=csv_data,
            file_name="dados_labirinto.csv",
            mime="text/csv",
        )

        st.caption(
            f"Exibindo até {len(df)} registros recentes. "
            "As posições 'atuais' são estimativas do algoritmo de suavização, "
            "não medições físicas dos servomotores."
        )

    live_dashboard()
    
# =====================================================
# HISTÓRICO DE PARTIDAS SALVAS
# =====================================================

st.divider()

st.subheader("Histórico de partidas")

# Localiza os arquivos CSV das partidas
if DATA_DIR.exists():
    arquivos = sorted(
        DATA_DIR.glob("partida_*.csv"),
        key=lambda arquivo: arquivo.stat().st_mtime,
        reverse=True
    )
else:
    arquivos = []

if not arquivos:

    st.info(
        "Nenhuma partida foi salva ainda. "
        "Conecte o ESP32 e inicie uma partida pelo Dabble."
    )

else:

    # Exibe os arquivos encontrados
    dados_arquivos = []

    for arquivo in arquivos:
        dados_arquivos.append({
            "Arquivo": arquivo.name,
            "Tamanho (KB)": round(
                arquivo.stat().st_size / 1024, 2
            ),
            "Data de modificação": datetime.fromtimestamp(
                arquivo.stat().st_mtime
            ).strftime("%d/%m/%Y %H:%M:%S")
        })

    st.dataframe(
        pd.DataFrame(dados_arquivos),
        use_container_width=True,
        hide_index=True
    )

    # Permite selecionar uma partida para baixar
    nomes_arquivos = [arquivo.name for arquivo in arquivos]

    arquivo_selecionado = st.selectbox(
        "Selecione uma partida para baixar:",
        nomes_arquivos
    )

    caminho = DATA_DIR / arquivo_selecionado

    with open(caminho, "rb") as arquivo:
        conteudo = arquivo.read()

    st.download_button(
        label="Baixar partida selecionada (CSV)",
        data=conteudo,
        file_name=arquivo_selecionado,
        mime="text/csv"
    )

st.caption(f"Local dos arquivos: {DATA_DIR}")
