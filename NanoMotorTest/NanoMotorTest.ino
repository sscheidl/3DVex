// Arduino Nano D2, D3, D4, D5 -> ULN2003 IN1, IN2, IN3, IN4.
constexpr uint8_t inputPins[] = {2, 3, 4, 5};
constexpr uint8_t inputCount = sizeof(inputPins) / sizeof(inputPins[0]);

// Bit 0 steuert IN1, Bit 3 steuert IN4.
constexpr uint8_t halfStepMasks[] = {
  0b0001, 0b0011, 0b0010, 0b0110,
  0b0100, 0b1100, 0b1000, 0b1001
};
constexpr uint8_t phaseCount = sizeof(halfStepMasks) / sizeof(halfStepMasks[0]);

constexpr uint16_t stepsPerMove = 1024;  // Etwa eine Vierteldrehung der Abtriebswelle.
constexpr uint16_t stepDelayMs = 3;
constexpr uint16_t pauseMs = 1500;
uint8_t phase = 0;

void setCoils(uint8_t mask) {
  for (uint8_t channel = 0; channel < inputCount; ++channel) {
    digitalWrite(inputPins[channel], (mask & (1U << channel)) ? HIGH : LOW);
  }
}

void moveAndPause(int8_t direction) {
  setCoils(halfStepMasks[phase]);
  delay(stepDelayMs);
  for (uint16_t step = 0; step < stepsPerMove; ++step) {
    phase = (phase + direction + phaseCount) % phaseCount;
    setCoils(halfStepMasks[phase]);
    delay(stepDelayMs);
  }

  setCoils(0);
  delay(pauseMs);
}

void setup() {
  for (uint8_t pin : inputPins) {
    pinMode(pin, OUTPUT);
  }
  setCoils(0);
  delay(1000);
}

void loop() {
  moveAndPause(1);
  moveAndPause(-1);
}
