# Hardware

![Block diagram](block_diagram.png)

## Pin map (ESP32-S3-DevKitC-1 N8R8) — mirrors `firmware/include/pins.h`

| Signal | GPIO | Notes |
|---|---|---|
| R307 TX → ESP RX / ESP TX → R307 RX | 18 / 17 | UART1, 57 600 baud, 3.3 V |
| R307 touch output | 3 | wakes the fingerprint poll |
| I²C SDA / SCL | 8 / 9 | PN532 (0x24), SSD1306 (0x3C), INA219 (0x40); 4.7 kΩ pull-ups |
| PN532 IRQ / RST | 7 / 6 | I²C mode (SEL0 = H, SEL1 = L) |
| Keypad rows | 4, 5, 15, 2 | |
| Keypad columns | 16, 21, 47, 48 | 30 ms debounce |
| Reed switch | 10 | to GND, internal pull-up; LOW = closed |
| SW-420 vibration | 11 | digital out, rising-edge interrupt |
| Solenoid MOSFET gate (IRLZ44N) | 12 | LEDC PWM: 100 % for 150 ms, then 40 % hold; 1N4007 across the coil |
| Buzzer / LED green / LED red | 13 / 14 / 1 | |
| Fire-alarm dry contact | 38 | via PC817 opto-isolator, active low |
| Provisioning button | 0 | BOOT button |

## Power
12 V 2 A adapter → solenoid rail; LM2596 buck → 5 V → board regulator (3.3 V). 18650 cell with TP4056 charger as backup;
the INA219 sits on the cell rail, so discharge current means mains has been lost.

## Bill of materials
See [`bom.csv`](bom.csv) — indicative total ≈ US$ 77.70.
