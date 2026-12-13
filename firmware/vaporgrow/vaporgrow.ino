#include <WiFi.h>
#include <HTTPClient.h>
#include <Wire.h>
#include <Adafruit_Sensor.h>
#include <Adafruit_BME280.h>
#include <esp_sleep.h>
#include "battery.h"

// Hardware configuration
#define SDA_PIN 4
#define SCL_PIN 5
#define BME_ADDRESS 0x76

// Local Wi-Fi and server configuration
#include "secrets.h"

// VaporGrow configuration
const char* SENSOR_ID = "vg-001";

// Timing configuration
constexpr uint32_t SEND_INTERVAL = 300000;
constexpr uint32_t WIFI_TIMEOUT = 15000;
constexpr uint32_t HTTP_TIMEOUT = 5000;

Adafruit_BME280 bme;

// Retained during deep sleep
RTC_DATA_ATTR uint32_t wakeCount = 0;


// Enter deep sleep
void enterDeepSleep() {

    WiFi.disconnect(true);
    WiFi.mode(WIFI_OFF);

    uint32_t activeTime = millis();

    uint32_t sleepTime =
        activeTime < SEND_INTERVAL
        ? SEND_INTERVAL - activeTime
        : SEND_INTERVAL;

    Serial.println("--------------------");
    Serial.print("Active time: ");
    Serial.print(activeTime);
    Serial.println(" ms");

    Serial.print("Sleep duration: ");
    Serial.print(sleepTime / 1000.0);
    Serial.println(" seconds");

    Serial.println("Entering deep sleep...");
    Serial.flush();

    esp_sleep_enable_timer_wakeup(
        (uint64_t)sleepTime * 1000ULL
    );

    battery::armSleep(sleepTime);
    esp_deep_sleep_start();
}


// Connect to Wi-Fi
bool connectWiFi() {

    WiFi.mode(WIFI_STA);
    WiFi.begin(SSID, PASSWORD);

    Serial.print("Connecting to Wi-Fi");

    unsigned long start = millis();

    while (WiFi.status() != WL_CONNECTED &&
          millis() - start < WIFI_TIMEOUT) {

        delay(250);
        Serial.print(".");
    }

    if (WiFi.status() == WL_CONNECTED) {

        Serial.println("\nWi-Fi connected!");

        Serial.print("IP address: ");
        Serial.println(WiFi.localIP());

        Serial.print("RSSI: ");
        Serial.println(WiFi.RSSI());

        return true;
    }

    Serial.println("\nWi-Fi connection failed");

    return false;
}


// Main execution sequence
void setup() {

    Serial.begin(115200);
    delay(10000);

    wakeCount++;

    Serial.println();
    Serial.println("====================");
    Serial.println("VaporGrow v0.6-dev");

    Serial.print("Wake count: ");
    Serial.println(wakeCount);

    if (esp_sleep_get_wakeup_cause() ==
        ESP_SLEEP_WAKEUP_TIMER) {

        Serial.println("Timer wakeup");

    } else {

        Serial.println("Power on / reset");
    }

    // Initialize environmental sensor
    Wire.begin(SDA_PIN, SCL_PIN);
    battery::begin();

    if (!bme.begin(BME_ADDRESS, &Wire)) {

        Serial.println(
            "BME280 initialization failed"
        );

        enterDeepSleep();
        return;
    }

    Serial.println("BME280 initialized");

    // Configure low-power measurement mode
    bme.setSampling(
        Adafruit_BME280::MODE_FORCED,
        Adafruit_BME280::SAMPLING_X1,
        Adafruit_BME280::SAMPLING_X1,
        Adafruit_BME280::SAMPLING_X1,
        Adafruit_BME280::FILTER_OFF
    );

    // Take a single measurement
    if (!bme.takeForcedMeasurement()) {

        Serial.println("Measurement failed");

        enterDeepSleep();
        return;
    }

    float temperatureF =
        bme.readTemperature() * 1.8 + 32.0;

    float humidity = bme.readHumidity();

    float pressure =
        bme.readPressure() / 100.0;

    if (!isfinite(temperatureF) ||
        !isfinite(humidity) ||
        !isfinite(pressure)) {

        Serial.println("Invalid sensor reading");

        enterDeepSleep();
        return;
    }

    // Connect to network
    if (!connectWiFi()) {

        enterDeepSleep();
        return;
    }

    // Construct telemetry payload
    char report[256];
    battery::appendReport(report, sizeof report,
        esp_sleep_get_wakeup_cause() == ESP_SLEEP_WAKEUP_TIMER);
    char payload[512];

    snprintf(payload, sizeof(payload),
        "{\"sensor_id\":\"%s\","
        "\"temperature_f\":%.2f,"
        "\"humidity\":%.2f,"
        "\"pressure_hpa\":%.2f%s}",
        SENSOR_ID,
        temperatureF,
        humidity,
        pressure, report
    );

    Serial.println("--------------------");
    Serial.println(payload);

    // Transmit telemetry
    HTTPClient http;

    if (http.begin(SERVER_URL)) {

        http.setConnectTimeout(HTTP_TIMEOUT);
        http.setTimeout(HTTP_TIMEOUT);

        http.addHeader(
            "Content-Type",
            "application/json"
        );

        int httpCode = http.POST(
            String(payload)
        );

        Serial.print("HTTP response: ");
        Serial.println(httpCode);

        if (httpCode == 200) {

            Serial.println(http.getString());

            Serial.println(
                "Reading stored successfully"
            );

        } else {

            Serial.println("Transmission failed");
        }

        http.end();

    } else {

        Serial.println("HTTP initialization failed");
    }

    // Sleep regardless of transmission result
    enterDeepSleep();
}


// Not used during deep-sleep operation
void loop() {
}
