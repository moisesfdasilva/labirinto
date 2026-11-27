# Labirinto ESP32

Esse projeto é referente ao sistema embarcado para controlar um labirinto através de um acelerômetro por meio de um celular android, via Dabble. Isso, com o uso de um microcontrolador ESP32.

## Funcionalidades
- Controle um labirinto via acelerômetro
- Controle de acelerômetro via o aplicativo Dabble (Android)
- Conexão do celular ao ESP32 via bluetooth
- Dashboad gerado via Python (streamlit)

## PYTHON
### Utilização da máquina virtual:
$ python3 -m venv .venv && source .venv/bin/activate

### Instalação das Dependências:
$ pip install -r requirements.txt

### Utilização do Streamlit:
$ streamlit run app.py

## ARDUINO IDE
- Instalação do pacote ESP32
- Instalação da biblioteca ESP32Servo
- Instalação da biblioteca DabbleESP32
- Fazer upload do arquivo labirinto.ino para o ESP32