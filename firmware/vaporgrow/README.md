# VaporGrow v0.6-dev sensor firmware

The ESP32 wakes, waits 10 seconds, takes one forced BME280 sample and sends
JSON to the local VaporGrow server. It subtracts active time from the five-minute
interval before entering deep sleep. If the cycle overruns, it sleeps a full
five minutes. Sensor and connection failures also return the node to sleep.
The RTC wake counter survives deep sleep.

## Configure and build

1. With power disconnected, wire a 3.3 V compatible BME280 breakout to 3V3
   and GND. Connect SDA to GPIO4 and SCL to GPIO5. Use I²C address `0x76`.
2. Copy `secrets.example.h` to `secrets.h` in this folder. Set `SSID`,
   `PASSWORD` and `SERVER_URL` only in that ignored file. Replace any earlier
   v0.2 header since its variable names differ.
3. Point `SERVER_URL` at the trusted LAN ingestion service using
   `http://<server>:8000/api/readings`. This endpoint uses plain HTTP.
   The external dashboard is read-only and rejects sensor uploads.
4. Install the Espressif ESP32 board package and Adafruit BME280 Library
   with Adafruit Unified Sensor and Adafruit BusIO. Open `vaporgrow.ino`
   in Arduino IDE, select the matching board and click Verify. For a
   SuperMini using native USB select ESP32C3 Dev Module and enable USB CDC
   On Boot.

## Isolated bench check

Use a spare node and a separate test server to avoid mixing test data with
live `vg-001` readings. Open Serial Monitor at 115200 baud. Check for
a successful HTTP 200 response, a timer wakeup and an incremented wake
count on the next cycle. Confirm that the test server received `sensor_id`,
`temperature_f`, `humidity` and `pressure_hpa` about five minutes apart.
With Wi-Fi unavailable, confirm the connection attempt times out after
about 15 seconds and the node goes back to sleep.
