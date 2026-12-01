// Pin map — matches Table 5 of the report.
#pragma once
// R307 fingerprint (UART1)
constexpr int PIN_FP_RX    = 18;   // ESP RX  <- R307 TX
constexpr int PIN_FP_TX    = 17;   // ESP TX  -> R307 RX
constexpr int PIN_FP_TOUCH = 3;    // touch-wake output
// Shared I2C bus: PN532 (0x24), SSD1306 (0x3C), INA219 (0x40)
constexpr int PIN_SDA = 8;
constexpr int PIN_SCL = 9;
constexpr int PIN_PN532_IRQ = 7;
constexpr int PIN_PN532_RST = 6;
// 4x4 keypad
constexpr uint8_t KP_ROWS[4] = {4, 5, 15, 2};
constexpr uint8_t KP_COLS[4] = {16, 21, 47, 48};
// Sensors and actuators
constexpr int PIN_REED      = 10;  // LOW = door closed
constexpr int PIN_VIBRATION = 11;  // SW-420 digital out
constexpr int PIN_SOLENOID  = 12;  // IRLZ44N gate, LEDC PWM
constexpr int PIN_BUZZER    = 13;
constexpr int PIN_LED_GREEN = 14;
constexpr int PIN_LED_RED   = 1;
constexpr int PIN_FIRE      = 38;  // opto-isolated dry contact from fire panel
constexpr int PIN_PROVISION = 0;   // BOOT button opens the BLE claim window
