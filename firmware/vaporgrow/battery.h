#pragma once
#include <Wire.h>

namespace battery {
constexpr uint8_t address = 0x40;
// Trigger both channels once, then automatically power down.
// 1024 pairs at 8.244 ms/channel, or 64 pairs at 1.1 ms/channel.
constexpr uint16_t sleepConfig = 0x6FFB;
constexpr uint16_t wifiConfig = 0x6723;
RTC_DATA_ATTR uint32_t pendingSleepMs = 0;
bool present = false;

bool readWord(uint8_t reg, uint16_t &word) {
    Wire.beginTransmission(address);
    Wire.write(reg);
    if (Wire.endTransmission(false) != 0 ||
        Wire.requestFrom(address, size_t(2)) != 2) return false;
    int hi = Wire.read(), lo = Wire.read();
    if (hi < 0 || lo < 0) return false;
    word = (hi << 8) | lo;
    return true;
}

void begin() {
    uint16_t vendor, device;
    present = readWord(0xFE, vendor) && vendor == 0x5449 &&
              readWord(0xFF, device) && (device >> 4) == 0x227;
    if (!present) Serial.println("INA260 unavailable, continuing weather only");
}

bool trigger(uint16_t config) {
    if (!present) return false;
    Wire.beginTransmission(address);
    Wire.write(uint8_t(0));
    Wire.write(uint8_t(config >> 8));
    Wire.write(uint8_t(config));
    return Wire.endTransmission() == 0;
}

void armSleep(uint32_t ms) {
    pendingSleepMs = ms >= 20000 && trigger(sleepConfig) ? ms : 0;
}

bool sample(char *dest, size_t capacity, uint16_t expected, uint32_t age) {
    uint16_t config, status, v, i;
    if (!readWord(0, config) || config != expected ||
        !readWord(6, status) || !(status & 8) ||
        !readWord(2, v) || !readWord(1, i) ||
        v < 1600 || v > 3480 || abs(int(int16_t(i))) > 12000) {
        Serial.println("INA260 invalid or incomplete window, sample omitted");
        return false;
    }
    int n = snprintf(dest, capacity,
        "{\"voltage_v\":%.5f,\"current_ma\":%.2f,\"age_ms\":%lu}",
        v * 0.00125, int16_t(i) * 1.25, (unsigned long)age);
    return n > 0 && size_t(n) < capacity;
}

void appendReport(char *dest, size_t capacity, bool timerWake) {
    dest[0] = 0;
    uint32_t slept = pendingSleepMs;
    pendingSleepMs = 0;
    if (!present) return;

    char sleep[96], wifi[96];
    bool haveSleep = timerWake && slept >= 20000 &&
        sample(sleep, sizeof sleep, sleepConfig, slept + millis() + 180 - 8442);
    bool started = trigger(wifiConfig);
    if (started) delay(180);
    bool haveWifi = started && sample(wifi, sizeof wifi, wifiConfig, 110);
    if (!haveSleep && !haveWifi) return;
    int n = snprintf(dest, capacity, ",\"power\":{%s%s%s%s%s}",
        haveSleep ? "\"sleep_entry\":" : "", haveSleep ? sleep : "",
        haveSleep && haveWifi ? "," : "",
        haveWifi ? "\"wifi_connected\":" : "", haveWifi ? wifi : "");
    if (n < 0 || size_t(n) >= capacity) dest[0] = 0;
}
}
