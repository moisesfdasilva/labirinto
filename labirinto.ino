#define CUSTOM_SETTINGS
#define INCLUDE_GAMEPAD_MODULE

#include <DabbleESP32.h>
#include <ESP32Servo.h>
#include <math.h>

// Configuracao dos servomotores
const int PINO_SERVO_X = 17;
const int PINO_SERVO_Y = 19;

const int CENTRO_X = 83;
const int CENTRO_Y = 99;

const int DESLOCAMENTO_MAXIMO = 15;

// Limites mecanicos
const int MIN_X = 60;
const int MAX_X = 110;

const int MIN_Y = 75;
const int MAX_Y = 120;

// Parametros de suavizacao
const float SUAVIDADE = 0.15;
const int INTERVALO_CONTROLE = 20;

// Instancia dos servomotores
Servo servoX;
Servo servoY;

// Posicoes dos servomotores
float posicaoAtualX = CENTRO_X;
float posicaoAtualY = CENTRO_Y;

int alvoX = CENTRO_X;
int alvoY = CENTRO_Y;

// Controle dos botoes
bool startAnterior = false;
bool selectAnterior = false;

// Controle de tempo
unsigned long inicioPartidaMs = 0;
unsigned long duracaoUltimaPartidaMs = 0;

// Estados da partida
enum EstadoPartida {
  AGUARDANDO_INICIO,
  PARTIDA_EM_ANDAMENTO,
  RETORNANDO_AO_CENTRO
};

EstadoPartida estado = AGUARDANDO_INICIO;

// Funcao de nome de estado
const char* nomeEstado() {
  switch (estado) {
    case AGUARDANDO_INICIO:
      return "AGUARDANDO";

    case PARTIDA_EM_ANDAMENTO:
      return "EM_ANDAMENTO";

    case RETORNANDO_AO_CENTRO:
      return "RETORNANDO";
  }

  return "DESCONHECIDO";
}

// CONFIGURACAO INICIAL
void setup() {
  Serial.begin(115200);
  delay(1000);

  servoX.attach(PINO_SERVO_X);
  servoY.attach(PINO_SERVO_Y);

  delay(500);

  servoX.write(CENTRO_X);
  servoY.write(CENTRO_Y);

  Dabble.begin("ESP32_Labirinto");

  // Cabecalho dos dados para o dashboard
  Serial.println(
    "tempo_ms,tempo_partida_ms,x,y,"
    "alvoX,alvoY,posicaoAtualX,posicaoAtualY,estado"
  );
}

// LOOP PRINCIPAL
void loop() {
  // Processa os comandos recebidos pelo Dabble
  Dabble.processInput();

  // Leitura dos botoes
  bool startAtual = GamePad.isStartPressed();
  bool selectAtual = GamePad.isSelectPressed();

  // Detecta o instante em que START e pressionado
  bool eventoStart = startAtual && !startAnterior;

  // Detecta o instante em que SELECT e pressionado
  bool eventoSelect = selectAtual && !selectAnterior;

  // Atualiza o historico dos botoes
  startAnterior = startAtual;
  selectAnterior = selectAtual;

  // Inicio da partida
  if (estado == AGUARDANDO_INICIO && eventoStart) {
    inicioPartidaMs = millis();

    alvoX = CENTRO_X;
    alvoY = CENTRO_Y;

    estado = PARTIDA_EM_ANDAMENTO;
  }

  // Encerramento da partida
  if (estado == PARTIDA_EM_ANDAMENTO && eventoSelect) {
    duracaoUltimaPartidaMs = millis() - inicioPartidaMs;

    // Define o centro como novo alvo
    alvoX = CENTRO_X;
    alvoY = CENTRO_Y;

    estado = RETORNANDO_AO_CENTRO;
  }

  // Leitura dos eixos do gamepad
  int x = 0;
  int y = 0;

  if (estado == PARTIDA_EM_ANDAMENTO) {
    x = GamePad.getXaxisData();
    y = GamePad.getYaxisData();

    // Inverte o sentido do eixo X
    x = -x;

    // Calcula os angulos desejados
    int anguloX = CENTRO_X + map(x, -4, 4, -DESLOCAMENTO_MAXIMO, DESLOCAMENTO_MAXIMO);
    int anguloY = CENTRO_Y + map(y, -4, 4, -DESLOCAMENTO_MAXIMO, DESLOCAMENTO_MAXIMO);

    // Respeita os limites mecanicos
    alvoX = constrain(anguloX, MIN_X, MAX_X);
    alvoY = constrain(anguloY, MIN_Y, MAX_Y);
  }

  // Suavizacao dos movimentos
  if (estado == PARTIDA_EM_ANDAMENTO || estado == RETORNANDO_AO_CENTRO) {
    // Aproximacao gradual dos alvos
    posicaoAtualX += SUAVIDADE * (alvoX - posicaoAtualX);
    posicaoAtualY += SUAVIDADE * (alvoY - posicaoAtualY);

    // Envia os comandos aos servomotores
    servoX.write((int)round(posicaoAtualX));
    servoY.write((int)round(posicaoAtualY));
  }

  // FINALIZACAO DO RETORNO AO CENTRO
  if (estado == RETORNANDO_AO_CENTRO) {
    bool centroXAlcancado = fabs(posicaoAtualX - CENTRO_X) < 0.5;
    bool centroYAlcancado = fabs(posicaoAtualY - CENTRO_Y) < 0.5;

    if (centroXAlcancado && centroYAlcancado) {
      // Garante as posicoes centrais
      posicaoAtualX = CENTRO_X;
      posicaoAtualY = CENTRO_Y;

      servoX.write(CENTRO_X);
      servoY.write(CENTRO_Y);

      estado = AGUARDANDO_INICIO;
    }
  }

  // REGISTRO DOS DADOS PELA SERIAL
  unsigned long agoraMs = millis();
  unsigned long tempoPartidaMs = 0;

  if (estado == PARTIDA_EM_ANDAMENTO) {
    tempoPartidaMs = agoraMs - inicioPartidaMs;
  } else if (estado == RETORNANDO_AO_CENTRO || duracaoUltimaPartidaMs > 0) {
    tempoPartidaMs = duracaoUltimaPartidaMs;
  }

  Serial.print(agoraMs);
  Serial.print(",");

  Serial.print(tempoPartidaMs);
  Serial.print(",");

  Serial.print(x);
  Serial.print(",");

  Serial.print(y);
  Serial.print(",");

  Serial.print(alvoX);
  Serial.print(",");

  Serial.print(alvoY);
  Serial.print(",");

  Serial.print(posicaoAtualX, 2);
  Serial.print(",");

  Serial.print(posicaoAtualY, 2);
  Serial.print(",");

  Serial.println(nomeEstado());

  delay(INTERVALO_CONTROLE);
}
