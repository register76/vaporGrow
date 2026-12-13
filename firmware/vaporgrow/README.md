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

## Optional INA260 on VG-001

With all supplies disconnected, remove the diagnostic ESP32's four logic
leads. Keep the verified inline measurement harness. Connect INA260 VCC to
VG-001 3V3, GND to VG-001 GND, SDA to GPIO4 and SCL to GPIO5 in parallel
with the BME280. Use the board labels to verify polarity. Both current
terminals are on the positive path, with battery positive toward VIN+.
Do not bridge the charger's protected battery return to board ground.
Use a 3V3 rail that stays on in sleep. The monitor now contributes to load.

Back up the VM database before updating the server. Startup creates a
power_samples table if missing. No existing rows change. Deploy server
first since older servers can silently ignore power. Roll back by restoring
the old software and leaving the extra table in place.

One POST /api/readings can include a power object with either or both phases.
Each contains voltage_v, current_ma and estimated age_ms at payload creation.

- wifi_connected averages about 141 ms after association and before POST.
- sleep_entry averages about 16.9 s starting just before the previous deep
  sleep. The INA260 holds that result until the next timer wake. Expect no
  sleep sample on cold boot. A skipped upload loses that window.

These snapshots cannot measure transmission peaks or daily energy.
The server estimates signed power_mw from the product of window means.
Negative current indicates net charging. The near_zero label covers ±2.5 mA.
The firmware rejects incomplete windows and voltage outside 2–4.35 V.
This plausibility filter does not provide battery protection. A missing
monitor allows weather-only posts if the shared bus remains functional.

On the VM, check after two successful cycles with
`curl 'http://127.0.0.1:8000/api/power?sensor_id=vg-001&hours=1'`.
History uses UTC receipt time and accepts 1–168 hours, default 24.
Confirm both phases and compare voltage with an independent meter.
Keep this endpoint on the LAN. No public proxy changes are required.

Run the register simulation from the repository root with
`g++ -std=c++17 -Itests/node_power tests/node_power/test.cpp -o /tmp/testvg && /tmp/testvg`.
