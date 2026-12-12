# VaporGarden v0.2 bench sketch

This early ESP32 sketch checks the BME280 and Wi-Fi over USB serial.
It has no server uploads or deep sleep. Flashing it to VG-001 would stop
five-minute reporting and change the battery test. Use a spare board.

## Setup

1. With USB disconnected, wire a 3.3 V compatible BME280 breakout to the ESP32.
   Connect power to 3V3, ground to GND, SDA to GPIO4 and SCL to GPIO5.
   The sketch expects I²C address `0x76`.
2. Copy `secrets.example.h` to `secrets.h` in this folder. Set the SSID and
   password only in the local copy. Git ignores that file.
3. Install the Espressif ESP32 board package and the Adafruit BME280 Library
   with its dependencies (Adafruit Unified Sensor and Adafruit BusIO).
4. Open `vaporgrow.ino` in Arduino IDE. Select the matching board and USB port.
   For a SuperMini using native USB, select ESP32C3 Dev Module and enable
   USB CDC On Boot.

## Bench check

Upload to the spare board and open Serial Monitor at 115200 baud. Reset the
board to see the original `VaporGarden v0.2` banner. Check for BME280 initialization,
Wi-Fi status and successive temperature (°F), humidity (%) and pressure (hPa)
readings. Each loop delays three seconds. A disconnected network adds up to
15 seconds of polling per connection attempt. Sensor initialization failure
halts the sketch until reset.
