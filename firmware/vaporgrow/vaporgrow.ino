#include <WiFi.h>
#include <Wire.h>
#include <Adafruit_Sensor.h>
#include <Adafruit_BME280.h>

// Copy secrets.example.h to secrets.h and configure Wi-Fi locally.
#include "secrets.h"

// BME280 configuration
#define SDA_PIN 4
#define SCL_PIN 5
#define BME_ADDRESS 0x76

Adafruit_BME280 bme;

void connectWiFi() {
  Serial.print("Connecting to Wi-Fi");

  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

  int attempts = 0;

  while (WiFi.status() != WL_CONNECTED &&
        attempts < 30) {
    delay(500);
    Serial.print(".");
    attempts++;
  }

  Serial.println();

  if (WiFi.status() == WL_CONNECTED) {
    Serial.println("Wi-Fi connected!");
    Serial.print("IP Address: ");
    Serial.println(WiFi.localIP());

    Serial.print("Signal Strength: ");
    Serial.print(WiFi.RSSI());
    Serial.println(" dBm");
  } else {
    Serial.println("Wi-Fi connection failed.");
  }
}

void setup() {
  Serial.begin(115200);
  delay(2000);

  Serial.println();
  Serial.println("VaporGarden v0.2");
  Serial.println("================");

  Wire.begin(SDA_PIN, SCL_PIN);

  if (!bme.begin(BME_ADDRESS, &Wire)) {
    Serial.println("BME280 initialization failed!");
    while (true) {
      delay(1000);
    }
  }

  Serial.println("BME280 initialized!");

  connectWiFi();
}

void loop() {
  // Reconnect if Wi-Fi is lost
  if (WiFi.status() != WL_CONNECTED) {
    connectWiFi();
  }

  float tempC = bme.readTemperature();
  float tempF = tempC * 9.0 / 5.0 + 32.0;
  float humidity = bme.readHumidity();
  float pressure = bme.readPressure() / 100.0;

  Serial.println("------------------------");

  Serial.print("Temperature: ");
  Serial.print(tempF, 1);
  Serial.println(" F");

  Serial.print("Humidity:    ");
  Serial.print(humidity, 1);
  Serial.println(" %");

  Serial.print("Pressure:    ");
  Serial.print(pressure, 1);
  Serial.println(" hPa");

  Serial.print("Wi-Fi: ");
  if (WiFi.status() == WL_CONNECTED) {
    Serial.println("Connected");
  } else {
    Serial.println("Disconnected");
  }

  delay(3000);
}
