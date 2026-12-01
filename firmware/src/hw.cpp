#include "hw.h"
#include <Adafruit_INA219.h>
#include <Adafruit_SSD1306.h>
#include <Wire.h>
#include "config.h"
#include "pins.h"

Sensors sensors;
Ui ui;
Solenoid solenoid;

static Adafruit_INA219 ina219(0x40);
static Adafruit_SSD1306 oled(128, 64, &Wire, -1);
static volatile uint32_t vibHits[3] = {0, 0, 0};
static volatile uint8_t vibIdx = 0;

static void IRAM_ATTR onVibration() {
  vibHits[vibIdx] = millis();
  vibIdx = (vibIdx + 1) % 3;
}

// ---------------------------------------------------------------- sensors
void Sensors::begin(QueueHandle_t notes) {
  q_ = notes;
  pinMode(PIN_REED, INPUT_PULLUP);
  pinMode(PIN_VIBRATION, INPUT);
  pinMode(PIN_FIRE, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(PIN_VIBRATION), onVibration, RISING);
  ina219.begin();
  lastClosed_ = doorClosed();
}

bool Sensors::doorClosed() const { return digitalRead(PIN_REED) == LOW; }

void Sensors::poll() {
  uint32_t now = millis();
  // Reed switch with a 50 ms settle time
  static uint32_t changedAt = 0;
  bool closed = doorClosed();
  if (closed != lastClosed_) {
    if (!changedAt) changedAt = now;
    if (now - changedAt > 50) {
      lastClosed_ = closed;
      changedAt = 0;
      SensorNote n{closed ? SensorKind::DoorClosed : SensorKind::DoorOpened, now};
      xQueueSend(q_, &n, 0);
    }
  } else {
    changedAt = 0;
  }
  // Tamper: three vibration pulses inside a 400 ms window (filters single knocks and traffic)
  uint32_t a = vibHits[0], b = vibHits[1], c = vibHits[2];
  uint32_t oldest = min(a, min(b, c)), newest = max(a, max(b, c));
  if (oldest && newest - oldest < 400 && now - lastTamperMs_ > 5000) {
    lastTamperMs_ = now;
    vibHits[0] = vibHits[1] = vibHits[2] = 0;
    SensorNote n{SensorKind::Tamper, now};
    xQueueSend(q_, &n, 0);
  }
  // Fire-alarm dry contact (active low)
  bool fire = digitalRead(PIN_FIRE) == LOW;
  if (fire != fire_) {
    fire_ = fire;
    SensorNote n{fire ? SensorKind::Fire : SensorKind::FireCleared, now};
    xQueueSend(q_, &n, 0);
  }
  // Power: every 5 s read the INA219 on the backup-cell rail
  if (now - lastPowerMs_ > 5000) {
    lastPowerMs_ = now;
    float v = ina219.getBusVoltage_V();
    float mA = ina219.getCurrent_mA();
    onBattery_ = mA > 5.0f;                                   // cell is discharging → mains lost
    battery_ = (uint8_t)constrain((v - 3.0f) / (4.2f - 3.0f) * 100.0f, 0.0f, 100.0f);
  }
}

// ---------------------------------------------------------------- UI
void Ui::begin() {
  pinMode(PIN_LED_GREEN, OUTPUT);
  pinMode(PIN_LED_RED, OUTPUT);
  pinMode(PIN_BUZZER, OUTPUT);
  if (oled.begin(SSD1306_SWITCHCAPVCC, 0x3C)) {
    oled.setTextColor(SSD1306_WHITE);
    show("SmartLock", "booting...");
  }
}

void Ui::show(const char* l1, const char* l2) {
  oled.clearDisplay();
  oled.setTextSize(2);
  oled.setCursor(0, 8);
  oled.println(l1);
  oled.setTextSize(1);
  oled.setCursor(0, 44);
  oled.println(l2);
  oled.display();
}

void Ui::led(Led l) {
  digitalWrite(PIN_LED_GREEN, l == Led::Green || l == Led::Amber);
  digitalWrite(PIN_LED_RED, l == Led::Red || l == Led::Amber);
}

void Ui::beep(uint16_t ms, uint8_t repeats) {
  for (uint8_t i = 0; i < repeats; i++) {
    tone(PIN_BUZZER, 2700, ms);
    vTaskDelay(pdMS_TO_TICKS(ms + 80));
  }
}

// ---------------------------------------------------------------- solenoid
void Solenoid::begin() {
  ledcSetup(0, 1000, 8);           // channel 0, 1 kHz, 8-bit
  ledcAttachPin(PIN_SOLENOID, 0);
  ledcWrite(0, 0);
}

void Solenoid::open() {
  ledcWrite(0, 255);
  open_ = true;
  openedMs_ = millis();
}

void Solenoid::close() {
  ledcWrite(0, 0);
  open_ = false;
}

void Solenoid::service() {
  if (open_ && millis() - openedMs_ > SOLENOID_KICK_MS) ledcWrite(0, SOLENOID_HOLD_DUTY);
}
