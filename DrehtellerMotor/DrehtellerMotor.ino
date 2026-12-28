#include <Arduino.h>
#include <errno.h>
#include <stdlib.h>
#include <string.h>

// Nano D2, D3, D4, D5 -> ULN2003 IN1, IN2, IN3, IN4.
constexpr uint8_t inputPins[] = {2, 3, 4, 5};
constexpr uint8_t inputCount = sizeof(inputPins) / sizeof(inputPins[0]);

// Bit 0 steuert IN1, Bit 3 steuert IN4.
constexpr uint8_t halfStepMasks[] = {
  0b0001, 0b0011, 0b0010, 0b0110,
  0b0100, 0b1100, 0b1000, 0b1001
};
constexpr uint8_t phaseCount = sizeof(halfStepMasks) / sizeof(halfStepMasks[0]);

constexpr uint32_t stepsPerTurn = 4113;  // Am montierten Teller erprobt.
constexpr int16_t defaultPositionsPerTurn = 24;
constexpr int16_t maxPositionsPerTurn = 360;
constexpr uint32_t stepIntervalUs = 5000;
constexpr uint32_t settleTimeMs = 1000;
constexpr unsigned long serialBaud = 115200;
constexpr uint32_t spinTimeoutMs = 1800;

static_assert(defaultPositionsPerTurn >= 2 && defaultPositionsPerTurn <= maxPositionsPerTurn
                  && maxPositionsPerTurn <= stepsPerTurn,
              "Need at least one half-step per position.");
static_assert(static_cast<uint64_t>(stepsPerTurn) * maxPositionsPerTurn
                  + maxPositionsPerTurn / 2 <= UINT32_MAX,
              "Position calculation must fit in 32 bits.");

enum class Motion { Idle, Moving, Settling };

Motion motion = Motion::Idle;
uint8_t phase = 0;
int32_t currentStep = 0;
int32_t targetStep = 0;
int16_t positionsPerTurn = defaultPositionsPerTurn;
int8_t gridDirection = 1;
uint32_t lastStepUs = 0;
uint32_t settleStartedMs = 0;
constexpr int16_t noGridIndex = -1;
int16_t readyIndex = noGridIndex;
int16_t targetIndex = noGridIndex;
bool runContinuously = false;
int8_t spinDirection = 0;
uint32_t lastSpinContactMs = 0;

char commandLine[32];
uint8_t commandLength = 0;
bool discardLine = false;

void setCoils(uint8_t mask) {
  for (uint8_t channel = 0; channel < inputCount; ++channel) {
    digitalWrite(inputPins[channel], (mask & (1U << channel)) ? HIGH : LOW);
  }
}

void startSettling() {
  setCoils(0);
  settleStartedMs = millis();
  motion = Motion::Settling;
}

void startMove(int32_t destination, int16_t destinationIndex) {
  targetStep = destination;
  targetIndex = destinationIndex;
  setCoils(halfStepMasks[phase]);
  lastStepUs = micros();
  motion = Motion::Moving;
}

void startNextPosition() {
  const int16_t nextIndex = readyIndex + 1;
  // Kumuliertes Sollziel runden, damit sich Rundungsfehler nicht addieren.
  const int32_t distance = (stepsPerTurn * nextIndex + positionsPerTurn / 2)
                           / positionsPerTurn;
  startMove(distance * gridDirection, nextIndex);
}

void finishSettling() {
  motion = Motion::Idle;
  if (targetIndex == noGridIndex) {
    Serial.println(F("JOG DONE"));
    return;
  }

  readyIndex = targetIndex;
  if (readyIndex == positionsPerTurn) {
    runContinuously = false;
    Serial.println(F("DONE"));
    return;
  }

  Serial.print(F("READY "));
  Serial.println(readyIndex);
  if (runContinuously) {
    startNextPosition();
  }
}

void updateMotor() {
  if (motion == Motion::Moving) {
    const uint32_t nowUs = micros();
    if (nowUs - lastStepUs < stepIntervalUs) {
      return;
    }
    // Auch nach dem letzten Halbschritt bleiben die Spulen für ein Intervall an.
    if (spinDirection == 0 && currentStep == targetStep) {
      startSettling();
      return;
    }

    const int8_t direction = spinDirection != 0 ? spinDirection : (targetStep > currentStep ? 1 : -1);
    phase = (phase + direction + phaseCount) % phaseCount;
    setCoils(halfStepMasks[phase]);
    currentStep += direction;
    lastStepUs = nowUs;
    return;
  }

  if (motion == Motion::Settling && static_cast<uint32_t>(millis()) - settleStartedMs >= settleTimeMs) {
    finishSettling();
  }
}

void printStatus() {
  Serial.print(F("STATUS "));
  switch (motion) {
    case Motion::Idle:     Serial.print(F("IDLE")); break;
    case Motion::Moving:   Serial.print(F("MOVING")); break;
    case Motion::Settling: Serial.print(F("SETTLING")); break;
  }
  Serial.print(F(" STEPS="));
  Serial.print(currentStep);
  Serial.print(F(" INDEX="));
  if (readyIndex == noGridIndex) {
    Serial.println(F("-"));
  } else {
    Serial.println(readyIndex);
  }
}

void stopMotor() {
  setCoils(0);
  motion = Motion::Idle;
  runContinuously = false;
  spinDirection = 0;
  readyIndex = noGridIndex;
  targetIndex = noGridIndex;
  Serial.println(F("STOPPED"));
}

void startJog(const char *argument) {
  while (*argument == ' ') {
    ++argument;
  }
  char *end;
  errno = 0;
  const long steps = strtol(argument, &end, 10);
  while (*end == ' ') {
    ++end;
  }
  if (*end != '\0' || errno == ERANGE || steps == 0
      || (steps > 0 && currentStep > INT32_MAX - steps)
      || (steps < 0 && currentStep < INT32_MIN - steps)) {
    Serial.println(F("ERR JOG"));
    return;
  }

  readyIndex = noGridIndex;
  startMove(currentStep + steps, noGridIndex);
  Serial.println(F("OK JOG"));
}

void printInfo() {
  Serial.print(F("TURNTABLE 2 STEPS="));
  Serial.print(stepsPerTurn);
  Serial.print(F(" GRID="));
  Serial.print(positionsPerTurn);
  Serial.print(F(" DIR="));
  Serial.println(gridDirection == 1 ? F("CW") : F("CCW"));
}

int8_t parseDirection(const char *argument) {
  if (strcmp(argument, "CW") == 0) {
    return 1;
  }
  if (strcmp(argument, "CCW") == 0) {
    return -1;
  }
  return 0;
}

void setGrid(const char *argument) {
  char *end;
  errno = 0;
  const long count = strtol(argument, &end, 10);
  if (*end != ' ' || errno == ERANGE || count < 2 || count > maxPositionsPerTurn) {
    Serial.println(F("ERR GRID"));
    return;
  }
  while (*end == ' ') {
    ++end;
  }
  const int8_t direction = parseDirection(end);
  if (direction == 0) {
    Serial.println(F("ERR GRID"));
    return;
  }
  if (positionsPerTurn != count || gridDirection != direction) {
    positionsPerTurn = count;
    gridDirection = direction;
    readyIndex = noGridIndex;
  }
  printInfo();
}

void startSpin(const char *argument) {
  const int8_t direction = parseDirection(argument);
  if (direction == 0) {
    Serial.println(F("ERR SPIN"));
    return;
  }
  readyIndex = noGridIndex;
  spinDirection = direction;
  lastSpinContactMs = millis();
  startMove(currentStep, noGridIndex);
  Serial.println(F("OK SPIN"));
}

void handleCommand(const char *command) {
  if (strcmp(command, "STOP") == 0) {
    stopMotor();
    return;
  }
  if (strcmp(command, "STATUS") == 0) {
    lastSpinContactMs = millis();
    printStatus();
    return;
  }
  if (strcmp(command, "INFO") == 0) {
    printInfo();
    return;
  }
  if (motion != Motion::Idle) {
    Serial.println(F("ERR BUSY"));
    return;
  }

  if (strcmp(command, "ZERO") == 0) {
    currentStep = 0;
    readyIndex = noGridIndex;
    // Rotor für ein Intervall auf die aktuelle Phase ziehen, dann beruhigen.
    startMove(0, 0);
  } else if (strncmp(command, "JOG ", 4) == 0) {
    startJog(command + 4);
  } else if (strncmp(command, "GRID ", 5) == 0) {
    setGrid(command + 5);
  } else if (strncmp(command, "SPIN ", 5) == 0) {
    startSpin(command + 5);
  } else if (strcmp(command, "NEXT") == 0 || strcmp(command, "RUN") == 0) {
    if (readyIndex == noGridIndex || readyIndex == positionsPerTurn) {
      Serial.println(F("ERR ZERO"));
      return;
    }
    runContinuously = strcmp(command, "RUN") == 0;
    startNextPosition();
  } else {
    Serial.println(F("ERR COMMAND"));
  }
}

void readSerial() {
  // Begrenzt die Arbeit pro Schleife, auch wenn fortlaufend Daten ankommen.
  for (uint8_t readCount = 0; readCount < 16 && Serial.available() > 0; ++readCount) {
    const char character = static_cast<char>(Serial.read());
    if (character == '\r' || character == '\n') {
      if (discardLine) {
        Serial.println(F("ERR LINE"));
      } else {
        while (commandLength > 0 && commandLine[commandLength - 1] == ' ') {
          --commandLength;
        }
        if (commandLength > 0) {
          commandLine[commandLength] = '\0';
          handleCommand(commandLine);
        }
      }
      commandLength = 0;
      discardLine = false;
      return;
    }

    if (character < ' ' || character > '~' || commandLength >= sizeof(commandLine) - 1) {
      discardLine = true;
    } else if (!discardLine && (commandLength > 0 || character != ' ')) {
      // Groß-/Kleinschreibung und Leerzeichen am Rand tolerieren, damit STOP sicher greift.
      commandLine[commandLength++] = toupper(character);
    }
  }
}

void setup() {
  for (uint8_t pin : inputPins) {
    digitalWrite(pin, LOW);
    pinMode(pin, OUTPUT);
  }
  Serial.begin(serialBaud);
  Serial.println(F("BOOT"));
}

void loop() {
  readSerial();
  if (spinDirection != 0
      && (static_cast<uint32_t>(millis()) - lastSpinContactMs >= spinTimeoutMs
          || (spinDirection > 0 && currentStep == INT32_MAX)
          || (spinDirection < 0 && currentStep == INT32_MIN))) {
    stopMotor();
  }
  updateMotor();
}
