// Smart IoT Door Lock — ESP32-S3 firmware entry point.
// Task layout (Figure 6): time-critical work on core 1, networking isolated on core 0.
#include <Arduino.h>
#include <Wire.h>
#include "access.h"
#include "config.h"
#include "credentials.h"
#include "hw.h"
#include "net.h"
#include "pins.h"
#include "tinyml.h"

static QueueHandle_t credQueue, sensorQueue, cmdQueue, outQueue;
static CredentialReaders readers;

static void credentialTask(void*) {
  CredentialAttempt a;
  for (;;) {
    memset(&a, 0, sizeof(a));
    if (readers.poll(a)) xQueueSend(credQueue, &a, 0);
    vTaskDelay(pdMS_TO_TICKS(20));
  }
}

static void sensorTask(void*) {
  for (;;) {
    sensors.poll();
    vTaskDelay(pdMS_TO_TICKS(20));
  }
}

static void accessTask(void*) {
  CredentialAttempt a;
  SensorNote n;
  Command c;
  for (;;) {
    if (xQueueReceive(credQueue, &a, 0) == pdTRUE) controller.onAttempt(a);
    if (xQueueReceive(sensorQueue, &n, 0) == pdTRUE) controller.onSensor(n);
    if (xQueueReceive(cmdQueue, &c, 0) == pdTRUE) controller.onCommand(c);
    controller.tick();
    vTaskDelay(pdMS_TO_TICKS(10));
  }
}

static void netTask(void*) {
  for (;;) {
    net.loop();
    vTaskDelay(pdMS_TO_TICKS(10));
  }
}

void setup() {
  Serial.begin(115200);
  Serial.printf("\nSmartLock fw %s · %s · %s\n", FW_VERSION, DEVICE_ID, SITE_ID);
  Wire.begin(PIN_SDA, PIN_SCL, 400000);

  credQueue = xQueueCreate(8, sizeof(CredentialAttempt));
  sensorQueue = xQueueCreate(16, sizeof(SensorNote));
  cmdQueue = xQueueCreate(4, sizeof(Command));
  outQueue = xQueueCreate(32, sizeof(OutMsg*));

  ui.begin();
  solenoid.begin();
  sensors.begin(sensorQueue);
  Serial.printf("[BOOT] credential bundle %s\n", credentials.begin() ? "verified" : "missing — waiting for cloud");
  readers.begin();
  tinyml.begin();
  controller.begin();
  net.begin(outQueue, cmdQueue);

  xTaskCreatePinnedToCore(accessTask, "access", 8192, nullptr, 6, nullptr, 1);
  xTaskCreatePinnedToCore(credentialTask, "cred", 6144, nullptr, 5, nullptr, 1);
  xTaskCreatePinnedToCore(sensorTask, "sensor", 4096, nullptr, 4, nullptr, 1);
  xTaskCreatePinnedToCore(netTask, "net", 12288, nullptr, 4, nullptr, 0);
}

void loop() { vTaskDelay(portMAX_DELAY); }
